"""Read-only decision and candidate projections. No inference, planning or storage writes."""

from collections import defaultdict

from fastapi import APIRouter, Request

from busconfig.api.boundary import FunctionSegment, PublicId
from busconfig.domain.diagnostics import public_issue_code
from busconfig.domain.order_sources import LABEL_FIELDS
from busconfig.domain.reviews import manual_report_mismatch
from busconfig.domain.serialization import canonical_hash
from busconfig.orders.native import review_problem
from busconfig.persistence.artifacts import load_artifacts
from busconfig.persistence.records import Conflict, Missing
from busconfig.retrieval.evidence import OrderIndex, function_sources
from busconfig.review.clarifications import (
    can_confirm_gap,
    correctable_facts,
    fact_corrections_blocked,
)
from busconfig.review.issue_references import IssueReferences
from busconfig.validation import order as validator
from busconfig.validation.candidate import may_verify
from busconfig.workflow.stages import check_originals

router = APIRouter()


def _source_problem(store, documents):
    try:
        check_originals(store, documents)
    except Conflict as exc:
        if str(exc) not in {
            "ARTIFACT_MISMATCH",
            "WORKBOOK_POLICY_CHANGED",
            "WORKBOOK_READER_CHANGED",
        }:
            raise
        return str(exc)
    except OSError:
        return "STORAGE_UNAVAILABLE"
    return None


def _issue_rows(order, issues, targets, row_keys, knowledge):
    """Resolve citations from every decision stage against this revision alone."""
    clauses = {c.clause_id: c for c in order.clauses}
    assertions = {a.assertion_id: a.source_block_ids for a in order.assertions}
    questions, findings = defaultdict(list), defaultdict(list)
    cited = set()
    citations = IssueReferences(order, knowledge)
    for issue in issues:
        evidence = [ref for ref in citations.resolve(issue) if isinstance(ref, str)]
        target = issue.resolution_target
        if target in targets and target in evidence:
            questions[target].append(issue.issue_id)
            cited.update(evidence)
            # The demand and its independent replay already link to the
            # exact clause. Neither adds another source finding on the row.
            if issue.code in {targets[target], "RESIDUAL_DEMAND"}:
                continue
        # A subject, configuration or baseline name alone cannot identify
        # a native row. Only a directly cited clause specifies a span.
        blocks, spans = defaultdict(set), defaultdict(list)
        for ref in dict.fromkeys(evidence):
            if clause := clauses.get(ref):
                block_id = clause.source_span.block_id
                spans[row_keys[block_id]].append(clause)
                refs = (block_id,)
            else:
                refs = assertions.get(ref, (ref,))
            for block_id in refs:
                if block_id in row_keys:
                    blocks[row_keys[block_id]].add(block_id)
        for key, refs in blocks.items():
            cited.update(refs)
            # Evidence IDs are a set. Read the spans in text order within
            # each original cell, independent of the process hash seed.
            spans[key].sort(key=lambda c: (c.source_span.block_id, c.source_span.text_span.start))
            findings[key].append(
                dict(issue_id=issue.issue_id, block_ids=sorted(refs), clauses=spans[key])
            )
    return questions, findings, cited


