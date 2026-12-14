"""Compute one stage outside database locks using only recorded inputs."""

from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.domain.contracts import ArchiveLimits
from busconfig.domain.decisions import decision_from_plan
from busconfig.domain.order_sources import order_id
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.orders.native import inspect_order_sources
from busconfig.persistence.evidence import input_snapshot
from busconfig.persistence.records import Conflict
from busconfig.pipeline import Draft
from busconfig.retrieval.candidates import discover_candidates
from busconfig.retrieval.evidence import prepare_assessments
from busconfig.review.lineage import verified_review_hash
from busconfig.selection.planner import plan_selection
from busconfig.validation.order import validate_order
from busconfig.workflow import jobs
from busconfig.workflow.records import STAGES, Checkpoint


def inspect_documents(store, documents, knowledge, *, signal_ids=(), review=None, incoming=None):
    # File labels are provenance, never filesystem destinations.
    names = {source.role: source.original_path for source in documents}
    with TemporaryDirectory(dir=store.root) as temp:
        native = []
        for i, source in enumerate(documents):
            data = (incoming or {}).get(source.byte_hash)
            if data is None:
                data = store.read(source.byte_hash, limit=ArchiveLimits().max_file_bytes)
            path = Path(temp) / f"{i}.xlsx"
            path.write_bytes(data)
            native.append(source.model_copy(update={"original_path": str(path)}))
        return inspect_order_sources(
            native,
            knowledge,
            signal_ids=tuple(signal_ids),
            review=review,
            display_names=names,
        )


def _ingest(repo, store, attempt, knowledge):
    request = attempt.request
    generation = request.expected_generation
    item = repo.snapshot(request.order_id, generation)
    if canonical_hash(item) != attempt.snapshot_hash:
        raise Conflict("INPUT_MISMATCH")
    review = None
    if parent := request.expected_decision_revision_id:
        revision = repo.revision(parent)
        if revision.payload.input_generation == generation:
            proof = repo.evidence(parent)
            proof.check(item, revision, knowledge)
            verified_review_hash(repo, request.order_id, revision, proof)
            review = proof.order.context.review
    linked, _ = inspect_documents(
        store,
        item.documents,
        knowledge,
        signal_ids=item.context.get("signal_ids", ()),
        review=review,
    )
    actual = input_snapshot(request.order_id, generation, linked)
    if canonical_json(actual) != canonical_json(item):
        raise Conflict("INPUT_MISMATCH")
    return linked


def _previous(repo, store, attempt):
    if not attempt.previous:
        raise Conflict("CHECKPOINT_MISMATCH")
    checkpoint = Checkpoint.model_validate_json(store.read(attempt.previous))
    if (
        checkpoint.run_id != attempt.run_id
        or checkpoint.stage != STAGES[STAGES.index(attempt.stage) - 1]
    ):
        raise Conflict("CHECKPOINT_MISMATCH")
    jobs.verify_checkpoint(repo.db, checkpoint, attempt.previous)
    return checkpoint


def process(repo, store, attempt):
    request = attempt.request
    knowledge = repo.knowledge(request.knowledge_snapshot_id)
    identity = dict(
        run_id=attempt.run_id,
        stage=attempt.stage,
        attempt_id=attempt.attempt_id,
        input_hash=attempt.input_hash,
    )
    if attempt.stage == "INGEST":
        return Checkpoint(**identity, order=_ingest(repo, store, attempt, knowledge))
    before = _previous(repo, store, attempt)
    order = before.order
    if attempt.stage == "ASSESS":
        discovery = discover_candidates(order, knowledge, policy=request.policy)
        preparation = prepare_assessments(
            order, knowledge, request.preparation_limit, discovery=discovery
        )
        return before.model_copy(
            update=dict(**identity, discovery=discovery, preparation=preparation)
        )
    if attempt.stage == "PLAN":
        plan = plan_selection(order, before.preparation, knowledge, request.budget)
        return before.model_copy(update=dict(**identity, plan=plan))
    if attempt.stage != "VALIDATE":
        raise Conflict("VERSION_MISMATCH")
    decision = decision_from_plan(
        order,
        before.plan,
        knowledge,
        parent_revision_id=request.expected_decision_revision_id,
        input_generation=request.expected_generation,
        decision_revision_id=order_id("REV", attempt.run_id),
    )
    # INGEST already replayed authority and every intermediate checkpoint
    # is pinned by content. External proposals never enter this argument.
    review = order.context.review
    report = validate_order(
        order,
        before.plan,
        knowledge,
        decision=decision,
        authorized_review_hash=canonical_hash(review) if review else None,
    )
    return before.model_copy(update=dict(**identity, decision=decision, validation=report))


def to_draft(output):
    draft = Draft(
        output.order,
        output.discovery,
        output.preparation,
        output.plan,
        output.decision,
        output.validation,
        canonical_hash(output.plan),
    )
    draft.check_binding()
    return draft


def summary(draft):
    unresolved = sum(
        item.resolution not in {"EXCLUDED", "PROPOSED"} for item in draft.plan.assessments
    )
    limits = sum(
        i.code in {"PREPARATION_LIMIT_REACHED", "SEARCH_LIMIT_REACHED"}
        for i in draft.validation.issues
    )
    return {
        "status": "SUCCEEDED" if draft.validation.approval_eligible else "WAITING_REVIEW",
        "decision_revision_id": draft.decision.decision_revision_id,
        "unresolved_count": unresolved + len(draft.order.residual_demands),
        "search_limits": limits,
    }
