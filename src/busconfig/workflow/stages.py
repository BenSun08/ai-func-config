"""Compute one stage outside database locks using only recorded inputs."""

from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.domain.contracts import ArchiveLimits, OrderContext
from busconfig.domain.decisions import decision_from_plan
from busconfig.domain.order_sources import (
    CURRENT_LINK_POLICIES,
    order_id,
    outdated_links,
    reserved_review,
)
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import check_stored_workbook
from busconfig.orders.mica import native_order_id
from busconfig.orders.native import (
    ReadingChanged,
    current_reader,
    inspect_order_sources,
    link_order_receipts,
    stored_layout,
)
from busconfig.persistence.evidence import input_snapshot
from busconfig.persistence.records import Conflict
from busconfig.pipeline import Draft
from busconfig.retrieval import candidates
from busconfig.retrieval.evidence import prepare_assessments
from busconfig.review.lineage import verified_review_hash
from busconfig.selection.planner import plan_selection
from busconfig.validation import order as validator
from busconfig.workflow import jobs, telemetry
from busconfig.workflow.records import STAGES, Checkpoint


def _prior_context(snapshot):
    context = dict(snapshot.context)
    if "linked_order_v1" not in context:
        # Only a new, empty order may start with native profile defaults.
        if (
            snapshot.input_generation
            or snapshot.documents
            or set(context) - {"label", "signal_ids", "knowledge_snapshot_id"}
        ):
            raise Conflict("UNSUPPORTED_ORDER_CONTEXT")
        return None
    context.pop("linked_order_v1")
    try:
        prior = OrderContext.model_validate_json(canonical_json(context))
    except ValueError:
        raise Conflict("UNSUPPORTED_ORDER_CONTEXT") from None
    if prior.order_snapshot_id != snapshot.snapshot_id:
        raise Conflict("INPUT_MISMATCH")
    return prior


def retired_review(snapshot):
    """An old answer can be the sole reason the original interpretation is obsolete."""
    prior = _prior_context(snapshot)
    return bool(prior and prior.link_policy not in CURRENT_LINK_POLICIES and reserved_review(prior))


def replay_problem(snapshot, receipts, context):
    """Compare fresh receipts for the same inventory with its original reviewed ledger."""
    prior = _prior_context(snapshot)
    if prior is None:
        raise Conflict("UNSUPPORTED_ORDER_CONTEXT")
    # A current custom order can carry a different policy from a Mica order.
    # Only replay against the original catalog can establish the exact match.
    if prior.link_policy and prior.link_policy not in CURRENT_LINK_POLICIES:
        return "WORKBOOK_READER_CHANGED"
    # On a deliberate full replacement these bytes can have new filenames.
    # Check the original display names and active answers before treating a
    # difference as a real change of interpretation.
    docs = {d.document_id: d for d in snapshot.documents}

    def original_document(record):
        return record.model_copy(update={"document": docs[record.document.document_id]})

    parsed = tuple(original_document(r) for r in receipts)
    decisions = tuple(original_document(s) for s in context.selection_sources)
    original = context.model_copy(
        update={
            "order_snapshot_id": native_order_id([r.document for r in parsed], decisions),
            "catalog_function_ids": prior.catalog_function_ids,
            "review": prior.review,
            "selection_sources": decisions,
        }
    )
    try:
        replay = link_order_receipts(parsed, original)
    except ValueError:
        # The upload itself has already parsed. Applying the prior review
        # to the new interpretation can fail with conflicting evidence.
        return "UNSUPPORTED_ORDER_CONTEXT"
    if replay.context.link_policy != prior.link_policy:
        return "WORKBOOK_READER_CHANGED"
    recorded = input_snapshot(snapshot.order_id, snapshot.input_generation, replay)
    if canonical_json(recorded) != canonical_json(snapshot):
        return "UNSUPPORTED_ORDER_CONTEXT"
    return None


def inspect_documents(
    store, documents, knowledge, *, snapshot, review=None, incoming=None, rebind=False
):
    if any(not current_reader(source) for source in documents):
        raise Conflict("WORKBOOK_READER_CHANGED")
    prior = _prior_context(snapshot)
    # File labels are provenance, never filesystem destinations.
    names = {source.role: source.original_path for source in documents}
    with TemporaryDirectory() as temp:
        native = []
        for i, source in enumerate(documents):
            data = (incoming or {}).get(source.byte_hash)
            if data is None:
                data = store.read(source.byte_hash, limit=ArchiveLimits().max_file_bytes)
            path = Path(temp) / f"{i}.xlsx"
            path.write_bytes(data)
            native.append(source.model_copy(update={"original_path": str(path)}))
        try:
            linked, receipts = inspect_order_sources(
                native,
                knowledge,
                signal_ids=() if prior else tuple(snapshot.context.get("signal_ids", ())),
                prior_context=prior,
                review=review,
                display_names=names,
            )
        except ReadingChanged:
            raise Conflict("WORKBOOK_READER_CHANGED") from None
    if prior and not incoming and not rebind and linked.context.link_policy != prior.link_policy:
        raise Conflict("WORKBOOK_READER_CHANGED")
    if rebind:
        # A release-only change must first reproduce the existing source ledger,
        # including the reviewed alias registry and any accepted corrections.
        if problem := replay_problem(snapshot, receipts, linked.context):
            raise Conflict(problem)
    return linked, receipts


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
            if outdated_links(proof.order):
                raise Conflict("WORKBOOK_READER_CHANGED")
            proof.check(item, revision, knowledge)
            verified_review_hash(repo, request.order_id, revision, proof)
            review = proof.order.context.review
    linked, _ = inspect_documents(
        store,
        item.documents,
        knowledge,
        snapshot=item,
        review=review,
    )
    actual = input_snapshot(request.order_id, generation, linked)
    if canonical_json(actual) != canonical_json(item):
        # If a stricter package policy exposed formerly hidden evidence,
        # report that actionable cause without replacing the historic ledger.
        check_originals(store, item.documents)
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