def _residual_evidence(order, issues, knowledge=None):
    """Share native row context without turning source issues into demands."""
    targets = {r.clause_id: r.code for r in order.residual_demands}
    if not targets and not issues:
        return ()
    context = (
        *LABEL_FIELDS,
        "Function ID",
        "Component ID",
        "Location",
        "Signed by",
        "Control description",
        "Logic description",
        "Functional logic",
        "Change indicator",
        "Baseline revision",
    )
    row_keys = {}
    supporting = set()
    blocks = {b.block_id: b for b in order.source_blocks}
    for clause in order.clauses:
        ref = clause.source_span.block_id
        key = clause.subject_id or ref
        if row_keys.setdefault(ref, key) != key:
            row_keys[ref] = ref
        if clause.statement_scope == "CURRENT_ORDER" and (
            clause.projects_values or blocks[ref].formatting.get("header") in context
        ):
            supporting.add(ref)
    # A direct citation can refer to a block with no projected clauses.
    for ref in blocks:
        row_keys.setdefault(ref, ref)
    questions, findings, cited = _issue_rows(order, issues, targets, row_keys, knowledge)
    residuals = defaultdict(list)
    for clause in order.clauses:
        if clause.clause_id in targets:
            ref = clause.source_span.block_id
            residuals[row_keys[ref]].append(
                dict(clause=clause, issue_ids=questions[clause.clause_id])
            )
            cited.add(ref)
    rows = {}
    for ref, block in blocks.items():
        key = row_keys[ref]
        if key not in residuals and key not in findings:
            continue
        if ref not in cited and ref not in supporting:
            continue
        row = rows.setdefault(
            key,
            dict(
                subject_id=key if key != ref else None,
                clauses=residuals[key],
                blocks=[],
                source_issues=findings[key],
            ),
        )
        row["blocks"].append(block)
    return tuple(rows.values())


def decision_summary(a, store):
    data = a.decision.payload
    outdated = a.report.validator_version != validator.report_version(a.evidence.order)
    manual_mismatch = manual_report_mismatch(
        a.evidence.order.context.review, data.selections, a.report
    )
    # A signed revision stays approved. New edits still require source authority.
    source_problem = review_problem(a.evidence.order) if a.current else None
    state = "DRAFT"
    if not a.current:
        state = "SUPERSEDED"
    elif a.current_approval and a.approved:
        state = "APPROVED"
    elif (
        not source_problem
        and not a.knowledge_problem
        and a.report.approval_eligible
        and not a.approval
        and not outdated
        and not manual_mismatch
    ):
        # Preflight only a potential new signature, after releasing the DB snapshot.
        # Submission must still repeat the check for an already open page.
        source_problem = _source_problem(store, a.source.documents)
        if not source_problem:
            state = "REVIEW_READY"
    issues = {item.issue_id: item for item in (*data.issues, *a.report.issues)}
    linked = a.evidence.order
    return dict(
        order_id=a.state.order_id,
        decision_revision_id=a.decision.decision_revision_id,
        **data.model_dump(mode="json", exclude={"issues"}),
        payload_hash=a.decision.payload_hash,
        validation_hash=a.report.report_hash,
        state=state,
        approval=a.approval,
        approval_superseded=bool(a.current and a.approval and not a.current_approval),
        approval_eligible=a.report.approval_eligible,
        validation_outdated=outdated,
        manual_mismatch=manual_mismatch,
        signed_manual_mismatch=a.signed_manual_mismatch,
        source_problem=source_problem,
        knowledge_problem=a.knowledge_problem,
        current=a.current,
        can_approve=state == "REVIEW_READY" and not a.approval,
        actor=a.event.request.actor,
        reason=a.event.request.reason,
        action=a.event.request.action,
        created_at=a.event.occurred_at.isoformat(),
        issues=tuple(issues.values()),
        residual_demands=linked.residual_demands,
        residual_evidence=_residual_evidence(linked, issues.values(), a.knowledge),
        documents=a.source.documents,
        clarifications=linked.clarifications,
        review=linked.context.review,
        impact=a.evidence.impact,
        report=a.report,
    )


def _check_view(check, *, manual=False):
    return dict(
        **check.model_dump(mode="json"),
        check_hash=canonical_hash(check),
        public_code=public_issue_code(check.reason) if check.reason else None,
        manual_available=manual,
    )


def _checks(packet, *, editable):
    if not packet:
        return []
    output = []
    blocked = not editable or any(i.severity == "BLOCKING" for i in packet.context.issues)
    for assessment in packet.assessments:
        hard = any(item.proven_failure for item in assessment.checks)
        for check in assessment.checks:
            manual = not (blocked or hard) and may_verify(check, packet.context)
            output.append(_check_view(check, manual=manual))
    return output


