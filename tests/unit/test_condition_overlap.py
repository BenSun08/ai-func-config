"""Order-side condition comparisons do not provide evidence of engineering coverage."""

import pytest

from busconfig.domain.condition_overlap import compare_conditions
from busconfig.domain.contracts import InputDomain, Predicate
from busconfig.orders.templates import parse_clause


def eq(name, value=True):
    return Predicate(operator="EQ", signal=name, value=value)


def expr(operator, *operands):
    return Predicate(operator=operator, operands=operands)


def test_differently_spelled_trigger_and_reset_are_equivalent():
    signals = frozenset({"POWER", "CLEAR", "L"})
    a, b = (
        parse_clause(text, signals).behavior
        for text in (
            "WHEN POWER = TRUE THEN SET L = FALSE RESET WHEN ANY(CLEAR=TRUE,POWER=FALSE)",
            "WHEN NOT(NOT(POWER = TRUE)) THEN SET L = TRUE "
            "RESET WHEN NOT(ALL(POWER=TRUE,CLEAR=FALSE))",
        )
    )
    assert compare_conditions(a.condition, b.condition) == "EQUIVALENT"
    assert compare_conditions(a.reset, b.reset) == "EQUIVALENT"


A, B = eq("A"), eq("B")
RED, GREEN = eq("MODE", "red"), eq("MODE", "green")


@pytest.mark.parametrize(
    ("left", "right", "relation"),
    [
        (A, expr("ANY", A, expr("ALL", A, B)), "EQUIVALENT"),
        (expr("ALL", A, B), expr("ALL", B, A), "EQUIVALENT"),
        (expr("NOT", A), eq("A", False), "EQUIVALENT"),
        (A, expr("NOT", A), "DISJOINT"),
        (expr("ALL", A, B), expr("NOT", B), "DISJOINT"),
        (expr("ALL", A, expr("NOT", A)), B, "DISJOINT"),
        (RED, GREEN, "DISJOINT"),
        (eq("N", 0), eq("N", 1), "DISJOINT"),
        (A, expr("ALL", A, B), "UNKNOWN"),
        (A, expr("ANY", A, B), "UNKNOWN"),
        (A, B, "UNKNOWN"),
        (RED, expr("NOT", GREEN), "UNKNOWN"),
        (expr("NOT", eq("N", 0)), eq("N", 1), "UNKNOWN"),
        (eq("N", False), eq("N", 0), "UNKNOWN"),
        (eq("N", True), eq("N", 1), "UNKNOWN"),
        (eq("N", "0"), eq("N", 0), "UNKNOWN"),
    ],
)
def test_logical_proofs_without_assuming_a_reachable_input(left, right, relation):
    assert compare_conditions(left, right) == compare_conditions(right, left) == relation


def test_finite_domain_restriction_can_change_the_relation():
    both = expr("ALL", A, B)
    values = {"A": (False, True), "B": (False, True)}
    assert compare_conditions(A, B, InputDomain(values=values)) == "OVERLAP"
    excluded = InputDomain(values=values, valid_when=expr("NOT", both))
    assert compare_conditions(A, B, excluded) == "DISJOINT"
    together = expr("ANY", both, expr("NOT", expr("ANY", A, B)))
    assert compare_conditions(A, B, InputDomain(values=values, valid_when=together)) == "EQUIVALENT"
    assert (
        compare_conditions(
            A, B, InputDomain(values=values, valid_when=expr("ALL", A, expr("NOT", A)))
        )
        == "UNKNOWN"
    )


def test_only_a_declared_closed_enumeration_rules_out_other_values():
    domain = InputDomain(values={"MODE": ("red", "green")})
    assert compare_conditions(RED, expr("NOT", GREEN), domain) == "EQUIVALENT"
    wider = InputDomain(values={"MODE": ("red", "green", "amber")})
    assert compare_conditions(RED, expr("NOT", GREEN), wider) == "OVERLAP"


