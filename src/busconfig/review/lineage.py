"""Derive review authority from recorded actions, not from proposed evidence."""

from busconfig.domain.contracts import ReviewedChoice, ReviewState
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.persistence.evidence import input_snapshot
from busconfig.persistence.records import Conflict, Missing
from busconfig.review.clarifications import apply_answer, gap_order
from busconfig.review.commands import (
    ClarifyFactCommand,
    ClearSelectionCommand,
    ConfirmDemandCommand,
    ConfirmGapCommand,
    ManualVerificationCommand,
    ReplaceSelectionCommand,
)


def _decode(request, kind):
    item = kind(
        order_id=request.order_id,
        key=request.key,
        actor=request.actor,
        expected_generation=request.expected_generation,
        expected_decision_revision_id=request.expected_revision_id,
        reason=request.reason,
        **request.inputs,
    )
    if canonical_json(item.mutation()) != canonical_json(request):
        raise Conflict("UNVERIFIED_REVIEW")
    return item


def recorded_answer(request):
    if request.action != "CLARIFY":
        raise Conflict("UNVERIFIED_REVIEW")
    return _decode(request, _answer_kind(request))


def _answer_kind(request):
    if "fact_id" in request.inputs:
        return ClarifyFactCommand
    if "required" in request.inputs:
        return ConfirmDemandCommand
    return ManualVerificationCommand


def _apply(repo, request, active, knowledge_id, parent_reviews):
    parent = repo.revision(request.expected_revision_id)
    if (
        parent.payload.input_generation != request.expected_generation
        or parent.payload.knowledge_snapshot_id != knowledge_id
    ):
        raise Conflict("UNVERIFIED_REVIEW")
    if request.action in {"REPLACE", "CLEAR"}:
        if parent_reviews[parent.decision_revision_id] != canonical_hash(active):
            raise Conflict("UNVERIFIED_REVIEW")
        cmd = _decode(
            request,
            ReplaceSelectionCommand if request.action == "REPLACE" else ClearSelectionCommand,
        )
        choice = ReviewedChoice(
            request_hash=canonical_hash(request),
            reviewer=request.actor,
            reason=request.reason,
            source_revision_id=parent.decision_revision_id,
            previous_revision_id=parent.payload.selections.get(cmd.function_id),
            function_id=cmd.function_id,
            config_revision_id=request.inputs.get("config_revision_id"),
        )
        state = active or ReviewState()
        retained = tuple(c for c in state.choices if c.function_id != cmd.function_id)
        return state.model_copy(update={"choices": (*retained, choice)})
    source = repo.evidence(parent.decision_revision_id)
    if canonical_json(source.order.context.review) != canonical_json(active):
        raise Conflict("UNVERIFIED_REVIEW")
    knowledge = repo.knowledge(parent.payload.knowledge_snapshot_id)
    if request.action == "CLARIFY":
        order, _ = apply_answer(recorded_answer(request), source, knowledge)
        generation = request.expected_generation + 1
        expected = input_snapshot(request.order_id, generation, order)
        actual = repo.snapshot(request.order_id, generation)
        if canonical_json(expected) != canonical_json(actual):
            raise Conflict("UNVERIFIED_REVIEW")
    else:
        order = gap_order(_decode(request, ConfirmGapCommand), source, knowledge)
    return order.context.review


def _reconstruct(repo, events, revision):
    # Only the current source lineage can authorize a new approval. Walk
    # backwards to its ingestion, ignoring subsequent and unrelated events.
    segment = []
    target = revision.decision_revision_id
    for event in reversed(events):
        action = event.request.action
        if action not in {
            "RUN",
            "REPLACE",
            "CLEAR",
            "CLARIFY",
            "REVIEW",
            "CONFIRM",
            "VERIFY",
            "CREATE",
            "CONTEXT",
            "UPLOAD",
        }:
            continue
        if not segment and event.revision_id != target:
            continue
        if action in {"CREATE", "CONTEXT", "UPLOAD"}:
            break
        segment.append(event)
    if not segment:
        raise Conflict("UNVERIFIED_REVIEW")
    # Choices need the verified parent review state and the recorded
    # selection. Clarifications and gaps still require the full proof.
    parents = {
        e.request.expected_revision_id for e in segment if e.request.action in {"REPLACE", "CLEAR"}
    }
    if None in parents:
        raise Conflict("UNVERIFIED_REVIEW")
    parent_reviews = repo.parent_review_hashes(parents)
    active = None
    last = None
    pending = None
    for event in reversed(segment):
        request = event.request
        if last and last != request.expected_revision_id:
            raise Conflict("UNVERIFIED_REVIEW")
        if request.action in {"REPLACE", "CLEAR", "CONFIRM", "CLARIFY"}:
            active = _apply(
                repo, request, active, revision.payload.knowledge_snapshot_id, parent_reviews
            )
            if request.action == "CLARIFY":
                pending = request.model_copy(
                    update={"action": "REVIEW", "expected_generation": event.generation}
                )
        elif request.action == "REVIEW":
            if canonical_json(request) != canonical_json(pending):
                raise Conflict("UNVERIFIED_REVIEW")
            pending = None
        if event.revision_id:
            last = event.revision_id
    return active


def verified_review_hash(repo, order_id, revision, proof):
    try:
        with repo.history() as history:
            active = _reconstruct(history, history.events(order_id), revision)
    except (ValueError, Missing, TypeError):
        raise Conflict("UNVERIFIED_REVIEW") from None
    if canonical_json(proof.order.context.review) != canonical_json(active):
        raise Conflict("UNVERIFIED_REVIEW")
    return canonical_hash(active) if active else None