def _excluded_checks(packet, preparation):
    # The compact comparison packet only retains candidates still in scope.
    # Whole-order issues can cite checks on hard exclusions in the pinned family.
    if not packet or not packet.candidates.exclusions:
        return {}
    excluded = {item.candidate.config_revision_id for item in packet.candidates.exclusions}
    return {
        record.config_revision_id: [_check_view(check) for check in record.checks]
        for record in preparation.assessments[packet.context.context_hash]
        if record.config_revision_id in excluded
    }


def function_detail(a, function_id):
    data = a.decision.payload
    assessment = next((x for x in data.assessments if x.function_id == function_id), None)
    if assessment is None:
        raise Missing("UNKNOWN_FUNCTION")
    proof = a.evidence
    packet = proof.preparation.packets.get(function_id)
    if packet:
        context = packet.context
    else:
        index = OrderIndex(proof.order)
        index.require_catalog(a.knowledge)
        context = function_sources(index, function_id)
    review = proof.order.context.review
    if review:
        review = review.model_copy(
            update={
                group: tuple(
                    item for item in getattr(review, group) if item.function_id == function_id
                )
                for group in ("demands", "facts", "choices", "manual", "gaps")
            }
        )
    instances = [x for x in context.instances if x.function_id == function_id]
    search = packet.candidates.search if packet else None
    search_hash = canonical_hash(search) if search else None
    problem = review_problem(proof.order) if a.current else None
    editable = a.current and not problem and not a.knowledge_problem
    can_confirm = bool(
        editable and search_hash and can_confirm_gap(proof, function_id, a.knowledge, search_hash)
    )
    definitions = {
        c.config_revision_id: c
        for c in a.knowledge.config_revisions
        if c.function_id == function_id
    }
    candidates = (
        [
            dict(
                config_revision_id=c.config_revision_id,
                eligible=c.eligible,
                evidence_sufficient=c.evidence_sufficient,
                issues=c.issues,
                selected=c.config_revision_id == data.selections.get(function_id),
                definition=definitions[c.config_revision_id],
            )
            for c in packet.assessments
        ]
        if packet
        else []
    )
    return dict(
        order_id=a.state.order_id,
        decision_revision_id=a.decision.decision_revision_id,
        input_generation=data.input_generation,
        function_id=function_id,
        current=a.current,
        selected=data.selections.get(function_id),
        assessment=assessment,
        knowledge_snapshot_id=data.knowledge_snapshot_id,
        instances=instances,
        candidates=candidates,
        search=search,
        search_hash=search_hash,
        can_confirm_gap=can_confirm,
        exclusions=packet.candidates.exclusions if packet else (),
        evidence=context.source_blocks,
        documents=context.source_documents,
        requirements=context.requirements,
        facts=context.facts,
        review_problem=problem,
        knowledge_problem=a.knowledge_problem,
        fact_corrections_blocked=bool(problem or a.knowledge_problem)
        or fact_corrections_blocked(packet),
        correctable_facts=correctable_facts(proof.order, packet, instances) if editable else {},
        differences=_checks(packet, editable=editable),
        excluded_checks=_excluded_checks(packet, proof.preparation),
        packet=packet,
        review=review,
        demand_evidence=[d for d in proof.order.demand_evidence if d.function_id == function_id],
    )


@router.get("/decisions/{revision_id}")
def decision(request: Request, revision_id: PublicId):
    runner = request.app.state.runner
    return decision_summary(load_artifacts(runner.repo, revision_id), runner.store)


@router.get("/decisions/{revision_id}/functions/{function_id}")
def function(request: Request, revision_id: PublicId, function_id: FunctionSegment):
    return function_detail(load_artifacts(request.app.state.runner.repo, revision_id), function_id)
