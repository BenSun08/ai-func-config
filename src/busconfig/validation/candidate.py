"""Versioned engineering differences from an independently constructed evidence context."""

from collections import defaultdict
from collections.abc import Mapping

from busconfig.domain.contracts import (
    AttributeSpec,
    BehaviorSpec,
    CandidateAssessment,
    CandidateCheck,
    ComparisonOperands,
    ConfigRevision,
    OrderEvidenceContext,
    Transition,
    ValueState,
)
from busconfig.domain.order_sources import order_id
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.orders import mica_v2
from busconfig.orders.replay import NativeEvidence
from busconfig.validation.behavior import verify_behavior
from busconfig.validation.composition import check_local_allocation
from busconfig.validation.conditions import evaluate, signals

VERSION = "typed-engineering-v1"
# Manual answers replace one another by subject. Keep the original v1 ID
# namespace across comparator upgrades. The complete check digest still changes.
_MANUAL_SUBJECT_NAMESPACE = "typed-engineering-v1"
SCALARS = {"BOOLEAN": bool, "INTEGER": int, "DECIMAL": (int, float), "STRING_ID": str, "ENUM": str}


def _quantity(spec, value):
    if isinstance(value, Mapping):
        if (
            set(value) != {"value", "unit"}
            or not isinstance(value["unit"], str)
            or not value["unit"].strip()
        ):
            return value, None
        return value["value"], value["unit"]
    # A native suffix is part of the declared field code. Plain numbers
    # cannot silently acquire units from a different document.
    if spec.unit == "1" or spec.unit and spec.attribute_code.endswith("_" + spec.unit):
        return value, spec.unit
    return value, None


def _members(spec, items):
    if not isinstance(items, tuple):
        return None
    if spec.value_type == "BINDING_LIST":
        if not spec.binding_fields:
            return None
        for item in items:
            if not isinstance(item, Mapping) or not all(
                isinstance(item.get(k), str) and item[k].strip() for k in spec.binding_fields
            ):
                return None
    if any(item is None or isinstance(item, str) and not item.strip() for item in items):
        return None
    keys = {canonical_json(item) for item in items}
    return keys if len(keys) == len(items) else None


def _compare(spec, pair):
    left, right = pair.order_value, pair.candidate_value
    operator = spec.comparison_operator
    kind = spec.value_type
    if spec.unit != pair.order_unit or kind in {"INTEGER", "DECIMAL"} and spec.unit is None:
        return None, "UNIT_UNRESOLVED"
    if kind == "BEHAVIOR_REFERENCE":
        return None, "BEHAVIOR_REQUIRES_VERIFICATION"
    if kind == "ENUM" and operator == "ONE_OF":
        options = (left,) if isinstance(left, str) else left
        if (
            not isinstance(options, tuple)
            or not options
            or not spec.domain
            or not all(type(v) is str and v in spec.domain for v in (*options, right))
            or len(set(options)) != len(options)
        ):
            return None, "INVALID_CHOICE_DOMAIN"
        return right in options, operator
    if kind in SCALARS and operator in {"EQ", "RANGE_WITHIN"}:
        scalar = SCALARS[kind]
        accepted = scalar if isinstance(scalar, tuple) else (scalar,)
        if type(right) not in accepted:
            return None, "CANDIDATE_TYPE"
        if operator == "RANGE_WITHIN":
            if (
                kind not in {"INTEGER", "DECIMAL"}
                or not isinstance(left, tuple)
                or len(left) != 2
                or any(type(v) not in accepted for v in left)
                or left[0] > left[1]
            ):
                return None, "RANGE_UNRESOLVED"
            return left[0] <= right <= left[1], operator
        if type(left) not in accepted or scalar is str and (not left.strip() or not right.strip()):
            return None, "ORDER_OR_CANDIDATE_TYPE"
        if kind == "ENUM" and (
            not spec.domain or left not in spec.domain or right not in spec.domain
        ):
            return None, "OUTSIDE_DECLARED_DOMAIN"
        return left == right, operator
    if kind == "ORDERED_SEQUENCE" and operator == "SEQUENCE_EQUALS":
        if not all(
            isinstance(v, tuple)
            and v
            and all(type(x) in {bool, int, float} or type(x) is str and x.strip() for x in v)
            for v in (left, right)
        ):
            return None, "SEQUENCE_UNRESOLVED"
        return canonical_json(left) == canonical_json(right), operator
    if kind in {"SET", "BINDING_LIST"} and operator in {"SET_EQUALS", "SET_CONTAINS"}:
        a, b = _members(spec, left), _members(spec, right)
        if a is None or b is None:
            return None, "MEMBERS_UNRESOLVED"
        return (a == b if operator == "SET_EQUALS" else a <= b), operator
    return None, "UNSUPPORTED_COMPARATOR"


