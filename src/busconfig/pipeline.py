"""Model-free local workflow. A completed draft can still have blocking issues."""

import hashlib
import html
import re
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.domain.contracts import (
    AssessmentPreparation,
    DecisionRevision,
    KnowledgeSnapshot,
    LinkedOrder,
    SearchBudget,
    SelectionPlan,
    ValidationReport,
    XlsxLocator,
)
from busconfig.domain.decisions import decision_from_plan
from busconfig.domain.invariants import validate_report_binding
from busconfig.domain.order_sources import order_id
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.knowledge.snapshots import load_published_snapshot, read_input
from busconfig.retrieval.candidates import ROW_LIMIT, DiscoveryTrace, discover_candidates
from busconfig.retrieval.evidence import prepare_assessments
from busconfig.selection.planner import plan_selection
from busconfig.validation.order import validate_order


@dataclass(frozen=True)
class Draft:
    order: LinkedOrder
    discovery: DiscoveryTrace
    preparation: AssessmentPreparation
    plan: SelectionPlan
    decision: DecisionRevision
    validation: ValidationReport
    validated_plan_hash: str

    def check_binding(self):
        validate_report_binding(self.decision, self.validation)
        check_components(
            self.order,
            self.discovery,
            self.preparation,
            self.plan,
            self.validated_plan_hash,
            self.decision,
        )


def check_components(order, trace, prep, plan, validated_plan_hash, decision):
    """Bind trace, preparation and selected content even before report attachment."""
    data = decision.payload
    if (
        validated_plan_hash != canonical_hash(plan)
        or data.order_snapshot_id != order.order_snapshot_id
        or data.knowledge_snapshot_id != trace.knowledge_snapshot_id
        or trace.order_snapshot_id != data.order_snapshot_id
        or trace.order_content_hash != canonical_hash(order)
        or prep.discovery_hash != canonical_hash(trace)
        or prep.order_content_hash != trace.order_content_hash
        or prep.preparation_hash != plan.preparation_hash
        or plan.order_content_hash != prep.order_content_hash
        or plan.knowledge_hash != prep.knowledge_hash
        or plan.candidate_pool is not None
        or (plan.discovery_policy, plan.row_limit, plan.preparation_limit)
        != (trace.policy, trace.row_limit, prep.limit)
        or data.selections != plan.selections
        or data.assessments != tuple(sorted(plan.assessments, key=lambda a: a.function_id))
        or data.issues != tuple(sorted(plan.issues, key=lambda i: i.issue_id))
        or data.facts != tuple(sorted(order.facts, key=lambda f: f.fact_id))
    ):
        raise ValueError("The draft artifacts do not describe one verified decision")


def load_release(directory: Path, expected_id: str | None = None):
    """The local operator chooses a trusted compilation directory or an external ID."""
    snapshot = directory / "snapshot.json"
    receipt = directory / "snapshot.id"
    if any(p.is_symlink() or not p.is_file() for p in (snapshot, directory / "snapshot.sha256")):
        raise ValueError("Missing regular release files")
    if expected_id is None:
        if receipt.is_symlink() or not receipt.is_file():
            raise ValueError("Supply --knowledge-id for a release without a local receipt")
        expected_id = read_input(receipt, limit=80).decode("ascii").strip()
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", expected_id):
        raise ValueError("Invalid knowledge pin")
    return load_published_snapshot(snapshot, expected_snapshot_id=expected_id)


def run_pipeline(
    order: LinkedOrder,
    knowledge: KnowledgeSnapshot,
    *,
    policy="function",
    row_limit=ROW_LIMIT,
    preparation_limit=500,
    budget=SearchBudget(),
    input_generation=0,
    decision_revision_id=None,
    parent_revision_id=None,
    authorized_review_hash=None,
    checkpoint=None,
):
    if checkpoint:
        checkpoint("discovery")
    discovery = discover_candidates(order, knowledge, policy=policy, row_limit=row_limit)
    if checkpoint:
        checkpoint("assessment")
    preparation = prepare_assessments(order, knowledge, preparation_limit, discovery=discovery)
    if checkpoint:
        checkpoint("planning")
    plan = plan_selection(order, preparation, knowledge, budget)
    decision = decision_from_plan(
        order,
        plan,
        knowledge,
        input_generation=input_generation,
        decision_revision_id=decision_revision_id,
        parent_revision_id=parent_revision_id,
    )
    if checkpoint:
        checkpoint("validation")
    report = validate_order(
        order, plan, knowledge, decision=decision, authorized_review_hash=authorized_review_hash
    )
    validate_report_binding(decision, report)
    return Draft(order, discovery, preparation, plan, decision, report, canonical_hash(plan))


