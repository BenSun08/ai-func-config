"""Verify a released, acyclic composition by driving its actual selected interfaces."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass

from busconfig.domain.contracts import (
    BehaviorCheck,
    CandidateCheck,
    ComparisonOperands,
    CompositionCheck,
    CompositionTemplate,
    Function,
    KnowledgeSnapshot,
    LinkedOrder,
    ObligationAllocation,
    ObligationResult,
    Requirement,
    SelectionMap,
)
from busconfig.domain.order_demands import pending_negatives
from busconfig.domain.order_sources import issue, order_id
from busconfig.domain.serialization import canonical_json
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot, SnapshotCompilation
from busconfig.orders.replay import NativeEvidence
from busconfig.retrieval.evidence import OrderIndex, _build_order_evidence
from busconfig.validation.behavior import _Mismatch, _simulate, _Unknown, _validate_timers
from busconfig.validation.conditions import signals

_TRACE_V1 = "connected-trace-v1"
VERSION = _TRACE_V1
CONNECTION_FIELDS = ("signal_identity", "polarity_or_encoding", "timing", "reset")


def released_templates(knowledge):
    if isinstance(knowledge, CompiledKnowledgeSnapshot):
        return knowledge.contents.compositions
    return knowledge.composition_templates


def matching_requirements(template, order):
    return tuple(
        r
        for r in order.requirements
        if r.composition and r.composition.pattern == template.requirement_pattern
    )


def allocations(template, requirements):
    return tuple(
        ObligationAllocation(
            requirement_id=r.requirement_id,
            clause_id=o.clause_id,
            template_revision_id=template.template_revision_id,
            function_id=o.function_id,
            contribution_role=o.role,
            source_assertion_ids=r.source_assertion_ids,
        )
        for r in requirements
        for o in template.obligations
    )


class _ExcludedParticipant(_Unknown):
    def __init__(self, order, excluded):
        super().__init__("Excluded composition participant")
        self.evidence = tuple(
            ref
            for item in order.demand_evidence
            if item.function_id in excluded
            for ref in item.evidence_ids
        )


def _validate_scope(template, order, knowledge, requirements, selected=None):
    if not any(
        canonical_json(t) == canonical_json(template) for t in released_templates(knowledge)
    ):
        raise _Unknown("UNSUPPORTED_COMPOSITION: no exact released template")
    if (
        not order.context
        or order.context.catalog_function_ids != knowledge.function_ids
        or len(requirements) != 1
        or selected is not None
        and len(selected) != len(template.participants)
    ):
        raise _Unknown("Missing unique order scope or selected participant")
    req = requirements[0]
    evidence = set(req.source_assertion_ids) | {
        req.requirement_id,
        req.scope,
        *template.participants,
    }
    if any(
        i.severity == "BLOCKING"
        and (
            i.code in {"PARSE_INCOMPLETE", "LINK_SCOPE_LIMIT"}
            or i.resolution_target in evidence
            or evidence.intersection(i.evidence_ids)
        )
        for i in order.issues
    ):
        raise _Unknown("Unresolved evidence in the composition scope")
    excluded = {
        a.function_id
        for a in order.root_demands
        if a.demand_state == "NOT_REQUIRED" and a.function_id in template.participants
    }
    if excluded:
        raise _ExcludedParticipant(order, excluded)
    if selected and any(
        (c.lifecycle or "").strip().casefold() == "withdrawn" for c in selected.values()
    ):
        raise _Mismatch(reason="Withdrawn composition participant")
    if not order.registry:
        raise _Unknown("Missing order link registry")
    index = OrderIndex(order)
    subject = index.subject(req.scope)
    owner = index.functions.get(subject)
    if owner not in template.participants or not any(
        a.function_id == owner and a.demand_state == "REQUIRED" for a in order.root_demands
    ):
        raise _Unknown("Request is not assigned to a required participant")
    context = _build_order_evidence(index, Function(function_id=owner), knowledge)
    native = NativeEvidence(context)
    if req not in context.requirements or not native.verified(req):
        raise _Unknown("Unverified order-side composition request")
    request = req.composition
    interface_refs = ()
    if request.interface_property:
        wire = index.facts.get((subject, request.interface_property))
        if (
            not wire
            or wire.value != request.interface_assumptions
            or not any(native.supports_fact(ref, wire) for ref in wire.assertion_ids)
        ):
            raise _Unknown("Missing current interface evidence")
        interface_refs = wire.assertion_ids
    if set(request.clauses) != set(template.required_clauses):
        raise _Unknown("Unallocated or unmatched composition clause")
    if (
        request.operating_domain != template.operating_domain
        or request.interface_assumptions != template.interface_assumptions
    ):
        raise _Unknown("Unverified operating domain or interface assumptions")
    if not template.trace or template.verification_method != "EVENT_TRACE":
        raise _Unknown("UNSUPPORTED_COMPOSITION: no reviewed trace")
    if not _within_budget(template):
        raise _Unknown("Composition trace budget exceeded")
    return interface_refs


@dataclass(frozen=True)
class LocalAllocation:
    template: CompositionTemplate
    requirement: Requirement
    obligations: tuple[ObligationAllocation, ...]

    @property
    def evidence(self):
        return (self.template.template_revision_id, *self.obligations[0].source_assertion_ids)

    def fields(self, owner):
        for item in self.template.obligations:
            if item.function_id == owner:
                yield from item.required_fields.items()


def allocation_conflicts(context, allocation: LocalAllocation, checked, clauses):
    """Group the actual field checks by participant instance, including hard exclusions."""
    owner = context.function_id
    required = defaultdict(set)
    for field, value in allocation.fields(owner):
        required[field].add(canonical_json(value))

    checks = defaultdict(list)
    for assessment in checked:
        for check in assessment.checks:
            pair = check.operands
            if (
                check.method == "EXACT_FIELD"
                and pair
                and pair.order_state == "CONFLICT"
                and pair.target in required
            ):
                checks[check.instance_id, pair.target].append(check.check_id)

    participants = ", ".join(sorted(allocation.template.participants))
    template = allocation.template.template_revision_id
    for fact in context.facts:
        field = fact.property
        ids = checks.get((fact.subject_id, field))
        # Native disputes already have their own findings. Only a known
        # participant value can disagree with the allocated value here.
        if not ids or fact.value_state != "KNOWN" or len(required[field]) != 1:
            continue
        [expected] = required[field]
        current = canonical_json(fact.value)
        if current == expected:
            continue
        assertions = (*fact.assertion_ids, *allocation.obligations[0].source_assertion_ids)
        spans = {clause for ref in assertions for clause in clauses.get(ref, ())}
        reviews = {
            r.request_hash
            for r in context.reviewed_facts
            if r.fact_id == fact.fact_id and r.request_hash == fact.resolution_method
        }
        yield issue(
            "ALLOCATION_FIELD_CONFLICT",
            context.order_snapshot_id,
            owner,
            (
                fact.fact_id,
                *fact.assertion_ids,
                allocation.requirement.requirement_id,
                *allocation.evidence,
                *spans,
                *reviews,
                *ids,
            ),
            f"Which value should {owner}.{field} use? The order specifies "
            f"{current.decode()}. The joint request for {participants} requires "
            f"{expected.decode()} under {template}. Check the current interface "
            "and correct the order value or the joint request.",
        )


def applicable_compositions(order, knowledge):
    """Resolve each required allocation before inspecting the participants' choices."""
    by_owner = {}
    issues = []
    negatives = pending_negatives(order)
    for req in order.requirements:
        if not req.composition:
            continue
        templates = [
            t
            for t in released_templates(knowledge)
            if req.composition.pattern == t.requirement_pattern
        ]
        try:
            if len(templates) != 1:
                raise _Unknown("Missing or ambiguous released composition")
            [template] = templates
            disputed = negatives.keys() & set(template.participants)
            if disputed:
                for owner in sorted(disputed):
                    issues.append(
                        issue(
                            "DEPENDENCY_CONFLICT",
                            order.order_snapshot_id,
                            owner,
                            (
                                *negatives[owner],
                                template.template_revision_id,
                                req.requirement_id,
                                *req.source_assertion_ids,
                            ),
                            "Resolve the negative claim against this required participant.",
                        )
                    )
                continue
            requests = matching_requirements(template, order)
            extra = _validate_scope(template, order, knowledge, requests)
            _expected(template)
            if set(template.participants).intersection(by_owner):
                raise _Unknown("Overlapping compositions need a joint verifier")
            for owner in template.participants:
                refs = tuple(sorted(set(req.source_assertion_ids) | set(extra)))
                local = tuple(
                    a.model_copy(update={"source_assertion_ids": refs})
                    for a in allocations(template, requests)
                    if a.function_id == owner
                )
                by_owner[owner] = LocalAllocation(template, req, local)
        except _Unknown as exc:
            excluded = exc.evidence if isinstance(exc, _ExcludedParticipant) else ()
            issues.append(
                issue(
                    "UNSUPPORTED_COMPOSITION",
                    order.order_snapshot_id,
                    req.requirement_id,
                    (*req.source_assertion_ids, *excluded),
                    str(exc),
                )
            )
    return by_owner, tuple(issues)


