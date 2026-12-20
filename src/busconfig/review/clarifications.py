"""Build reviewed values from a previously validated working revision."""

from busconfig.domain.contracts import (
    GapConfirmation,
    ManualVerification,
    ReviewedDemand,
    ReviewedFact,
    ReviewState,
    ValueState,
)
from busconfig.domain.order_sources import order_id
from busconfig.domain.reviews import MISSING_MICA, DemandConflict, gap_supported
from busconfig.domain.serialization import canonical_hash
from busconfig.orders import mica_v2
from busconfig.persistence.records import Conflict
from busconfig.review.commands import ClarifyFactCommand, ConfirmDemandCommand
from busconfig.validation.candidate import may_verify, valid_order_value


def _record(cmd):
    return dict(
        request_hash=canonical_hash(cmd.mutation()),
        source_revision_id=cmd.expected_decision_revision_id,
        reviewer=cmd.actor,
        reason=cmd.reason,
    )


def _replace(records, item, key):
    return (*[r for r in records if getattr(r, key) != getattr(item, key)], item)


def fact_corrections_blocked(packet):
    return bool(
        packet
        and any(
            issue.code
            in {"AMBIGUOUS_JOIN", "LINK_SCOPE_LIMIT", "PARSE_INCOMPLETE", "SOURCE_REPLAY_MISMATCH"}
            for issue in packet.context.issues
        )
    )


def recorded_fact_target(order, facts, reviews, fact_id):
    """Resolve a correction against its parent before applying any new input policy."""
    previous = reviews.get(fact_id)
    source = facts.get(previous.source_fact_id if previous else fact_id)
    if not source or not source.assertion_ids or source.value_state == ValueState.NOT_APPLICABLE:
        return None
    key = source.property
    if source.value_state == ValueState.MISSING and order.context.language_profile == "mica-v1":
        key = MISSING_MICA.get(key, key)
    identifier = order_id("FACT", order.order_snapshot_id, source.subject_id, key)
    if identifier in facts and identifier != source.fact_id and not previous:
        return None
    return source, key, identifier


def _target(order, facts, reviews, fact_id):
    target = recorded_fact_target(order, facts, reviews, fact_id)
    if target and target[0].property in mica_v2.NATIVE_ONLY and mica_v2.extended_order(order):
        return None
    return target


def correctable_facts(order, packet, instances):
    """Project only addressable fields. Value and generation checks remain on submit."""
    if not packet or fact_corrections_blocked(packet):
        return {}
    facts = {f.fact_id: f for f in order.facts}
    state = order.context.review or ReviewState()
    reviews = {r.fact_id: r for r in state.facts}
    owners = {instance.instance_id for instance in instances}
    conditions = {s.target for s in packet.context.conditions}
    result = {}
    for fact in packet.context.facts:
        target = _target(order, facts, reviews, fact.fact_id)
        if not target:
            continue
        source, key, identifier = target
        if source.subject_id not in owners or key not in conditions:
            continue
        if fact.fact_id != identifier and identifier in reviews:
            continue
        result[fact.fact_id] = key
    return result


def _fact(cmd, proof, state):
    order = proof.order
    facts = {f.fact_id: f for f in order.facts}
    target = _target(order, facts, {r.fact_id: r for r in state.facts}, cmd.fact_id)
    if not target:
        raise Conflict("INVALID_FACT")
    source, key, identifier = target
    owner = next(
        (i.function_id for i in order.instances if i.instance_id == source.subject_id), None
    )
    packet = proof.preparation.packets.get(owner)
    if not packet or fact_corrections_blocked(packet):
        raise Conflict("INVALID_FACT")
    conditions = [s for s in packet.context.conditions if s.target == key]
    if not conditions or not all(valid_order_value(s, cmd.value) for s in conditions):
        raise Conflict("INVALID_FACT")
    item = ReviewedFact(
        **_record(cmd),
        function_id=owner,
        source_fact_id=source.fact_id,
        fact_id=identifier,
        subject_id=source.subject_id,
        property=key,
        value=cmd.value,
        assertion_ids=source.assertion_ids,
        basis=cmd.basis,
    )
    return item, dict(facts=_replace(state.facts, item, "fact_id"), manual=())