def valid_order_value(spec, raw):
    """Validate an answer with the same types, unit and domain as a comparison."""
    value, unit = _quantity(spec, raw)
    if value is None or isinstance(raw, Mapping) and spec.value_type not in {"INTEGER", "DECIMAL"}:
        return False
    probe = value
    if (
        spec.comparison_operator in {"ONE_OF", "RANGE_WITHIN"}
        and isinstance(value, tuple)
        and value
    ):
        probe = value[0]
    pair = ComparisonOperands(
        target=spec.target, order_value=value, order_unit=unit, candidate_value=probe
    )
    return _compare(spec, pair)[0] is True


class _Observations:
    def __init__(self, context, allocation):
        self.allocation = allocation
        self.allocated = defaultdict(dict)
        if allocation:
            for key, value in allocation.fields(context.function_id):
                self.allocated[key][canonical_json(value)] = value
        self.facts = {(f.subject_id, f.property): f for f in context.facts}
        self.claims = {a.assertion_id: a for a in context.assertions}
        self.native = NativeEvidence(context)
        self.uncertain = {i.resolution_target for i in context.issues if i.code == "AMBIGUOUS_JOIN"}
        self.partial = any(
            i.code in {"LINK_SCOPE_LIMIT", "PARSE_INCOMPLETE"} for i in context.issues
        )

    def read(self, subject, key, evidence):
        state, raw = self._native(subject, key, evidence)
        allowed = self.allocated.get(key)
        if not allowed:
            return state, raw
        evidence.update(self.allocation.evidence)
        if len(allowed) != 1 or state == ValueState.KNOWN and canonical_json(raw) not in allowed:
            return ValueState.CONFLICT, None
        if state == ValueState.MISSING and (subject, key) not in self.facts and self.native.intact:
            value = next(iter(allowed.values()))
            if value is not None:
                return ValueState.KNOWN, value
        return state, raw

    def _native(self, subject, key, evidence):
        fact = self.facts.get((subject, key))
        if not fact:
            return ValueState.MISSING, None
        evidence.update((fact.fact_id, *fact.assertion_ids))
        if self.partial or subject in self.uncertain or fact.review_state == "REJECTED":
            return ValueState.MISSING, None
        if fact.value_state != ValueState.KNOWN:
            return fact.value_state, None
        if self.native.supports_review(fact):
            evidence.add(fact.resolution_method)
            return fact.value_state, fact.value
        for ref in fact.assertion_ids:
            a = self.claims[ref]
            if self.native.supports_fact(ref, fact) and a.value_state == ValueState.KNOWN:
                return fact.value_state, fact.value
        return ValueState.MISSING, None


def _field(observations, subject, revision, spec, missing_definition):
    evidence = set()
    condition_inputs = {
        k: observations.read(subject, k, evidence)[1] for k in signals(spec.applies_when)
    }
    applies = evaluate(spec.applies_when, condition_inputs)
    state, raw = observations.read(subject, spec.target, evidence)
    value, unit = _quantity(spec, raw)
    own = revision.attributes.get(spec.key)
    if own:
        evidence.update(own.evidence_ids)
    pair = ComparisonOperands(
        target=spec.target,
        order_value=value,
        order_state=state,
        order_unit=unit,
        candidate_state=own.value_state if own else ValueState.MISSING,
        candidate_value=own.value if own else None,
        candidate_unit=spec.unit,
    )
    outcome = "UNKNOWN"
    if missing_definition:
        reason = "NO_REVIEWED_DEFINITION"
    elif applies is None:
        reason = "APPLICABILITY_UNKNOWN"
    elif not applies:
        if state in {ValueState.KNOWN, ValueState.CONFLICT}:
            reason = "INAPPLICABLE_FIELD_HAS_EVIDENCE"
        else:
            outcome, reason = "NOT_APPLICABLE", "PREDICATE_FALSE"
    elif state != ValueState.KNOWN:
        reason = f"ORDER_{state}"
    elif not own or own.value_state != ValueState.KNOWN:
        reason = f"CANDIDATE_{pair.candidate_state}"
    elif (
        own.review_state != "CONFIRMED"
        or not own.evidence_ids
        or not set(own.evidence_ids) <= revision.definition_ids
    ):
        reason = "CANDIDATE_UNVERIFIED"
    elif (
        spec.target == "bindings"
        and spec.value_type == "BINDING_LIST"
        and spec.binding_fields == mica_v2.BINDING_FIELDS
        and any(d.layout_profile == "mica-pins-v2" for d in observations.native.documents.values())
        and not (mica_v2.valid_bindings(value) and mica_v2.valid_bindings(own.value))
    ):
        reason = "MEMBERS_UNRESOLVED"
    else:
        matched, reason = _compare(spec, pair)
        if matched is not None:
            outcome = "PASS" if matched else "FAIL"
    return CandidateCheck(
        check_id=order_id("CHECK", VERSION, revision.config_revision_id, subject, spec.target),
        config_revision_id=revision.config_revision_id,
        instance_id=subject,
        requirement_ids=(),
        applicable=applies,
        decision_role=spec.decision_role,
        outcome=outcome,
        method="EXACT_FIELD",
        reason=reason,
        comparator=f"{VERSION}/{spec.comparison_operator}",
        evidence_ids=tuple(evidence),
        operands=pair,
        counterexample=pair.model_dump(mode="json") if outcome == "FAIL" else None,
    )