def participant_check_id(version, template_revision_id, revision, requirement_id):
    return order_id("CHECK", version, template_revision_id, revision, requirement_id)


def check_local_allocation(local, candidate):
    """A participant must implement its own declared inputs, outputs and ports.

    Passing this structural check never establishes the joint event trace.
    """
    owner = candidate.function_id
    template = local.template
    evidence = set(local.evidence)
    outcome, reason, example = "PASS", "LOCAL_ALLOCATION", None
    try:
        _rules(template, {owner: candidate})
        evidence.update(candidate.formal_behavior.evidence_ids)
        for connection in template.connections:
            if connection.producer == owner:
                port = _port(candidate, connection.output, "OUT")
            elif connection.consumer == owner:
                port = _port(candidate, connection.input, "IN")
            else:
                continue
            if not port:
                raise _Unknown("Missing released participant port")
            evidence.update(port.evidence_ids)
            for key in CONNECTION_FIELDS:
                if getattr(port, key) != getattr(connection, key):
                    raise _Mismatch(
                        field=key, expected=getattr(connection, key), observed=getattr(port, key)
                    )
    except _Mismatch as exc:
        outcome, reason, example = "FAIL", "INCOMPATIBLE_ALLOCATION", exc.example
    except _Unknown as exc:
        outcome, reason = "UNKNOWN", str(exc)
    return CandidateCheck(
        check_id=participant_check_id(
            VERSION,
            template.template_revision_id,
            candidate.config_revision_id,
            local.requirement.requirement_id,
        ),
        config_revision_id=candidate.config_revision_id,
        applicable=True,
        requirement_ids=(local.requirement.requirement_id,),
        outcome=outcome,
        reason=reason,
        method="APPROVED_RULE",
        comparator=VERSION + "/participant",
        evidence_ids=tuple(evidence),
        counterexample=example,
        verification_scope="Local obligations only. Joint behavior must be checked separately.",
    )


