"""Resolve reviewed order-side identity and preserve competing cross-table links."""

import re
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations

from busconfig.domain.contracts import (
    AliasRegistry,
    Clarification,
    EntityLink,
    FunctionInstance,
    OrderInterpretation,
    ResolvedFact,
    ValueState,
)
from busconfig.domain.order_demands import build_demands
from busconfig.domain.order_sources import (
    CUSTOM_LINK_POLICY,
    ENDPOINT,
    LABEL_FIELDS,
    MAX_LINK_GROUP,
    NATIVE_FIELDS,
    NATIVE_ID,
    SIGNAL_IDENTITY,
    SIGNAL_PROPERTIES,
    V4_OR_LATER,
    V6_OR_LATER,
    V7_OR_LATER,
    V8_OR_LATER,
    V9_OR_LATER,
    empty_review_slot,
    invalid_identity,
    is_explicit_function_id,
    is_function_id,
    issue,
    order_id,
    placeholder,
    projected_assertion_ids,
    schedule_literal,
)
from busconfig.domain.schedule_facts import ScheduleFacts
from busconfig.domain.serialization import canonical_json

_IDENTITY_FIELDS = frozenset(
    {
        *LABEL_FIELDS,
        "Location",
        "Component ID",
        "Function ID",
        "Current connection",
        *SIGNAL_IDENTITY,
    }
)
_FACT_FIELDS = NATIVE_FIELDS.difference(LABEL_FIELDS)


@dataclass(frozen=True)
class Observation:
    subject: str
    profile: str
    labels: frozenset[str]
    location: str | None
    native_id: str | None
    alias_id: str | None
    function_id: str | None
    owner_claims: frozenset[str]
    endpoint: str | None
    signal: tuple[str, ...] | None
    evidence: tuple[str, ...]

    @property
    def entity_id(self):
        # Contradictory native and reviewed identities cannot substitute for each other.
        return self.native_id or self.alias_id


def _observations(order, registry, native):
    docs = {d.document_id: d.layout_profile for d in order.source_documents}
    profiles = {b.block_id: docs[b.document_id] for b in order.source_blocks}
    reviewed = {(r.layout_profile, r.label, r.location): r for r in registry.aliases}
    policies = {(p.layout_profile, p.subject): p for p in registry.completeness_policies}
    fitment_rows = {a.subject_id for a in native if a.property == "Fitted"}
    rows = defaultdict(dict)
    for assertion in native:
        if assertion.property in _IDENTITY_FIELDS:
            rows[assertion.subject_id][assertion.property] = assertion
    for subject, fields in sorted(rows.items()):

        def text(field):
            a = fields.get(field)
            return a.value if a and type(a.value) is str and a.value.strip() else None

        labels = {value for key in LABEL_FIELDS if (value := text(key))}
        label = next(iter(labels)) if len(labels) == 1 else None
        profile = profiles[next(iter(fields.values())).source_block_ids[0]]
        location = text("Location")
        custom = order.context.link_policy == CUSTOM_LINK_POLICY
        signal = tuple(text(k) for k in SIGNAL_IDENTITY)
        # The four fields form one scope. An omitted signal is fine, but
        # partial evidence must not vanish behind a matching endpoint.
        invalid = custom and (
            any(invalid_identity(a) for a in fields.values()) or (any(signal) and not all(signal))
        )
        # Multiple label columns can supply independent owner claims. Keep all
        # applicable references until their entity and function scopes agree.
        names = () if invalid else sorted(labels) if custom else (label,)
        aliases = [item for name in names if (item := reviewed.get((profile, name, location)))]
        alias_ids = {item.entity_id for item in aliases}
        row_policies = [
            item
            for name in names
            if subject in fitment_rows and (item := policies.get((profile, name)))
        ]
        native_id = text("Component ID")
        native_id = native_id if native_id and re.fullmatch(NATIVE_ID, native_id) else None
        supplied_function = text("Function ID")
        # An unknown token passes the identifier grammar but supplies no owner.
        if order.context.link_policy in V8_OR_LATER and placeholder(supplied_function):
            supplied_function = None
        function = (
            supplied_function
            if is_explicit_function_id(supplied_function)
            else label
            if is_function_id(label)
            else None
        )
        reviewed_functions = {item.function_id for item in (*aliases, *row_policies)}
        owners = reviewed_functions | ({function} if function else set())
        # A dedicated ID is wider than the F-* label syntax. It cannot
        # erase a second native identifier from the same current row.
        if custom:
            owners.update(name for name in labels if is_function_id(name))
        elif order.context.link_policy in V9_OR_LATER and is_function_id(label):
            owners.add(label)
        disputed = len(owners) > 1 or len(alias_ids) > 1
        disputed |= bool(native_id and alias_ids and native_id not in alias_ids)
        endpoint = text("Current connection")
        evidence = {
            ref
            for a in fields.values()
            if invalid or a.value_state is ValueState.KNOWN
            for ref in a.source_block_ids
        }
        evidence.update(item.source_ref for item in (*aliases, *row_policies))
        yield (
            Observation(
                subject,
                profile,
                frozenset(labels) if custom or label else frozenset(),
                location,
                native_id,
                next(iter(alias_ids)) if len(alias_ids) == 1 else None,
                function or next(iter(sorted(owners)), None),
                frozenset(owners),
                endpoint if endpoint and ENDPOINT.fullmatch(endpoint) else None,
                signal if all(signal) else None,
                tuple(sorted(evidence)),
            ),
            disputed,
            invalid,
        )


