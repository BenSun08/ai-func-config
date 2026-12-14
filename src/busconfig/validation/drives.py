"""Check a shared physical output independently of the other driver."""

from busconfig.domain.contracts import InputDomain
from busconfig.domain.serialization import canonical_json
from busconfig.validation.behavior import verify_behavior


def _boolean_conditions(rules):
    # This is a consistency check over the full Boolean space. It does not
    # confer coverage of an order requirement, input binding or timing.
    signals = set()
    pending = [t.condition for t in rules]
    while pending:
        predicate = pending.pop()
        if predicate.signal:
            if type(predicate.value) is not bool:
                return None
            signals.add(predicate.signal)
        pending.extend(predicate.operands)
    if not signals or len(signals) > 12:
        return None
    return InputDomain(values={s: (False, True) for s in sorted(signals)})


def _aliases(candidate):
    physical = {r.resource_id for r in candidate.resources if r.direction == "OUTPUT"}
    physical.update(p.signal_identity for p in candidate.ports if p.direction == "OUT")
    aliases = {name: name for name in physical}
    for port in candidate.ports:
        if port.direction == "OUT":
            if aliases.setdefault(port.name, port.signal_identity) != port.signal_identity:
                return None
    return aliases


def drive_signature(candidate, name):
    """Return None if the individual drive is ambiguous, unsupported or lacks evidence."""
    outputs = [p for p in candidate.ports if p.direction == "OUT" and p.signal_identity == name]
    interface = sorted((p.polarity_or_encoding, p.timing, p.reset) for p in outputs)
    spec = candidate.formal_behavior
    aliases = _aliases(candidate)
    if aliases is None:
        return None
    if not spec:
        return canonical_json(interface)
    if (
        spec.unsupported
        or spec.mode != "EXACT_WITHIN_DOMAIN"
        or not set(spec.evidence_ids) <= candidate.definition_ids
        or len(spec.rules) > 64
        or len(spec.defaults) > 64
        or any(r.output not in aliases for r in spec.rules)
        or not set(spec.defaults) <= aliases.keys()
    ):
        return None
    rules = tuple(
        r.model_copy(update={"output": name}) for r in spec.rules if aliases[r.output] == name
    )
    defaults = [v for key, v in spec.defaults.items() if aliases[key] == name]
    if (not rules and not defaults) or len({canonical_json(v) for v in defaults}) > 1:
        return None
    if any(
        r.polarity and any(r.polarity != p.polarity_or_encoding for p in outputs) for r in rules
    ):
        return None
    default = {name: defaults[0]} if defaults else {}
    if rules:
        domain = _boolean_conditions(rules)
        normalized = spec.model_copy(update={"rules": rules, "defaults": default})
        if domain is None or verify_behavior(normalized, normalized, domain).outcome != "PASS":
            return None
    inputs = sorted(
        (p.name, p.signal_identity, p.polarity_or_encoding, p.timing, p.reset)
        for p in candidate.ports
        if p.direction == "IN"
    )
    return canonical_json((interface, inputs, rules, default))