def _scope_check(candidate, target, reason, requirement=None, *, subject=None, references=()):
    namespace = (
        _MANUAL_SUBJECT_NAMESPACE
        if reason == "UNVERIFIED_BEHAVIOR" and subject and requirement
        else VERSION
    )
    return CandidateCheck(
        check_id=order_id("CHECK", namespace, candidate.config_revision_id, target, subject),
        config_revision_id=candidate.config_revision_id,
        instance_id=subject,
        method="MANUAL_REVIEW",
        requirement_ids=(requirement.requirement_id,) if requirement else (),
        outcome="UNKNOWN",
        comparator=VERSION,
        reason=reason,
        evidence_ids=tuple(
            set(candidate.source_block_ids)
            | set(references)
            | (set(requirement.source_assertion_ids) if requirement else set())
        ),
        operands=ComparisonOperands(
            target=target,
            order_value=requirement.action if requirement else None,
            candidate_value=candidate.behavior,
        ),
    )


def may_verify(check, context):
    from busconfig.orders.replay import NativeEvidence

    if (
        check.method != "MANUAL_REVIEW"
        or check.outcome != "UNKNOWN"
        or check.reason != "UNVERIFIED_BEHAVIOR"
        or not check.instance_id
        or len(check.requirement_ids) != 1
        or check.applicable is False
    ):
        return False
    native = NativeEvidence(context)
    return native.intact and any(
        r.requirement_id == check.requirement_ids[0]
        and r.behavior
        and r.extraction_status == "CONFIRMED"
        and native.verified(r)
        and native.subjects.get(r.scope, r.scope) == check.instance_id
        for r in context.requirements
    )


def reviewed_check(check, context):
    for record in context.manual:
        if (
            record.check_id == check.check_id
            and record.config_revision_id == check.config_revision_id
            and record.function_id == context.function_id
            and record.knowledge_snapshot_id == context.knowledge_snapshot_id
            and may_verify(check, context)
        ):
            if record.expected_check_hash != canonical_hash(check):
                # A changed comparator cannot assert the old result or turn a
                # known failure into an opportunity for a generic override.
                if record.conclusion == "FAIL":
                    return check.model_copy(update={"reason": "STALE_MANUAL_FAILURE"})
                return check
            return check.model_copy(
                update={
                    "outcome": record.conclusion,
                    "applicable": True,
                    "verification_scope": record.tested_scope,
                    "reason": "SCOPED_MANUAL_VERIFICATION",
                    "evidence_ids": (*check.evidence_ids, record.request_hash),
                }
            )
    return check


def _apply_manual(
    checks: list[CandidateCheck], context: OrderEvidenceContext, revision: ConfigRevision
) -> list[CandidateCheck]:
    subjects = {c.check_id for c in checks if c.reason == "UNVERIFIED_BEHAVIOR"}
    if any(
        r.config_revision_id == revision.config_revision_id and r.check_id not in subjects
        for r in context.manual
    ):
        # Preserve every check, but do not let a new answer bypass an
        # unaddressable record for this configuration from an older version.
        reason = "UNBOUND_MANUAL_VERIFICATION"
        if not subjects:
            return [*checks, _scope_check(revision, "manual", reason)]
        return [
            c.model_copy(update={"reason": reason}) if c.check_id in subjects else c for c in checks
        ]
    return [reviewed_check(c, context) for c in checks]


