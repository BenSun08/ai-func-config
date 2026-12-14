"""Three-valued evaluation of typed predicates. No expression strings."""

from operator import ge, gt, le, lt

from busconfig.domain.contracts import Predicate
from busconfig.domain.serialization import canonical_json


def signals(condition: Predicate | None) -> set[str]:
    if not condition:
        return set()
    if condition.signal:
        return {condition.signal}
    return set().union(*(signals(child) for child in condition.operands))


def evaluate(condition: Predicate | None, inputs) -> bool | None:
    if condition is None:
        return True
    if condition.signal is not None:
        value = inputs.get(condition.signal)
        if value is None or type(value) is not type(condition.value):
            return None
        if condition.operator != "EQ":
            return {"GE": ge, "GT": gt, "LE": le, "LT": lt}[condition.operator](
                value, condition.value
            )
        return canonical_json(value) == canonical_json(condition.value)
    results = [evaluate(child, inputs) for child in condition.operands]
    if condition.operator == "NOT":
        return None if results[0] is None else not results[0]
    if condition.operator == "ALL":
        return False if False in results else None if None in results else True
    return True if True in results else None if None in results else False
