"""Derive review authority from recorded actions, not from proposed evidence."""

from busconfig.domain.contracts import ReviewedChoice, ReviewState
from busconfig.domain.serialization import canonical_hash, canonical_json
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


def _answer_kind(request):
    if "fact_id" in request.inputs:
        return ClarifyFactCommand
    if "required" in request.inputs:
        return ConfirmDemandCommand
    return ManualVerificationCommand


def _apply(repo, request, active):
    parent = repo.revision(request.expected_revision_id)
    source = repo.evidence(parent.decision_revision_id)
    if (
        canonical_json(source.order.context.review) != canonical_json(active)
        or parent.payload.input_generation != request.expected_generation
    ):
        raise Conflict("UNVERIFIED_REVIEW")
    if request.action in {"REPLACE", "CLEAR"}:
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
    knowledge = repo.knowledge(parent.payload.knowledge_snapshot_id)
    if request.action == "CLARIFY":
        order, _ = apply_answer(_decode(request, _answer_kind(request)), source, knowledge)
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
    active = None
    last = None
    pending = None
    for event in reversed(segment):
        request = event.request
        if last and last != request.expected_revision_id:
            raise Conflict("UNVERIFIED_REVIEW")
        if request.action in {"REPLACE", "CLEAR", "CONFIRM", "CLARIFY"}:
            active = _apply(repo, request, active)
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
        active = _reconstruct(repo, repo.events(order_id), revision)
    except (ValueError, Missing, TypeError):
        raise Conflict("UNVERIFIED_REVIEW") from None
    if canonical_json(proof.order.context.review) != canonical_json(active):
        raise Conflict("UNVERIFIED_REVIEW")
    return canonical_hash(active) if active else None