def _compare(left, right):
    same_entity = left.entity_id and left.entity_id == right.entity_id
    if (left.entity_id and right.entity_id and not same_entity) or (
        left.location and right.location and left.location != right.location
    ):
        return ("UNCERTAIN" if same_entity else "REJECTED"), "DISTINCT_COMPONENT_SCOPE"
    if left.function_id and right.function_id and left.function_id != right.function_id:
        return ("UNCERTAIN" if same_entity else "REJECTED"), "DISTINCT_FUNCTION_SCOPE"
    if same_entity:
        method = (
            "EXACT_COMPONENT_ID"
            if left.native_id and left.native_id == right.native_id
            else "REVIEWED_ALIAS"
        )
        return "ACCEPTED", method
    if left.endpoint and right.endpoint and left.endpoint != right.endpoint:
        return "REJECTED", "DISTINCT_ENDPOINT"
    if left.signal and right.signal and left.signal != right.signal:
        return "REJECTED", "DISTINCT_SIGNAL_SCOPE"
    # Two different sets of labels can both lack a single policy subject.
    if left.labels == right.labels:
        if left.endpoint and left.endpoint == right.endpoint:
            return "ACCEPTED", "SCOPED_ENDPOINT"
        if left.signal and left.signal == right.signal:
            return "ACCEPTED", "SCOPED_SIGNAL"
    return "UNCERTAIN", "INSUFFICIENT_SCOPE"


