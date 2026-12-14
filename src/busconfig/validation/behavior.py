"""Finite predicate enumeration and bounded, timestamped transition replay."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from itertools import product
from math import prod

from busconfig.domain.contracts import BehaviorCheck, BehaviorSpec, InputDomain
from busconfig.domain.serialization import canonical_json
from busconfig.validation.conditions import evaluate

VERSION = "finite-behavior-v1"
LIMIT = 4096
PARTIAL = "SATISFY_SPECIFIED_CONDITIONS"


class _Unknown(Exception):
    pass


class _Mismatch(Exception):
    def __init__(self, **details):
        self.example = details


def _same(a, b):
    return type(a) is type(b) and a == b


def _holds(condition, inputs):
    result = evaluate(condition, inputs)
    if result is None:
        raise _Unknown("Undeclared or ill-typed predicate operand")
    return result


def _validate(requirement, candidate, domain):
    if requirement.unsupported or candidate.unsupported:
        raise _Unknown(
            "Unsupported behavior: " + ", ".join((*requirement.unsupported, *candidate.unsupported))
        )
    if not requirement.rules and not requirement.defaults:
        raise _Unknown("No required behavior")
    if candidate.mode == PARTIAL or any(r.effect == "FORBID" for r in candidate.rules):
        raise _Unknown("Candidate behavior is incomplete")
    if len(requirement.rules) + len(candidate.rules) > 128 or len(domain.values) > 64:
        raise _Unknown("Local rule or signal bound exceeded")
    if not domain.values or sum(map(len, domain.values.values())) > LIMIT:
        raise _Unknown("Supply 1–4096 declared signal values")
    for key, values in domain.values.items():
        if (
            not values
            or len({canonical_json(v) for v in values}) != len(values)
            or len({type(v) for v in values}) != 1
        ):
            raise _Unknown(f"Invalid finite domain for {key}")
    for predicate in (
        domain.valid_when,
        *(p for r in (*requirement.rules, *candidate.rules) for p in (r.condition, r.reset)),
    ):
        _check_types(predicate, domain.values)


def _check_types(condition, domains):
    if condition is None:
        return
    if condition.signal:
        if condition.signal not in domains or type(condition.value) is not type(
            domains[condition.signal][0]
        ):
            raise _Unknown("Undeclared or ill-typed predicate operand")
    for part in condition.operands:
        _check_types(part, domains)


def _apply(spec, inputs, seen):
    assignments = {}
    forbidden = []
    for idx, r in enumerate(spec.rules):
        if not _holds(r.condition, inputs):
            continue
        seen.add(idx)
        if r.effect == "FORBID":
            forbidden.append(r)
            continue
        if r.output in assignments and canonical_json(assignments[r.output]) != canonical_json(
            (r.value, r.polarity)
        ):
            raise _Unknown("Ambiguous simultaneous output priority")
        assignments[r.output] = (r.value, r.polarity)
    for key, value in spec.defaults.items():
        assignments.setdefault(key, (value, None))
    return assignments, forbidden


def _check_point(requirement, candidate, domain, inputs, seen):
    expected, forbidden = _apply(requirement, inputs, seen)
    actual, _ = _apply(candidate, inputs, set())
    for rule in forbidden:
        if _same(expected.get(rule.output, (None,))[0], rule.value):
            raise _Unknown("Contradictory required and forbidden values")
        if _same(actual.get(rule.output, (None,))[0], rule.value):
            raise _Mismatch(
                inputs=inputs, output=rule.output, forbidden=rule.value, actual=rule.value
            )
    for output, (expected_value, polarity) in expected.items():
        value, level = actual.get(output, (None, None))
        if not _same(expected_value, value):
            raise _Mismatch(inputs=inputs, output=output, expected=expected_value, actual=value)
        if polarity is not None:
            if level is None:
                raise _Unknown("Candidate polarity unspecified")
            if level != polarity:
                raise _Mismatch(
                    inputs=inputs,
                    output=output,
                    attribute="polarity",
                    expected=polarity,
                    actual=level,
                )
    extras = set(actual) - set(expected)
    if extras and requirement.mode != PARTIAL:
        key = sorted(extras)[0]
        raise _Mismatch(inputs=inputs, output=key, expected=None, actual=actual[key][0])
    return extras.intersection(domain.material_outputs)


def _truth_table(requirement, candidate, domain):
    domains = domain.values
    if (
        sum(type(v[0]) is bool for v in domains.values()) > 12
        or prod(map(len, domains.values())) > LIMIT
    ):
        raise _Unknown("Domain exceeds 12 Boolean inputs or 4096 combinations before restrictions")
    names = sorted(domains)
    visited = 0
    seen = set()
    material = set()
    for row in product(*(domains[k] for k in names)):
        inputs = dict(zip(names, row, strict=True))
        if _holds(domain.valid_when, inputs):
            visited += 1
            material.update(_check_point(requirement, candidate, domain, inputs, seen))
    if not visited or len(seen) != len(requirement.rules):
        raise _Unknown("Empty domain or unexercised required clause")
    if material:
        raise _Unknown("Unassessed material output: " + ", ".join(sorted(material)))
    return f"Truth table, {visited} valid input combinations"


def _dynamic(rule):
    return (
        rule.trigger != "LEVEL"
        or rule.delay_ms is not None
        or rule.reset is not None
        or rule.timeout_ms is not None
        or rule.reset_value is not None
        or rule.reset_delay_ms is not None
        or rule.tolerance_ms != 0
    )


def _validate_timers(requirement, candidate):
    for spec in (requirement, candidate):
        outputs = set()
        for r in spec.rules:
            if r.effect != "ASSIGN" or r.output in outputs:
                raise _Unknown("Timed prohibitions or multiple drivers require manual verification")
            outputs.add(r.output)
            if r.delay_ms is None or r.output not in spec.defaults:
                raise _Unknown("Initial output or delay not specified")
            if (r.reset is not None) != (r.reset_delay_ms is not None) or (
                (r.reset is not None or r.timeout_ms is not None) != (r.reset_value is not None)
            ):
                raise _Unknown("Incomplete reset or timeout definition")
    by_output = {r.output: r for r in candidate.rules}
    for r in requirement.rules:
        other = by_output.get(r.output)
        if not other:
            raise _Unknown("No supported event rule for required output")
        if (
            r.reset
            and not other.reset
            or r.timeout_ms is not None
            and other.timeout_ms is None
            or r.polarity
            and not other.polarity
        ):
            raise _Unknown("Required reset, timeout or polarity not specified")
        if r.trigger != other.trigger:
            raise _Mismatch(
                output=r.output, attribute="trigger", expected=r.trigger, actual=other.trigger
            )
        if r.polarity and r.polarity != other.polarity:
            raise _Mismatch(
                output=r.output, attribute="polarity", expected=r.polarity, actual=other.polarity
            )


def _states(trace, domain, allowed):
    state = {}
    previous = -1
    if not trace or trace[0].ms != 0:
        raise _Unknown("Each trace must start at zero")
    for step in trace:
        if step.ms <= previous:
            raise _Unknown("Trace timestamps must strictly increase")
        state.update(step.changes)
        if (
            state.keys() != allowed.keys()
            or any((type(v), v) not in allowed[k] for k, v in state.items())
            or not _holds(domain.valid_when, state)
        ):
            raise _Unknown("Invalid or incomplete input trace")
        yield step.ms, dict(state)
        previous = step.ms


@dataclass(frozen=True)
class _Event:
    ms: int
    kind: str
    value: bool | int | str


def _simulate(rule, initial, states):
    # One driver per output. A rising reset cancels an outstanding timer.
    previous = reset_before = None
    pending = None
    events = []
    cancellations = 0
    current = initial

    def flush(until):
        nonlocal pending, current
        while pending is not None and (until is None or pending.ms <= until):
            event = pending
            pending = None
            if not _same(event.value, current):
                events.append(event)
                current = event.value
            if event.kind == "set" and rule.timeout_ms is not None:
                pending = _Event(event.ms + rule.timeout_ms, "timeout", rule.reset_value)

    for ms, state in states:
        flush(ms - 1)
        active = _holds(rule.condition, state)
        reset = _holds(rule.reset, state) if rule.reset else False
        clear = reset and reset_before is False
        fire = (
            active
            if rule.trigger == "LEVEL"
            else active and previous is False
            if rule.trigger == "RISING"
            else not active and previous is True
        )
        if (clear and fire) or pending and pending.ms == ms and (clear or fire):
            raise _Unknown("Ambiguous event priority")
        if clear:
            cancellations += int(pending is not None)
            pending = _Event(ms + rule.reset_delay_ms, "reset", rule.reset_value)
        elif fire:
            if pending is not None:
                raise _Unknown("Retrigger priority unspecified")
            pending = _Event(ms + rule.delay_ms, "set", rule.value)
        flush(ms)
        previous, reset_before = active, reset
    # Inputs remain fixed through the last pending timer expiration.
    flush(None)
    return events, cancellations


def _window(ms):
    return tuple(sorted({max(ms - 1, 0), ms, ms + 1}))


def _levels(events, initial, times):
    def at(ms):
        offset = bisect_right(events, ms, key=lambda event: event.ms)
        return events[offset - 1].value if offset else initial

    return tuple(at(ms) for ms in times)


def _compare_timeline(expected, actual, rule, index, initial, jitter):
    for i, wanted in enumerate(expected):
        got = actual[i] if i < len(actual) else None
        times = _window(wanted.ms)
        required_levels = _levels(expected, initial, times)
        observed_levels = _levels(actual, initial, times)
        if (
            got is None
            or not _same(wanted.value, got.value)
            or wanted.kind != got.kind
            or abs(wanted.ms - got.ms) + jitter > rule.tolerance_ms
            or (
                not rule.tolerance_ms
                and canonical_json(required_levels) != canonical_json(observed_levels)
            )
        ):
            raise _Mismatch(
                trace=index,
                output=rule.output,
                event=wanted.kind,
                expected_ms=wanted.ms,
                candidate_tolerance_ms=jitter,
                actual_ms=got.ms if got else None,
                expected=wanted.value,
                actual=got.value if got else None,
                samples_ms=times,
                expected_levels=required_levels,
                actual_levels=observed_levels,
            )
    if len(actual) > len(expected):
        extra = actual[len(expected)]
        raise _Mismatch(trace=index, output=rule.output, unexpected_ms=extra.ms, actual=extra.value)


def _events(requirement, candidate, domain):
    _validate_timers(requirement, candidate)
    if not domain.traces or sum(map(len, domain.traces)) > LIMIT or len(domain.traces) > 128:
        raise _Unknown("Supply 1–128 traces with at most 4096 input changes")
    by_output = {r.output: r for r in candidate.rules}
    expected_outputs = {r.output for r in requirement.rules}
    for key, value in requirement.defaults.items():
        if not _same(candidate.defaults.get(key), value):
            raise _Mismatch(ms=0, output=key, expected=value, actual=candidate.defaults.get(key))
    static = set(requirement.defaults) - expected_outputs
    if static.intersection(by_output):
        raise _Unknown("A constant output has an unassessed driver")
    extras = (set(by_output) | set(candidate.defaults)) - static
    extras.difference_update(expected_outputs)
    if extras and requirement.mode != PARTIAL:
        raise _Mismatch(unexpected_outputs=sorted(extras))
    if extras.intersection(domain.material_outputs):
        raise _Unknown("Unassessed material event output")
    seen = defaultdict(set)
    boundaries = set()
    cancellations = 0
    allowed = {k: {(type(v), v) for v in values} for k, values in domain.values.items()}
    for idx, trace in enumerate(domain.traces):
        states = tuple(_states(trace, domain, allowed))
        for r in requirement.rules:
            key = r.output
            initial = requirement.defaults[key]
            wanted, canceled = _simulate(r, initial, states)
            actual, _ = _simulate(by_output[key], initial, states)
            cancellations += canceled
            seen[key].update(e.kind for e in wanted)
            for e in wanted:
                boundaries.update(_window(e.ms))
            _compare_timeline(wanted, actual, r, idx, initial, by_output[key].tolerance_ms)
    for r in requirement.rules:
        covered = seen[r.output]
        if (
            "set" not in covered
            or r.reset
            and "reset" not in covered
            or r.timeout_ms
            and "timeout" not in covered
        ):
            raise _Unknown("Unexercised assignment, reset or timeout")
    return (
        f"{len(domain.traces)} event trace(s), {cancellations} pending timer cancellations, "
        f"boundary samples in ms {sorted(boundaries)[:48]} of {len(boundaries)}"
    )


def verify_behavior(
    requirement: BehaviorSpec, candidate: BehaviorSpec, domain: InputDomain
) -> BehaviorCheck:
    """Only a completed valid enumeration or exercised trace can produce a pass."""
    temporal = any(_dynamic(r) for r in (*requirement.rules, *candidate.rules))
    qualifier = "event trace" if temporal else "truth table"
    checked = qualifier + " incomplete"
    outcome = "PASS"
    counterexample = None
    unknowns = ()
    try:
        _validate(requirement, candidate, domain)
        checked = (_events if temporal else _truth_table)(requirement, candidate, domain)
    except _Unknown as reason:
        outcome = "UNKNOWN"
        unknowns = (str(reason),)
    except _Mismatch as mismatch:
        outcome = "FAIL"
        counterexample = mismatch.example
        checked = qualifier + " stopped on counterexample"
    if requirement.mode == PARTIAL:
        checked += ", unspecified behavior unassessed"
    return BehaviorCheck(
        outcome=outcome,
        verifier_version=VERSION,
        evidence_ids=tuple(
            sorted(set((*requirement.evidence_ids, *candidate.evidence_ids, *domain.evidence_ids)))
        ),
        counterexample=counterexample,
        verification_scope=checked,
        unknowns=unknowns,
    )