def _demand(cmd, order, state):
    root = next((r for r in order.root_demands if r.function_id == cmd.function_id), None)
    previous = any(d.function_id == cmd.function_id for d in state.demands)
    if (
        not root
        or root.resolution == "CONFLICT"
        or root.demand_state != "UNDETERMINED"
        and not previous
    ):
        raise Conflict("DEMAND_CONFLICT")
    item = ReviewedDemand(
        **_record(cmd), function_id=cmd.function_id, required=cmd.required, basis=cmd.basis
    )
    return item, dict(demands=_replace(state.demands, item, "function_id"), manual=())


def _manual(cmd, proof, state, knowledge):
    for owner, packet in proof.preparation.packets.items():
        for assessment in proof.preparation.assessments[packet.context.context_hash]:
            if assessment.config_revision_id != cmd.config_revision_id:
                continue
            check = next((c for c in assessment.checks if c.check_id == cmd.check_id), None)
            if (
                not check
                or canonical_hash(check) != cmd.expected_check_hash
                or not may_verify(check, packet.context)
                or any(c.proven_failure for c in assessment.checks)
                or any(i.severity == "BLOCKING" for i in packet.context.issues)
            ):
                raise Conflict("INVALID_VERIFICATION")
            item = ManualVerification(
                **_record(cmd),
                function_id=owner,
                knowledge_snapshot_id=knowledge.snapshot_id,
                basis=cmd.basis,
                check_id=cmd.check_id,
                config_revision_id=cmd.config_revision_id,
                expected_check_hash=cmd.expected_check_hash,
                tested_scope=cmd.tested_scope,
                conclusion=cmd.conclusion,
            )
            return item, dict(manual=_replace(state.manual, item, "check_id"))
    raise Conflict("INVALID_VERIFICATION")


def apply_answer(cmd, proof, knowledge):
    order = proof.order
    state = order.context.review or ReviewState()
    if isinstance(cmd, ClarifyFactCommand):
        item, updates = _fact(cmd, proof, state)
    elif isinstance(cmd, ConfirmDemandCommand):
        item, updates = _demand(cmd, order, state)
    else:
        item, updates = _manual(cmd, proof, state, knowledge)
    updated = state.model_copy(update=dict(updates, choices=(), gaps=()))
    ctx = order.context.model_copy(update={"review": updated})
    # Derived blockers are outputs. Reconstruct from source-stage issues only.
    from busconfig.domain.contracts import OrderInterpretation
    from busconfig.orders.linker import resolve_links

    issues = order.issues[: len(order.source_issue_ids)]
    base = OrderInterpretation(
        **{
            key: getattr(order, key)
            for key in OrderInterpretation.model_fields
            if key not in {"context", "facts", "instances", "issues", "unresolved_items"}
        },
        context=ctx,
        facts=(),
        instances=(),
        issues=issues,
        unresolved_items=tuple(i.issue_id for i in issues if i.severity == "BLOCKING"),
    )
    try:
        return resolve_links(base, order.registry), {item.function_id}
    except mica_v2.InvalidReviewedFact:
        raise Conflict("INVALID_FACT") from None
    except DemandConflict:
        raise Conflict("DEMAND_CONFLICT") from None
    except ValueError:
        raise Conflict("INVALID_CLARIFICATION") from None


def can_confirm_gap(proof, function_id, knowledge, search_hash):
    return (
        proof.plan.search.complete
        and function_id not in proof.plan.selections
        and any(
            a.function_id == function_id and a.demand_state == "REQUIRED"
            for a in proof.plan.assessments
        )
        and gap_supported(proof.order, proof.preparation, function_id, knowledge, search_hash)
    )


def gap_order(cmd, proof, knowledge):
    order = proof.order
    if not can_confirm_gap(proof, cmd.function_id, knowledge, cmd.expected_search_hash):
        raise Conflict("INVALID_GAP")
    item = GapConfirmation(
        **_record(cmd),
        function_id=cmd.function_id,
        knowledge_snapshot_id=knowledge.snapshot_id,
        expected_search_hash=cmd.expected_search_hash,
    )
    state = order.context.review or ReviewState()
    state = state.model_copy(update={"gaps": _replace(state.gaps, item, "function_id")})
    return order.model_copy(update={"context": order.context.model_copy(update={"review": state})})