def _link_rows(order, observations, disputed):
    scope = order.order_snapshot_id
    by_key = defaultdict(list)
    for obs in observations.values():
        for kind, key in (
            ("entity", obs.entity_id),
            *(("label", label) for label in sorted(obs.labels)),
            ("endpoint", obs.endpoint),
            ("signal", obs.signal),
        ):
            if key:
                by_key[kind, key].append(obs.subject)

    pairs, oversized, issues = set(), set(), []
    for (kind, key), members in by_key.items():
        if len(members) > MAX_LINK_GROUP:
            oversized.update(members)
            target = order_id("LINK-GROUP", scope, kind, key)
            issues.append(
                issue(
                    "LINK_SCOPE_LIMIT",
                    scope,
                    target,
                    [ref for member in members for ref in observations[member].evidence],
                    f"Provide narrower identity scope for this {kind} group.",
                )
            )
        else:
            pairs.update(combinations(members, 2))

    decisions = {}
    neighbors = defaultdict(set)
    weak = set()
    blocked_rows = disputed | oversized
    for left, right in sorted(pairs):
        disposition, method = _compare(observations[left], observations[right])
        if disposition == "ACCEPTED" and {left, right} & blocked_rows:
            disposition, method = "UNCERTAIN", "UNRESOLVED_IDENTITY_SCOPE"
        decisions[left, right] = disposition, method
        if disposition == "ACCEPTED":
            neighbors[left].add(right)
            neighbors[right].add(left)
        elif disposition == "UNCERTAIN":
            weak.update((left, right))

    # A path of structural matches cannot bridge two mutually incompatible rows.
    # A third, unresolved possibility also prevents a structural match from becoming a fact.
    canonical = {}
    reconsider = set()
    visited = set()
    for subject in sorted(neighbors):
        if subject in visited:
            continue
        group, pending = {subject}, [subject]
        while pending:
            adjacent = neighbors[pending.pop()] - group
            group.update(adjacent)
            pending.extend(adjacent)
        visited.update(group)
        complete = all(len(neighbors[member]) == len(group) - 1 for member in group)
        exact = all(
            observations[member].entity_id
            and observations[member].entity_id == observations[subject].entity_id
            for member in group
        )
        if complete and (exact or not group & weak):
            canonical.update(dict.fromkeys(group, min(group)))
        else:
            reconsider.update(group)

    links = []
    uncertain_evidence = defaultdict(set)
    for (left, right), (disposition, method) in decisions.items():
        if disposition == "ACCEPTED" and left in reconsider:
            disposition, method = "UNCERTAIN", "COMPETING_IDENTITY_SCOPE"
        evidence = set(observations[left].evidence) | set(observations[right].evidence)
        link = EntityLink(
            link_id=order_id("LINK", scope, left, right),
            source_entity_id=left,
            target_entity_id=right,
            relationship="SAME_ORDER_ENTITY",
            evidence_ids=tuple(sorted(evidence)),
            method=method,
            review_state="UNREVIEWED",
            disposition=disposition,
        )
        links.append(link)
        if disposition == "UNCERTAIN":
            for subject in (left, right):
                uncertain_evidence[canonical.get(subject, subject)].update(
                    evidence | {link.link_id}
                )
    for subject, evidence in uncertain_evidence.items():
        issues.append(
            issue(
                "AMBIGUOUS_JOIN",
                scope,
                subject,
                evidence,
                "Which device, location, controller endpoint or signal does this row describe?",
            )
        )
    return canonical, links, issues


def _signal_context(order, current, canonical, facts):
    """Check description claims after entity links, keeping each signal on its own switch."""
    if order.context.language_profile != "mica-v1" or not any(
        d.layout_profile == f"mica-{d.role}-v2" for d in order.source_documents
    ):
        return
    assignments = {
        ref
        for c in order.clauses
        if c.template_id in {"property-v1", "property-json-v1"}
        for ref in c.assertion_ids
    }
    if not assignments:
        return
    # Resolve only the mode assertions named by the answer. The switch's
    # own CAN declaration and dedicated fields still require native evidence.
    reviewed_modes = {}
    if order.context.link_policy in {"order-link-v3", *V4_OR_LATER}:
        reviewed_modes = {
            ref: fact.value
            for fact in facts
            if fact.property == "connection_mode" and fact.review_state == "CONFIRMED"
            for ref in fact.assertion_ids
        }
    signals = SIGNAL_PROPERTIES
    groups = defaultdict(list)
    for a in current:
        if a.property in signals or a.property == "connection_mode":
            groups[canonical.get(a.subject_id, a.subject_id)].append(a)
    for subject, claims in sorted(groups.items()):
        if not any(a.assertion_id in assignments for a in claims):
            continue
        modes = [a for a in claims if a.property == "connection_mode"]
        values = [reviewed_modes.get(a.assertion_id, a.value) for a in modes]
        if not any(a.property in signals for a in claims) and "CAN" not in values:
            continue
        if "HARDWIRED" in values:
            code = "SOURCE_CONFLICT"
            question = "Resolve the CAN and hardwired descriptions of this component."
        elif not any(a.assertion_id not in assignments and a.value == "CAN" for a in modes):
            code = "SIGNAL_DEFINITION_MISSING"
            question = "Supply the switch's own CAN identifier and signal definition."
        else:
            # Row checks require every dedicated signal cell. Disagreement
            # with a valid native field is handled by fact resolution.
            continue
        refs = [ref for a in claims for ref in (a.assertion_id, *a.source_block_ids)]
        yield issue(code, order.order_snapshot_id, subject, refs, question)