def check_originals(store, documents, *, require_visible=True):
    """Verify raw bytes outside database locks before publishing a new result."""
    limits = ArchiveLimits()
    for doc in documents:
        if not current_reader(doc):
            raise Conflict("WORKBOOK_READER_CHANGED")
        data = store.read(doc.byte_hash, limit=limits.max_file_bytes)
        try:
            check_stored_workbook(
                data, limits, require_visible=require_visible, profile=stored_layout(doc)
            )
        except ArchiveGuardError:
            raise Conflict("WORKBOOK_POLICY_CHANGED") from None


def _check_discovery(trace):
    fields = candidates.DiscoveryTrace.model_fields
    if (
        trace.row_limit != candidates.ROW_LIMIT
        or trace.index_version != fields["index_version"].default
        or trace.scoring_version != fields["scoring_version"].default
    ):
        raise Conflict("CHECKPOINT_MISMATCH")
    # Verify the recorded passes too. A truncated search can carry the expected header.
    limits = {"LEXICAL": candidates.ROW_LIMIT, "BROAD": candidates.BROAD_LIMIT}
    searches = [q.search for q in trace.queries]
    searches.extend(trace.explorations.values())
    for search in searches:
        if not search.passes or any(
            p.method not in limits or p.limit != limits[p.method] for p in search.passes
        ):
            raise Conflict("CHECKPOINT_MISMATCH")


def check_output(repo, store, attempt, output):
    """Check what the stage actually produced, not only its envelope."""
    request = attempt.request
    if output.stage == "INGEST":
        snapshot = input_snapshot(request.order_id, request.expected_generation, output.order)
        if canonical_hash(snapshot) != attempt.snapshot_hash or output.advice is not None:
            raise Conflict("CHECKPOINT_MISMATCH")
        # The order input deliberately excludes choice and gap decisions.
        review = None
        if parent := request.expected_decision_revision_id:
            if repo.revision(parent).payload.input_generation == request.expected_generation:
                review = repo.evidence(parent).order.context.review
        if canonical_json(output.order.context.review) != canonical_json(review):
            raise Conflict("CHECKPOINT_MISMATCH")
        return
    before = _previous(repo, store, attempt)
    # Type equality alone can equate zero and false. Compare canonical bytes.
    inherited = ["order"]
    if output.stage in ("PLAN", "VALIDATE"):
        inherited.extend(("discovery", "preparation", "advice"))
    if output.stage == "VALIDATE":
        inherited.append("plan")
    if any(
        canonical_json(getattr(output, k)) != canonical_json(getattr(before, k)) for k in inherited
    ):
        raise Conflict("CHECKPOINT_MISMATCH")
    prep = output.preparation
    trace = output.discovery
    _check_discovery(trace)
    if (
        trace.policy != request.policy
        or prep.policy != request.policy
        or prep.row_limit != trace.row_limit
        or prep.candidate_pool is not None
        or trace.knowledge_snapshot_id != request.knowledge_snapshot_id
        or trace.order_snapshot_id != output.order.order_snapshot_id
        or trace.order_content_hash != canonical_hash(output.order)
        or prep.order_content_hash != trace.order_content_hash
        or prep.discovery_hash != canonical_hash(trace)
        or prep.limit != request.preparation_limit
        or (output.advice is not None) != (attempt.model_pin is not None)
        or (
            output.stage == "ASSESS"
            and output.advice
            and not telemetry.matches(attempt, prep, output.advice)
        )
    ):
        raise Conflict("CHECKPOINT_MISMATCH")
    if plan := output.plan:
        if (
            plan.budget != request.budget
            or plan.preparation_hash != prep.preparation_hash
            or plan.discovery_policy != request.policy
            or plan.row_limit != prep.row_limit
            or plan.candidate_pool is not None
            or plan.preparation_limit != request.preparation_limit
        ):
            raise Conflict("CHECKPOINT_MISMATCH")
    if output.stage == "VALIDATE":
        if output.decision.decision_revision_id != order_id(
            "REV", attempt.run_id
        ) or output.validation.validator_version != validator.report_version(output.order):
            raise Conflict("CHECKPOINT_MISMATCH")
        # Ordinary sheets retain obscured cells in the unresolved ledger.
        # Keep approval and external selection sources on the strict path.
        check_originals(
            store,
            output.order.source_documents,
            require_visible=output.validation.approval_eligible,
        )
        check_originals(store, (s.document for s in output.order.context.selection_sources))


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
        discovery = candidates.discover_candidates(
            order, knowledge, policy=request.policy, row_limit=candidates.ROW_LIMIT
        )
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
    report = validator.validate_order(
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