def _within_budget(template):
    return (
        len(template.trace) <= 4096
        and len(template.participants) <= 64
        and len(template.obligations) <= 256
        and len(template.connections) <= 256
    )


def _port(candidate, name, direction):
    ports = [p for p in candidate.ports if p.name == name and p.direction == direction]
    if len(ports) != 1 or not set(ports[0].evidence_ids) <= candidate.definition_ids:
        return None
    return ports[0]


def _pulse_contract(link, producer, consumer, drivers):
    """Check each actual endpoint, with no attribution to its peer."""
    _, rule, initial = drivers[link.output]
    sinks = [r for r in consumer.formal_behavior.rules if link.input in signals(r.condition)]
    if (
        not sinks
        or link.polarity_or_encoding not in {"rising", "ACTIVE_HIGH"}
        or rule.timeout_ms is None
        or rule.reset
        or link.reset != "low-after-pulse"
    ):
        raise _Unknown("Incomplete or unsupported pulse contract")
    source = {"timing": f"pulse-{rule.timeout_ms}ms"}
    if rule.polarity == "ACTIVE_LOW" or rule.value is not True:
        source["polarity_or_encoding"] = "not active high"
    if rule.reset_value is not False or initial is not False:
        source["reset"] = "not low"
    sink = {}
    if any(s.trigger != "RISING" or s.condition.value is not True for s in sinks):
        sink["polarity_or_encoding"] = "not a high rising-edge receiver"
    return (
        (producer, _port(producer, link.output, "OUT"), source),
        (consumer, _port(consumer, link.input, "IN"), sink),
    )