def _coalesce_scalars(groups):
    """Keep one review target when native cells have exact typed projections."""
    from busconfig.domain.reviews import MISSING_MICA

    scalar = {
        **MISSING_MICA,
        "Network ID": "network",
        "Signal ID": "signal",
        "Frame format": "frame_format",
    }
    for (subject, header), raw in list(groups.items()):
        key = scalar.get(header)
        if not key or not (typed := groups.get((subject, key))):
            continue
        values = {canonical_json(a.value) for a in raw if a.value_state == ValueState.KNOWN}
        if len(values) < 2 and not (
            header in {"Current connection", "Mechanism"}
            and any(a.value_state == ValueState.MISSING for a in raw)
        ):
            continue
        # The original assertions and cell spans stay in the immutable ledger.
        # A different interpretation (e.g. a call interface) keeps its own vote.
        projections = {(a.source_block_ids, canonical_json(a.value)) for a in typed}
        blanks = []
        for cell in raw:
            if cell.value_state == ValueState.MISSING and header in MISSING_MICA:
                blanks.append(cell)
            elif (
                cell.value_state != ValueState.KNOWN
                or (
                    cell.source_block_ids,
                    canonical_json(cell.value),
                )
                not in projections
            ):
                break
        else:
            # A missing slot contributes evidence but no value. In particular
            # a description cannot close the cell's original issue by itself.
            typed.extend(blanks)
            del groups[subject, header]


def _review_slots(order, claims, blocks, derived_ids):
    """Read native v2 whitespace like the field validator without changing the ledger."""
    if order.context.link_policy not in V7_OR_LATER or order.context.language_profile != "mica-v1":
        return claims
    documents = {
        d.document_id
        for d in order.source_documents
        if d.layout_profile in {"mica-pins-v2", "mica-switches-v2"}
    }
    return [
        a.model_copy(update={"value_state": ValueState.MISSING, "value": None})
        if a.assertion_id not in derived_ids
        and empty_review_slot(a)
        and blocks[a.source_block_ids[0]].document_id in documents
        else a
        for a in claims
    ]


def _resolve_facts(order, current, canonical):
    groups = defaultdict(list)
    for claim in current:
        groups[canonical.get(claim.subject_id, claim.subject_id), claim.property].append(claim)
    if order.context.link_policy in V6_OR_LATER and order.context.language_profile == "mica-v1":
        _coalesce_scalars(groups)
    facts, issues = [], []
    for (subject, prop), claims in sorted(groups.items()):
        known = {
            canonical_json(a.value): a.value for a in claims if a.value_state == ValueState.KNOWN
        }
        states = {a.value_state for a in claims} - {ValueState.MISSING}
        if len(known) > 1 or len(states) > 1 or ValueState.CONFLICT in states:
            state, value = ValueState.CONFLICT, None
        elif known:
            state, value = ValueState.KNOWN, next(iter(known.values()))
        else:
            state, value = next(iter(states), ValueState.MISSING), None
        fact = ResolvedFact(
            fact_id=order_id("FACT", order.order_snapshot_id, subject, prop),
            order_snapshot_id=order.order_snapshot_id,
            subject_id=subject,
            property=prop,
            value_state=state,
            value=value,
            assertion_ids=tuple(a.assertion_id for a in claims),
            resolution_method="CURRENT_ASSERTION_AGREEMENT",
            review_state="UNREVIEWED",
        )
        facts.append(fact)
        if state == ValueState.CONFLICT:
            issues.append(
                issue(
                    "SOURCE_CONFLICT",
                    order.order_snapshot_id,
                    fact.fact_id,
                    [a.assertion_id for a in claims]
                    + [b for a in claims for b in a.source_block_ids],
                    f"Confirm the current value of {prop} for this device; the sources disagree.",
                )
            )
    return tuple(facts), issues