def _text(value):
    # Render untrusted strings as one inert table cell, including link-like text.
    cleaned = " ".join(str(value).split())
    return re.sub(r"([\\|\[\]`*])", r"\\\1", html.escape(cleaned, quote=False))


def markdown(draft):
    draft.check_binding()
    report = draft.validation
    order = draft.order
    plan = draft.plan
    revisions = sorted({doc.business_revision for doc in order.source_documents})
    state = (
        "Eligible for a separate review decision" if report.approval_eligible else "Review required"
    )
    lines = [
        f"# Configuration draft · {_text(', '.join(revisions))}",
        "",
        f"**DRAFT** · {state} · Model disabled · 0 calls",
        "",
        f"Decision `{_text(draft.decision.decision_revision_id)}`",
        "",
        f"Knowledge `{_text(draft.decision.payload.knowledge_snapshot_id)}`",
        "",
        f"Validation `{report.report_hash}`",
        "",
        "## Function inventory",
        "",
        "| Function | Demand | Proposed revision | Resolution |",
        "| --- | --- | --- | --- |",
    ]
    for a in plan.assessments:
        lines.append(
            f"| {_text(a.function_id)} | {a.demand_state} | "
            f"{_text(plan.selections.get(a.function_id, '—'))} | {a.resolution} |"
        )
    lines += ["", "## Validation and open questions", ""]
    lines += [f"- **{_text(i.code)}** · {_text(i.message)}" for i in report.issues] or [
        "No blocking findings. Approval is a separate action."
    ]
    lines += [
        "",
        "## Native evidence",
        "",
        "| Workbook and sheet | Scope | Extraction | Source text |",
        "| --- | --- | --- | --- |",
    ]
    blocks = {b.block_id: b for b in order.source_blocks}
    docs = {d.document_id: d for d in order.source_documents}
    for c in order.clauses:
        if not c.raw_text.strip():
            continue
        block = blocks[c.source_span.block_id]
        loc = block.locator
        address = (
            f"{loc.sheet}!{','.join(loc.cells)}" if isinstance(loc, XlsxLocator) else block.block_id
        )
        lines.append(
            f"| {_text(docs[block.document_id].original_path)} · {_text(address)} | "
            f"{_text(c.statement_scope)} | {c.disposition} | {_text(c.raw_text)} |"
        )
    lines += [
        "",
        "## Search",
        "",
        f"{plan.search.nodes_visited} nodes visited. "
        f"Preparation {'complete' if draft.preparation.completeness.complete else 'incomplete'}. "
        f"Search {'complete' if plan.search.complete else 'incomplete'}. "
        f"Preference optimality {'verified' if plan.preference_optimal else 'unproven'}.",
        "",
        "See `preparation.json` for per-candidate comparisons and `plan.json` "
        "for branch rejections. The validation report carries its own digest.",
        "",
    ]
    return "\n".join(lines)


def write_draft(draft: Draft, destination: Path):
    rendered = markdown(draft).encode()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Choose a new output directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temp:
        folder = Path(temp) / "draft"
        folder.mkdir()
        files = {}

        def write(name, data):
            (folder / name).write_bytes(data)
            files[name] = "sha256:" + hashlib.sha256(data).hexdigest()

        for key in ("order", "discovery", "preparation", "plan", "decision", "validation"):
            write(key + ".json", canonical_json(getattr(draft, key)) + b"\n")
        write("draft.md", rendered)
        run_id = order_id(
            "RUN",
            "offline-v1",
            draft.preparation.preparation_hash,
            draft.plan.budget,
            draft.decision.payload_hash,
        )
        manifest = dict(
            schema_version="1.0",
            label="DRAFT",
            run_id=run_id,
            attempt_id=order_id("ATTEMPT", run_id, 1),
            order_snapshot_id=draft.order.order_snapshot_id,
            knowledge_snapshot_id=draft.decision.payload.knowledge_snapshot_id,
            decision_revision_id=draft.decision.decision_revision_id,
            payload_hash=draft.decision.payload_hash,
            report_hash=draft.validation.report_hash,
            discovery_policy=draft.discovery.policy,
            row_hit_hash=canonical_hash(draft.discovery.queries),
            model_mode="disabled",
            model_calls=0,
            files=files,
        )
        (folder / "manifest.json").write_bytes(canonical_json(manifest) + b"\n")
        folder.rename(destination)
    return manifest
