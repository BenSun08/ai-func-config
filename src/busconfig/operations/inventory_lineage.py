"""Verify stored review transitions using the original evidence and linking policy."""

from busconfig.domain.contracts import (
    GapConfirmation,
    ManualVerification,
    OrderInterpretation,
    ReviewedChoice,
    ReviewedDemand,
    ReviewedFact,
    ReviewState,
    ValueState,
)
from busconfig.domain.order_linking import derive_links
from busconfig.domain.order_sources import order_id
from busconfig.domain.reviews import MISSING_MICA
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.operations.inventory_sources import require
from busconfig.orders.mica_v2 import effective_source_issues
from busconfig.persistence.evidence import input_snapshot
from busconfig.review.clarifications import fact_corrections_blocked
from busconfig.review.commands import ClarifyFactCommand, ConfirmDemandCommand
from busconfig.review.lineage import recorded_answer
from busconfig.validation.candidate import valid_order_value


def _identity(request):
    return dict(
        request_hash=canonical_hash(request),
        source_revision_id=request.expected_revision_id,
        reviewer=request.actor,
        reason=request.reason,
    )


def _replace(records, item, key):
    return (*[r for r in records if getattr(r, key) != getattr(item, key)], item)


def _answer(request, parent):
    """Recover what the command recorded without re-deciding eligibility today."""
    cmd = recorded_answer(request)
    order = parent.order
    state = order.context.review or ReviewState()
    identity = _identity(request)
    if isinstance(cmd, ClarifyFactCommand):
        prior = next((r for r in state.facts if r.fact_id == cmd.fact_id), None)
        source_id = prior.source_fact_id if prior else cmd.fact_id
        fact = next(f for f in order.facts if f.fact_id == source_id)
        owner = next(i.function_id for i in order.instances if i.instance_id == fact.subject_id)
        key = fact.property
        if fact.value_state == ValueState.MISSING and order.context.language_profile == "mica-v1":
            key = MISSING_MICA.get(key, key)
        packet = parent.preparation.packets[owner]
        conditions = [s for s in packet.context.conditions if s.target == key]
        require(
            fact.assertion_ids
            and fact.value_state != ValueState.NOT_APPLICABLE
            and not fact_corrections_blocked(packet)
            and conditions
            and all(valid_order_value(s, cmd.value) for s in conditions)
        )
        record = ReviewedFact(
            **identity,
            source_fact_id=source_id,
            fact_id=order_id("FACT", order.order_snapshot_id, fact.subject_id, key),
            function_id=owner,
            subject_id=fact.subject_id,
            property=key,
            assertion_ids=fact.assertion_ids,
            value=cmd.value,
            basis=cmd.basis,
        )
        update = dict(facts=_replace(state.facts, record, "fact_id"), manual=())
    elif isinstance(cmd, ConfirmDemandCommand):
        root = next(d for d in order.root_demands if d.function_id == cmd.function_id)
        require(
            root.resolution != "CONFLICT"
            and (
                root.demand_state == "UNDETERMINED"
                or any(d.function_id == cmd.function_id for d in state.demands)
            )
        )
        record = ReviewedDemand(**identity, **request.inputs)
        update = dict(demands=_replace(state.demands, record, "function_id"), manual=())
    else:
        prep = parent.preparation
        owner, context, assessment, check = next(
            (owner, packet.context, assessment, check)
            for owner, packet in prep.packets.items()
            for assessment in prep.assessments[packet.context.context_hash]
            if assessment.config_revision_id == cmd.config_revision_id
            for check in assessment.checks
            if check.check_id == cmd.check_id and canonical_hash(check) == cmd.expected_check_hash
        )
        # Check the stored scope and verdict. Re-parsing the native clause
        # under today's reader could reject a legitimate historical check.
        require(
            check.method == "MANUAL_REVIEW"
            and check.outcome == "UNKNOWN"
            and check.reason == "UNVERIFIED_BEHAVIOR"
            and check.instance_id
            and check.applicable is not False
            and len(check.requirement_ids) == 1
            and any(
                r.requirement_id == check.requirement_ids[0]
                and r.behavior
                and r.extraction_status == "CONFIRMED"
                for r in context.requirements
            )
            and not any(c.proven_failure for c in assessment.checks)
            and not any(i.severity == "BLOCKING" for i in context.issues)
        )
        record = ManualVerification(
            **identity,
            **request.inputs,
            function_id=owner,
            knowledge_snapshot_id=parent.discovery.knowledge_snapshot_id,
        )
        update = dict(manual=_replace(state.manual, record, "check_id"))
    return state.model_copy(update=dict(update, choices=(), gaps=()))


def check_clarification(request, source, parent):
    # resolve_links selects today's policy for a new operation. Reconstruct
    # only the recorded generation, including its original alias registry.
    order = parent.order
    context = order.context.model_copy(update={"review": _answer(request, parent)})
    issues = effective_source_issues(
        context, order.assertions, order.issues[: len(order.source_issue_ids)]
    )
    base = OrderInterpretation(
        order_snapshot_id=order.order_snapshot_id,
        context=context,
        source_documents=order.source_documents,
        source_blocks=order.source_blocks,
        assertions=order.assertions,
        clauses=order.clauses,
        requirements=order.requirements,
        facts=(),
        instances=(),
        issues=issues,
        unresolved_items=tuple(i.issue_id for i in issues if i.severity == "BLOCKING"),
    )
    linked = order.model_copy(
        update={
            "context": context,
            "source_issue_ids": tuple(i.issue_id for i in issues),
            **derive_links(base, order.registry, issues),
        }
    )
    expected = input_snapshot(request.order_id, request.expected_generation + 1, linked)
    require(canonical_json(expected) == canonical_json(source))


def check_revision(request, source, parent, proof):
    active = parent.order.context.review if parent else None
    expected = active
    if request.action in {"REPLACE", "CLEAR", "CONFIRM", "REVIEW"}:
        require(parent is not None)
        knowledge = parent.discovery.knowledge_snapshot_id
        require(proof.discovery.knowledge_snapshot_id == knowledge)
        state = active or ReviewState()
        if request.action == "REVIEW":
            # The material answer has already been checked at CLARIFY.
            expected = source.context["review"]
        elif request.action == "CONFIRM":
            record = GapConfirmation(
                **_identity(request), **request.inputs, knowledge_snapshot_id=knowledge
            )
            search = parent.preparation.packets[record.function_id].candidates.search
            require(record.expected_search_hash == canonical_hash(search))
            expected = state.model_copy(
                update={"gaps": _replace(state.gaps, record, "function_id")}
            )
        else:
            owner = request.inputs["function_id"]
            record = ReviewedChoice(
                **_identity(request),
                previous_revision_id=parent.plan.selections.get(owner),
                function_id=owner,
                config_revision_id=request.inputs.get("config_revision_id"),
            )
            require((record.config_revision_id is None) == (request.action == "CLEAR"))
            expected = state.model_copy(
                update={"choices": _replace(state.choices, record, "function_id")}
            )
    require(canonical_json(proof.order.context.review) == canonical_json(expected))