def _behavior_checks(context, candidate, requirements, native, subject):
    definition = candidate.formal_behavior
    domain = context.behavior_domain
    if not requirements:
        if definition and domain:
            actual = {r.output for r in definition.rules} | set(definition.defaults)
            for output in sorted(actual.intersection(domain.material_outputs)):
                yield _scope_check(
                    candidate,
                    f"material/{output}",
                    "UNASSESSED_MATERIAL_OUTPUT",
                    subject=subject,
                    references=domain.evidence_ids,
                )
        return
    refs = {ref for r in requirements for ref in r.source_assertion_ids}
    # An unsupported restriction can exclude the only failing case. Require
    # a corrected domain before accepting a comparison within that scope.
    if (
        domain
        and domain.evidence_ids
        and (
            subject not in native.domain_owners
            or not set(domain.evidence_ids) <= native.support | native.block_support
        )
    ):
        for req in requirements:
            yield _scope_check(
                candidate, req.requirement_id, "UNVERIFIED_DOMAIN_EVIDENCE", req, subject=subject
            )
        return
    if (
        not definition
        or not domain
        or not refs
        or not refs <= native.support
        or not set(definition.evidence_ids) <= candidate.definition_ids
    ):
        for req in requirements:
            yield _scope_check(
                candidate, req.requirement_id, "UNVERIFIED_BEHAVIOR", req, subject=subject
            )
        return
    required = BehaviorSpec(
        mode="SATISFY_SPECIFIED_CONDITIONS",
        rules=tuple(
            Transition(**r.behavior.model_dump(exclude={"comparison_mode"})) for r in requirements
        ),
        evidence_ids=tuple(sorted(refs)),
    )
    verdict = verify_behavior(required, definition, domain)
    ids = tuple(sorted(r.requirement_id for r in requirements))
    yield CandidateCheck(
        check_id=order_id("CHECK", verdict.verifier_version, candidate.config_revision_id, ids),
        config_revision_id=candidate.config_revision_id,
        requirement_ids=ids,
        instance_id=subject,
        evidence_ids=verdict.evidence_ids,
        outcome=verdict.outcome,
        comparator=verdict.verifier_version,
        method="EVENT_TRACE" if "event trace" in verdict.verification_scope else "TRUTH_TABLE",
        counterexample=verdict.counterexample,
        reason=", ".join(verdict.unknowns) or verdict.outcome,
        verification_scope=verdict.verification_scope,
        operands=ComparisonOperands(
            target="behavior",
            order_value=required.model_dump(mode="json"),
            candidate_value=definition.model_dump(mode="json"),
        ),
    )


def check_behavior_member(context, candidate, requirement, joint: CandidateCheck) -> CandidateCheck:
    """Check one cited condition for explanation. Keep the joint verdict for eligibility."""
    native = NativeEvidence(context)
    if (
        joint.config_revision_id != candidate.config_revision_id
        or requirement.requirement_id not in joint.requirement_ids
        or not requirement.behavior
        or not native.verified(requirement)
        or joint.instance_id != native.subjects.get(requirement.scope, requirement.scope)
    ):
        raise ValueError("Requirement outside the verified behavior group")
    (result,) = _behavior_checks(context, candidate, (requirement,), native, joint.instance_id)
    return result


def check_candidate(
    context: OrderEvidenceContext, candidate: ConfigRevision
) -> CandidateAssessment:
    """Compare one whole released revision against every assigned device."""
    return _check_candidate(context, candidate, None)


