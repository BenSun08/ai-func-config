"""Bounded logical comparison of current-order conditions, independent of candidates."""

from collections import defaultdict
from functools import reduce
from math import prod
from operator import and_, or_
from typing import Literal

from busconfig.domain.contracts import InputDomain, Predicate

MAX_SOURCE_PAIRS = 256
_MAX_ROWS = 4096
_MAX_NODES = 128


def _partitions(left, right, domain):
    guard = domain.valid_when if domain is not None else None
    pending = [(p, 0) for p in (left, right, guard) if p is not None]
    literals = defaultdict(list)
    visited = 0
    while pending:
        node, depth = pending.pop()
        visited += 1
        if depth > 12 or visited + len(pending) + len(node.operands) > _MAX_NODES:
            return None
        if node.operator in {"ALL", "ANY", "NOT"}:
            pending.extend((child, depth + 1) for child in node.operands)
        elif node.operator == "EQ":
            values = literals[node.signal]
            if values and type(node.value) is not type(values[0]):
                return None
            if isinstance(node.value, str) and not node.value.strip():
                return None
            values.append(node.value)
        else:
            return None

    if domain is None:
        # For EQ every unmentioned scalar of the same type has the same truth vector.
        # None denotes that whole class, never an observed signal value.
        return {
            name: (False, True) if type(v[0]) is bool else (*dict.fromkeys(v), None)
            for name, v in literals.items()
        }

    declared = domain.values
    if not 1 <= len(declared) <= 64 or sum(map(len, declared.values())) > _MAX_ROWS:
        return None
    for choices in declared.values():
        if not choices or len(set(choices)) != len(choices):
            return None
        if any(type(choice) is not type(choices[0]) for choice in choices):
            return None
    for name, values in literals.items():
        if name not in declared or type(declared[name][0]) is not type(values[0]):
            return None
    return declared


def _masks(partitions, rows):
    # One bit per Cartesian row. Each choice holds for a block of consecutive
    # rows, then the same pattern repeats for the next signal's choices.
    masks = {}
    width = 1
    for name, choices in partitions.items():
        if len(choices) == 1:
            masks[name] = {choices[0]: (1 << rows) - 1}
            continue
        period = width * len(choices)
        block = (1 << width) - 1
        first = sum(block << offset for offset in range(0, rows, period))
        masks[name] = {value: first << (i * width) for i, value in enumerate(choices)}
        width = period
    return masks


def compare_conditions(
    left: Predicate | None,
    right: Predicate | None,
    domain: InputDomain | None = None,
    *,
    reset: bool = False,
) -> Literal["EQUIVALENT", "OVERLAP", "DISJOINT", "UNKNOWN"]:
    """Compare triggers or explicit resets. Only a supplied domain proves partial overlap.

    Without a domain, equivalence and exclusion hold over all typed EQ partitions.
    Neither proves physical reachability. Triggers with no shared true row are
    disjoint. Two reset predicates with the same empty truth set agree.
    Missing resets, event priority, delays and signal binding belong to the caller.
    """
    if left is None or right is None:
        return "UNKNOWN"
    partitions = _partitions(left, right, domain)
    if not partitions or sum(type(v[0]) is bool for v in partitions.values()) > 12:
        return "UNKNOWN"
    rows = prod(map(len, partitions.values()))
    if rows > _MAX_ROWS:
        return "UNKNOWN"
    universe = (1 << rows) - 1
    masks = _masks(partitions, rows)

    def truth(node):
        if node.operator == "EQ":
            return masks[node.signal].get(node.value, 0)
        if node.operator == "NOT":
            return universe ^ truth(node.operands[0])
        combine = and_ if node.operator == "ALL" else or_
        return reduce(combine, map(truth, node.operands))

    valid = truth(domain.valid_when) if domain is not None and domain.valid_when else universe
    if not valid:
        return "UNKNOWN"
    a, b = truth(left) & valid, truth(right) & valid
    if a == b and (a or reset):
        return "EQUIVALENT"
    if not a & b:
        return "DISJOINT"
    return "OVERLAP" if domain is not None else "UNKNOWN"