def _connection_checks(template, selected, requirements, drivers, version):
    ids = tuple(r.requirement_id for r in requirements)
    for link in template.connections:
        producer, consumer = selected[link.producer], selected[link.consumer]
        for candidate, port, actual in _pulse_contract(link, producer, consumer, drivers):
            refs = {template.template_revision_id, *candidate.formal_behavior.evidence_ids}
            refs.update(i for r in requirements for i in r.source_assertion_ids)
            if port:
                refs.update(port.evidence_ids)
            for key in CONNECTION_FIELDS:
                target = f"{link.producer}/{link.output}->{link.consumer}/{link.input}/{key}"
                expected = getattr(link, key)
                values = (getattr(port, key, None),)
                if key in actual:
                    values += (actual[key],)
                result = (
                    "FAIL"
                    if any(v is not None and v != expected for v in values)
                    else "UNKNOWN"
                    if None in values
                    else "PASS"
                )
                yield CandidateCheck(
                    check_id=order_id(
                        "PORT",
                        template.template_revision_id,
                        target,
                        candidate.config_revision_id,
                        producer.config_revision_id,
                        consumer.config_revision_id,
                    ),
                    config_revision_id=candidate.config_revision_id,
                    requirement_ids=ids,
                    evidence_ids=tuple(refs),
                    outcome=result,
                    method="EXACT_FIELD",
                    comparator=version,
                    reason=key,
                    operands=ComparisonOperands(
                        target=target, order_value=expected, candidate_value=values
                    ),
                    counterexample={"expected": expected, "observed": values}
                    if result == "FAIL"
                    else None,
                )


def _expected(template):
    trace = template.trace
    if trace[0].ms != 0 or any(a.ms >= b.ms for a, b in zip(trace, trace[1:])):
        raise _Unknown("Invalid reviewed trace timestamps")
    if trace[0].witnesses:
        raise _Unknown("Initial state cannot witness an obligation")
    evidence = set()
    outputs = {p for o in template.obligations for p in o.outputs}
    if outputs != set(trace[0].changes):
        raise _Unknown("Every declared output needs an initial level")
    states = dict(trace[0].changes)
    for step in trace[1:]:
        if not set(step.inputs) <= set(trace[0].inputs):
            raise _Unknown("Trace does not initialize every external input")
        for name, value in step.changes.items():
            if name not in states or canonical_json(value) == canonical_json(states[name]):
                raise _Unknown("Trace contains an invalid output change")
            states[name] = value
        for clause in step.witnesses:
            owners = [o for o in template.obligations if o.clause_id == clause]
            if not owners or not all(set(o.outputs) & step.changes.keys() for o in owners):
                raise _Unknown("Witness has no corresponding declared output change")
            evidence.add(clause)
    if evidence != set(template.required_clauses):
        raise _Unknown("Missing trace witness for an allocated obligation")
    return {step.ms: dict(step.changes) for step in trace if step.changes}


def _rules(template, selected):
    drivers = {}
    for owner, c in selected.items():
        spec = c.formal_behavior
        if (
            not spec
            or spec.unsupported
            or spec.mode != "EXACT_WITHIN_DOMAIN"
            or not set(spec.evidence_ids) <= c.definition_ids
        ):
            raise _Unknown("Unsupported or unbound participant behavior")
        _validate_timers(spec, spec)
        obligations = [o for o in template.obligations if o.function_id == owner]
        for obligation in obligations:
            for key, required in obligation.required_fields.items():
                actual = c.attributes.get(f"configuration/{key}")
                if (
                    required is None
                    or not actual
                    or actual.value_state != "KNOWN"
                    or actual.review_state != "CONFIRMED"
                    or not actual.evidence_ids
                    or not set(actual.evidence_ids) <= c.definition_ids
                ):
                    raise _Unknown(f"Unverified allocated field {key}")
                if canonical_json(actual.value) != canonical_json(required):
                    raise _Mismatch(
                        function=owner, field=key, expected=required, observed=actual.value
                    )
        expected = {key for o in obligations for key in o.outputs}
        actual = {r.output for r in spec.rules} | set(spec.defaults)
        if actual - expected:
            raise _Mismatch(function=owner, unexpected_outputs=sorted(actual - expected))
        if expected != {r.output for r in spec.rules}:
            raise _Unknown("Incomplete output obligation")
        used = defaultdict(set)
        for r in spec.rules:
            if r.tolerance_ms:
                raise _Unknown("Exact trace cannot certify a nonzero timing tolerance")
            if r.trigger != "RISING" or any(
                p and (p.operator != "EQ" or type(p.value) is not bool)
                for p in (r.condition, r.reset)
            ):
                raise _Unknown("Only direct Boolean edge witnesses are supported")
            if r.output in drivers:
                raise _Mismatch(output=r.output, reason="Multiple output owners")
            used[r.output] = signals(r.condition) | signals(r.reset)
            drivers[r.output] = (owner, r, spec.defaults[r.output])
        for o in obligations:
            if (
                not o.inputs
                or not o.outputs
                or not set(o.inputs) <= set().union(*(used[k] for k in o.outputs))
            ):
                raise _Unknown("An assigned input is unused by its stated output")
        declared = {k for o in obligations for k in o.inputs}
        if set().union(*used.values()) - declared:
            raise _Unknown("Undeclared interaction")
    return drivers