@pytest.mark.parametrize(
    "domain",
    [
        InputDomain(values={}),
        InputDomain(values={"A": ()}),
        InputDomain(values={"A": (True, True)}),
        InputDomain(values={"A": (False, 1)}),
        InputDomain(values={"A": (0, 1)}),
        InputDomain(values={"A": (True,)}, valid_when=B),
        InputDomain(values={"A": (True,)}, valid_when=expr("ANY", A, eq("A", 1))),
        InputDomain(values={"A": (True,), "B": (True, False)}, valid_when=eq("B", 0)),
    ],
)
def test_invalid_domains_never_fall_back_to_unrestricted_comparison(domain):
    assert compare_conditions(A, A, domain) == "UNKNOWN"


def test_all_predicate_leaves_must_be_supported_even_if_masked():
    bad = Predicate(operator="GT", signal="N", value=0)
    assert compare_conditions(bad, bad) == "UNKNOWN"
    domain = InputDomain(values={"A": (True,), "B": (False,)})
    assert compare_conditions(A, expr("ANY", A, eq("B", 0)), domain) == "UNKNOWN"
    assert compare_conditions(A, expr("ANY", A, eq("C")), domain) == "UNKNOWN"


def test_enumeration_is_bounded_before_restriction():
    values = {f"S{i}": (False, True) for i in range(12)}
    all_on = expr("ALL", *(eq(name) for name in values))
    assert compare_conditions(all_on, all_on) == "EQUIVALENT"
    assert compare_conditions(eq("S1"), all_on, InputDomain(values=values)) == "OVERLAP"
    values["S12"] = (False, True)
    assert compare_conditions(all_on, eq("S12")) == "UNKNOWN"
    assert (
        compare_conditions(all_on, all_on, InputDomain(values=values, valid_when=all_on))
        == "UNKNOWN"
    )
    oversized = InputDomain(values={"N": tuple(range(4097))})
    assert compare_conditions(eq("N", 1), eq("N", 0), oversized) == "UNKNOWN"


def test_depth_and_width_are_bounded_even_with_one_input():
    deep = A
    for _ in range(13):
        deep = expr("NOT", deep)
    assert compare_conditions(A, deep) == "UNKNOWN"
    assert compare_conditions(A, expr("ALL", *((A,) * 256))) == "UNKNOWN"


def test_missing_reset_or_blank_comparison_cannot_supply_a_proof():
    assert compare_conditions(None, A) == "UNKNOWN"
    assert compare_conditions(A, None) == "UNKNOWN"
    assert compare_conditions(eq("S", " "), eq("S", " ")) == "UNKNOWN"


def test_the_full_domain_is_checked_before_projecting_relevant_inputs():
    many = {str(i): (1,) for i in range(63)}
    large = InputDomain(values={**many, "N": tuple(range(4033))})
    assert compare_conditions(eq("N", 0), eq("N", 4032), large) == "DISJOINT"
    for values in [
        {**many, "N": (0,), "extra": (1,)},
        {**many, "N": tuple(range(4034))},
        {"N": tuple(range(65)), "unused": tuple(range(64))},
        {"N": (0, 1), **{str(i): (False,) for i in range(13)}},
    ]:
        assert compare_conditions(eq("N", 0), eq("N", 1), InputDomain(values=values)) == "UNKNOWN"


def test_validity_can_relate_different_typed_signals():
    mode = expr("ANY", RED, GREEN)
    other = expr("ANY", eq("N", 0), eq("N", 1))
    same = expr("ANY", expr("ALL", mode, other), expr("NOT", expr("ANY", mode, other)))
    values = {"N": (0, 1, 2, 3), "MODE": ("amber", "red", "green")}
    assert compare_conditions(mode, other, InputDomain(values=values)) == "OVERLAP"
    for ordered in (values, dict(reversed(values.items()))):
        domain = InputDomain(values=ordered, valid_when=same)
        assert compare_conditions(mode, other, domain) == "EQUIVALENT"