def _check_candidate(context, candidate, allocation):
    if allocation and context.allocation_hash != canonical_hash(allocation.obligations):
        raise ValueError("Participant allocation is outside the prepared context")
    if candidate.function_id != context.function_id:
        raise ValueError("Configuration owner differs from evidence function")
    if (
        context.order_content_hash is None
        or context.family_hash is None
        or context.revision_hashes.get(candidate.config_revision_id)
        != canonical_hash((context.knowledge_snapshot_id, candidate, context.conditions))
    ):
        raise ValueError("Candidate definition differs from the pinned revision")
    observations = _Observations(context, allocation)
    scopes = tuple(
        i.instance_id for i in context.instances if i.function_id == context.function_id
    ) or (None,)
    specs = {s.target: s for s in context.conditions}
    guarded = set().union(*(signals(s.applies_when) for s in specs.values()))
    explicit = {
        observations.claims[k].property
        for e in context.excerpts
        if e.clause.projects_values
        for k in e.clause.assertion_ids
    }
    offered = {key.removeprefix("configuration/") for key in candidate.attributes}
    if allocation:
        interface = allocation.requirement.composition.interface_property
        if allocation.requirement in context.requirements:
            explicit.discard(interface)
    unspecified = (explicit - guarded | offered | set(observations.allocated)) - set(specs)
    for key in sorted(unspecified):
        specs[key] = AttributeSpec(attribute_code=key)
    checks = [
        _field(observations, subject, candidate, spec, key in unspecified)
        for subject in scopes
        for key, spec in specs.items()
    ]
    if not observations.native.intact:
        checks.append(_scope_check(candidate, "projection", "SOURCE_REPLAY_MISMATCH"))
    if candidate.applicability not in {"always", "Review against the current order"}:
        checks.append(_scope_check(candidate, "applicability", "UNSUPPORTED_APPLICABILITY"))
    if (candidate.lifecycle or "").strip().casefold() == "withdrawn":
        checks.append(_scope_check(candidate, "lifecycle", "INELIGIBLE_REVISION"))
    for binding in context.bindings:
        checks.append(
            _scope_check(
                candidate,
                f"binding/{binding.binding_id}",
                "UNVERIFIED_BINDING",
                subject=binding.source_entity_id,
                references=binding.evidence_ids,
            )
        )
    behaviors = defaultdict(list)
    obligations = defaultdict(set)
    if allocation:
        checks.append(check_local_allocation(allocation, candidate))
        for key in observations.allocated:
            for subject in scopes:
                obligations[subject, key].add(allocation.requirement.requirement_id)
            if specs[key].decision_role != "REQUIRED_CONDITION":
                checks.append(_scope_check(candidate, key, "UNCHECKED_ALLOCATION"))
    elif context.allocation_hash:
        checks.append(_scope_check(candidate, "allocation", "UNVERIFIED_ALLOCATION"))
    for r in context.requirements:
        assigned = allocation and allocation.requirement == r
        if not observations.native.verified(r):
            checks.append(
                _scope_check(candidate, r.requirement_id, "REQUIREMENT_REPLAY_MISMATCH", r)
            )
        elif r.extraction_status == "CONFIRMED" and (
            assigned or r.property_keys and not r.composition
        ):
            subject = observations.native.subjects.get(r.scope, r.scope)
            if subject not in scopes:
                checks.append(_scope_check(candidate, r.requirement_id, "UNRESOLVED_DEVICE", r))
                continue
            for key in r.property_keys:
                if key not in specs or specs[key].decision_role != "REQUIRED_CONDITION":
                    checks.append(
                        _scope_check(
                            candidate, f"{r.requirement_id}/{key}", "UNCHECKED_REQUIREMENT", r
                        )
                    )
                else:
                    obligations[subject, key].add(r.requirement_id)
        elif r.extraction_status == "CONFIRMED" and r.behavior:
            subject = observations.native.subjects.get(r.scope, r.scope)
            if subject in scopes:
                behaviors[subject].append(r)
            else:
                checks.append(_scope_check(candidate, r.requirement_id, "UNRESOLVED_DEVICE", r))
        elif r.extraction_status != "CONFIRMED" or r.action != f"Require {candidate.function_id}":
            checks.append(_scope_check(candidate, r.requirement_id, "UNVERIFIED_BEHAVIOR", r))
    for position, check in enumerate(checks):
        if check.method == "EXACT_FIELD" and check.operands:
            ids = obligations.get((check.instance_id, check.operands.target))
            if ids:
                checks[position] = check.model_copy(update={"requirement_ids": tuple(sorted(ids))})
    for subject in scopes:
        checks.extend(
            _behavior_checks(context, candidate, behaviors[subject], observations.native, subject)
        )
    if not any(
        c.decision_role == "REQUIRED_CONDITION" and c.outcome != "NOT_APPLICABLE" for c in checks
    ):
        checks.append(_scope_check(candidate, "coverage", "NO_VERIFIABLE_CONDITIONS"))
    if context.manual:
        checks = _apply_manual(checks, context, candidate)
    sufficient = not any(i.severity == "BLOCKING" for i in context.issues) and not any(
        c.outcome == "UNKNOWN" and c.decision_role == "REQUIRED_CONDITION" for c in checks
    )
    return CandidateAssessment(
        config_revision_id=candidate.config_revision_id,
        checks=tuple(checks),
        evidence_sufficient=sufficient,
        issues=context.issues,
        context_hash=context.context_hash,
    )