def _joint_trace(template, drivers, reference):
    connected = {template.participants[0]}
    for _ in template.participants:
        for link in template.connections:
            if connected.intersection((link.consumer, link.producer)):
                connected.update((link.consumer, link.producer))
    if connected != set(template.participants):
        raise _Unknown("Disconnected participant")
    external = set(template.trace[0].inputs)
    links = {(c.consumer, c.input): c.output for c in template.connections}
    if external.intersection(drivers) or any(key in external for _, key in links):
        raise _Unknown("Conflicting external and driven signal names")
    changes = defaultdict(dict)
    pending = sorted(drivers)
    computed = {}
    while pending:
        ready = []
        for name in pending:
            owner, rule, initial = drivers[name]
            inputs = signals(rule.condition) | signals(rule.reset)
            internal = {key: links[owner, key] for key in inputs if (owner, key) in links}
            if not set(internal.values()) <= computed.keys():
                continue
            if inputs - internal.keys() - external:
                raise _Unknown("Unknown external input")
            # Never inject expected output changes as simulated events.
            timeline = defaultdict(dict)
            for step in template.trace:
                if step.inputs:
                    timeline[step.ms].update({k: v for k, v in step.inputs.items() if k in inputs})
            for key, origin in internal.items():
                timeline[0][key] = drivers[origin][2]
                for event in computed[origin]:
                    timeline[event.ms][key] = event.value
            states = []
            state = {}
            for ms, delta in sorted(timeline.items()):
                if delta:
                    state.update(delta)
                    states.append((ms, dict(state)))
            if not states or states[0][0] != 0 or len(states) > 4096:
                raise _Unknown("Incomplete initial state or joint event budget exceeded")
            events, _ = _simulate(rule, initial, states)
            changes[0][name] = initial
            for event in events:
                changes[event.ms][name] = event.value
            computed[name] = events
            ready.append(name)
        if not ready:
            raise _Unknown("Feedback or unresolved connection")
        pending = [name for name in pending if name not in computed]
    for ms in sorted(reference.keys() | changes.keys()):
        expected = reference.get(ms, {})
        actual = changes.get(ms, {})
        if canonical_json(expected) != canonical_json(actual):
            differences = sorted(
                k
                for k in expected.keys() | actual.keys()
                if canonical_json(expected.get(k)) != canonical_json(actual.get(k))
            )
            raise _Mismatch(ms=ms, expected=expected, actual=actual, outputs=differences)
    causes = {}
    for name, events in computed.items():
        _, rule, _ = drivers[name]
        for event in events:
            if event.kind != "timeout":
                causes[name, event.ms] = signals(
                    rule.reset if event.kind == "reset" else rule.condition
                )
    for step in template.trace:
        for clause in step.witnesses:
            for o in template.obligations:
                if o.clause_id == clause and not any(
                    set(o.inputs) <= causes.get((output, step.ms), set()) for output in o.outputs
                ):
                    raise _Unknown("Witness does not exercise the allocated input")
    times = [step.ms for step in template.trace][:64]
    return f"Connected trace in ms {times}, {len(template.trace)} steps"


def _allocation_result(template, allocation, result):
    times = [s.ms for s in template.trace if allocation.clause_id in s.witnesses]
    title = f"{allocation.function_id} {allocation.clause_id} {allocation.contribution_role}"
    details = f"{title} at reviewed ms {times[:64]}. {result.verification_scope}"
    update = {"verification_scope": details}
    # Do not blame every participant for one mismatched connection or output.
    outputs = {
        name
        for o in template.obligations
        if (o.function_id, o.clause_id, o.role)
        == (allocation.function_id, allocation.clause_id, allocation.contribution_role)
        for name in o.outputs
    }
    if result.outcome == "FAIL" and (
        result.counterexample.get("ms") not in times
        or not outputs.intersection(result.counterexample.get("outputs", ()))
    ):
        update.update(
            outcome="UNKNOWN",
            counterexample=None,
            unknowns=("Joint verification failed outside this obligation",),
        )
    return ObligationResult(allocation=allocation, result=result.model_copy(update=update))