def derive_links(order: OrderInterpretation, aliases: AliasRegistry, source_issues):
    """Produce the linked order, residual inventory, and evidence-backed questions."""
    if order.context is None:
        raise ValueError("Linking requires the order interpretation context and native ledger")
    blocks = {b.block_id: b for b in order.source_blocks}
    current = [
        a
        for a in order.assertions
        if a.statement_scope == "CURRENT_ORDER"
        and a.review_state != "REJECTED"
        and all(blocks[ref].effective_status == "CURRENT" for ref in a.source_block_ids)
    ]
    derived_ids = projected_assertion_ids(order)
    native = [a for a in current if a.assertion_id not in derived_ids]
    observations, issues = {}, list(source_issues)
    # Repeated placeholders cannot establish an exact identity across sheets.
    disputed = {i.resolution_target for i in issues if i.code == "IDENTITY_INCOMPLETE"}
    for obs, identity_disputed, invalid in _observations(order, aliases, native):
        if invalid:
            disputed.add(obs.subject)
            issues.append(
                issue(
                    "IDENTITY_INCOMPLETE",
                    order.order_snapshot_id,
                    obs.subject,
                    obs.evidence,
                    "Confirm the device, location and any endpoint or signal IDs on this row.",
                )
            )
        if identity_disputed:
            disputed.add(obs.subject)
            issues.append(
                issue(
                    "SOURCE_CONFLICT",
                    order.order_snapshot_id,
                    obs.subject,
                    obs.evidence,
                    "Confirm the component and function against the reviewed identity scope.",
                )
            )
        observations[obs.subject] = obs
    canonical, links, link_issues = _link_rows(order, observations, disputed)
    fact_claims = [
        a
        for a in current
        if a.property in _FACT_FIELDS
        or a.assertion_id in derived_ids
        or (a.property not in LABEL_FIELDS and schedule_literal(blocks[a.source_block_ids[0]]))
    ]
    from busconfig.domain.reviews import apply_fact_answers

    schedule = ScheduleFacts(order, current) if order.context.schedule else None
    if schedule:
        fact_claims = schedule.scalar_claims(fact_claims, canonical, issues)
    slots = _review_slots(order, fact_claims, blocks, derived_ids)
    facts, fact_issues = _resolve_facts(order, slots, canonical)
    facts, fact_issues = apply_fact_answers(order, facts, fact_issues)
    issues.extend((*link_issues, *fact_issues))
    issues.extend(_signal_context(order, current, canonical, facts))
    functions = defaultdict(set)
    for obs in observations.values():
        if obs.function_id and obs.subject not in disputed:
            functions[canonical.get(obs.subject, obs.subject)].add(obs.function_id)
    instance_ids = {canonical.get(a.subject_id, a.subject_id) for a in current}
    instances = tuple(
        FunctionInstance(
            instance_id=subject,
            scope=subject,
            function_id=next(iter(functions[subject])) if len(functions[subject]) == 1 else None,
        )
        for subject in sorted(instance_ids)
    )
    demand = build_demands(
        order,
        aliases,
        native,
        observations,
        canonical,
        instances,
        facts,
        issues,
        source_issues,
        schedule,
    )
    return dict(
        issues=tuple(issues),
        unresolved_items=tuple(i.issue_id for i in issues if i.severity == "BLOCKING"),
        facts=facts,
        instances=instances,
        links=tuple(links),
        clarifications=tuple(
            Clarification(
                issue_id=i.issue_id,
                target=i.resolution_target,
                question=i.message,
                evidence_ids=i.evidence_ids,
            )
            for i in issues
            if i.severity == "BLOCKING"
        ),
        **demand,
    )