def joint_trace_check(
    result: CompositionCheck, revision: str, requirement_id: str
) -> CandidateCheck:
    """The validation row for one participant in a successful trace."""
    verdict = result.behavior
    return CandidateCheck(
        check_id=order_id("JOINT", result.template_revision_id, revision, requirement_id),
        config_revision_id=revision,
        requirement_ids=(requirement_id,),
        outcome="PASS",
        comparator=verdict.verifier_version,
        method="EVENT_TRACE",
        evidence_ids=verdict.evidence_ids,
        applicable=True,
        verification_scope=verdict.verification_scope,
    )


def verify_composition(
    template: CompositionTemplate,
    selections: SelectionMap,
    order: LinkedOrder,
    knowledge: KnowledgeSnapshot,
) -> CompositionCheck:
    if isinstance(knowledge, CompiledKnowledgeSnapshot):
        SnapshotCompilation(
            draft_snapshot=knowledge, issues=knowledge.contents.issues
        ).validated_snapshot()
    return _trace_v1(template, selections, order, knowledge, VERSION)


def replay_composition(template, selections, order, knowledge, *, version: str) -> CompositionCheck:
    """Historical proof only. Normal validation always runs the active implementation."""
    if version not in {VERSION, _TRACE_V1}:
        raise ValueError("Unknown composition verifier")
    if isinstance(knowledge, CompiledKnowledgeSnapshot):
        SnapshotCompilation(
            draft_snapshot=knowledge, issues=knowledge.contents.issues
        ).recorded_problem()
    return _trace_v1(template, selections, order, knowledge, version)


def _trace_v1(template, selections, order, knowledge, version):
    if not isinstance(selections, Mapping) or any(type(v) is not str for v in selections.values()):
        raise ValueError("One scalar selection required per function")
    revisions = {c.config_revision_id: c for c in knowledge.config_revisions}
    selected = {}
    for owner, ref in selections.items():
        if ref not in revisions or revisions[ref].function_id != owner:
            raise ValueError("Configuration owner or snapshot mismatch")
        if owner in template.participants:
            selected[owner] = revisions[ref]
    requirements = matching_requirements(template, order)
    refs = {template.template_revision_id}
    refs.update(ref for r in requirements for ref in r.source_assertion_ids)
    refs.update(ref for c in selected.values() for ref in c.definition_ids)
    checks = ()
    unknowns = ()
    example = None
    status = "PASS"
    scope = "Joint trace incomplete"
    try:
        negatives = pending_negatives(order)
        disputed = negatives.keys() & set(template.participants)
        if disputed:
            refs.update(ref for owner in disputed for ref in negatives[owner])
            raise _Unknown("Required participant has an unresolved negative claim")
        refs.update(_validate_scope(template, order, knowledge, requirements, selected))
        reference = _expected(template)
        drivers = _rules(template, selected)
        for o in template.obligations:
            for key in o.required_fields:
                refs.update(selected[o.function_id].attributes[f"configuration/{key}"].evidence_ids)
        checks = tuple(_connection_checks(template, selected, requirements, drivers, version))
        for check in checks:
            if check.outcome == "FAIL":
                raise _Mismatch(connection=check.operands.target, difference=check.counterexample)
        if any(c.outcome == "UNKNOWN" for c in checks):
            raise _Unknown("Missing released port declaration")
        scope = _joint_trace(template, drivers, reference)
    except _Mismatch as mismatch:
        status, example = "FAIL", mismatch.example
    except _Unknown as problem:
        if isinstance(problem, _ExcludedParticipant):
            refs.update(problem.evidence)
        status, unknowns = "UNKNOWN", (str(problem),)
    result = BehaviorCheck(
        outcome=status,
        verifier_version=version,
        verification_scope=scope,
        evidence_ids=tuple(sorted(refs)),
        counterexample=example,
        unknowns=unknowns,
    )
    obligations = ()
    if len(requirements) == 1 and _within_budget(template):
        obligations = tuple(
            _allocation_result(template, a, result) for a in allocations(template, requirements)
        )
    return CompositionCheck(
        template_revision_id=template.template_revision_id,
        obligation_results=obligations,
        connection_checks=checks,
        behavior=result,
        remaining_unknowns=tuple(
            sorted(set(unknowns) | {u for r in obligations for u in r.result.unknowns})
        ),
    )
