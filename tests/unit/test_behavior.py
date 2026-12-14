"""Finite truth tables and explicitly bounded stateful checks, E16–E18."""

import pytest

from busconfig.domain.contracts import Predicate


def eq(name, value=True):
    return Predicate(operator="EQ", signal=name, value=value)


def rule(when, output="L", value=True, **extras):
    from busconfig.domain.contracts import Transition

    return Transition(condition=when, output=output, value=value, **extras)


def spec(*rules, partial=False, defaults=None, **kw):
    from busconfig.domain.contracts import BehaviorSpec

    return BehaviorSpec(
        rules=tuple(rules),
        mode="SATISFY_SPECIFIED_CONDITIONS" if partial else "EXACT_WITHIN_DOMAIN",
        defaults=defaults or {},
        evidence_ids=("RAW",),
        **kw,
    )


def inputs(values=None, **kw):
    from busconfig.domain.contracts import InputDomain

    return InputDomain(
        values={"A": (True, False), "B": (True, False)} if values is None else values, **kw
    )


def compare(left, right, domain=None):
    from busconfig.validation.behavior import verify_behavior

    result = verify_behavior(left, right, domain or inputs())
    assert result.verification_scope and "RAW" in result.evidence_ids
    assert type(result).model_validate_json(result.model_dump_json()) == result
    return result


def test_or_and_difference_has_counterexample():
    difference = compare(
        *[spec(rule(Predicate(operator=op, operands=(eq("A"), eq("B"))))) for op in ("ANY", "ALL")]
    )
    assert difference.outcome == "FAIL"
    assert dict(difference.counterexample["inputs"]) == {"A": True, "B": False}
    assert difference.counterexample["expected"] is True
    assert difference.counterexample["output"] == "L"


def test_polarity_reversal_fails():
    result = compare(
        spec(rule(eq("A"), polarity="ACTIVE_HIGH")), spec(rule(eq("A"), polarity="ACTIVE_LOW"))
    )
    assert result.outcome == "FAIL" and result.counterexample["attribute"] == "polarity"
    assert (
        compare(spec(rule(eq("A"), polarity="ACTIVE_HIGH")), spec(rule(eq("A")))).outcome
        == "UNKNOWN"
    )


def test_partial_scope_preserves_unassessed_behavior_but_surfaces_material_extras():
    a = rule(eq("A"))
    candidate = spec(a, rule(eq("B"), "SHARED"))
    row = compare(spec(a, partial=True), candidate)
    assert row.outcome == "PASS" and "unassessed" in row.verification_scope
    assert compare(spec(a), candidate).outcome == "FAIL"
    result = compare(spec(a, partial=True), candidate, inputs(material_outputs=("SHARED",)))
    assert result.outcome == "UNKNOWN" and result.unknowns
    prohibited = rule(eq("B"), "SHARED", effect="FORBID")
    assert compare(spec(a, prohibited, partial=True), candidate).outcome == "FAIL"


def test_threshold_enum_and_validity_predicate():
    domain = inputs({"mode": ("ON", "OFF"), "load": (9, 10, 11)}, valid_when=eq("mode", "ON"))
    requirement = spec(rule(Predicate(operator="GE", signal="load", value=10)))
    result = compare(requirement, requirement, domain)
    assert result.outcome == "PASS" and "3 valid" in result.verification_scope
    mismatch = compare(
        requirement, spec(rule(Predicate(operator="GT", signal="load", value=10))), domain
    )
    assert mismatch.counterexample["inputs"]["load"] == 10


def test_exhaustive_bound_before_constraints_and_no_vacuous_success():
    booleans = {f"I{i}": (True, False) for i in range(13)}
    request = spec(rule(eq("I0")))
    assert compare(request, request, inputs(booleans, valid_when=eq("I0"))).outcome == "UNKNOWN"
    booleans.pop("I12")
    row = compare(request, request, inputs(booleans))
    assert row.outcome == "PASS" and "4096 valid" in row.verification_scope
    for domain in [
        inputs({}),
        inputs({"I0": (0, 1)}),
        inputs({"I0": (False,)}),
        inputs({"I0": (True,)}, valid_when=eq("I0", False)),
    ]:
        assert compare(request, request, domain).outcome == "UNKNOWN"


def test_ambiguous_priority_and_unsupported_behavior_are_unknown():
    a = rule(eq("A"))
    for other in (spec(a, rule(eq("B"), value=False)), spec(a, unsupported=("protocol",))):
        result = compare(spec(a), other)
        assert result.outcome == "UNKNOWN" and result.unknowns
    assert compare(spec(a), spec(rule(eq("A"), value=1))).outcome == "FAIL"


def events(*rows, **kwargs):
    from busconfig.domain.contracts import TimedInput

    return inputs(
        traces=(tuple(TimedInput(ms=ms, changes=values) for ms, values in rows),), **kwargs
    )


def latch(delay=3000, reset=True, **kwargs):
    predicate = eq("B") if reset is True else reset
    opts = {"reset": predicate, "reset_value": False, "reset_delay_ms": 0} if reset else {}
    opts.update(kwargs)
    return spec(rule(eq("A"), trigger="RISING", delay_ms=delay, **opts), defaults={"L": False})


def bench():
    return events((0, {"A": False, "B": False}), (5, {"A": True}), (40005, {"B": True}))


def test_delay_factor_ten_fails():
    result = compare(latch(), latch(30000), bench())
    assert result.outcome == "FAIL"
    assert result.counterexample["expected_ms"] == 3005
    assert result.counterexample["actual_ms"] == 30005
    assert result.counterexample["samples_ms"] == (3004, 3005, 3006)


@pytest.mark.parametrize(
    "other",
    [
        lambda: latch(reset=False),
        lambda: latch(reset_delay_ms=None),
        lambda: latch(None),
        lambda: latch(reset_value=None),
    ],
)
def test_missing_reset_is_unknown(other):
    result = compare(latch(), other(), bench())
    assert result.outcome == "UNKNOWN" and result.unknowns


def test_tolerance_and_reset_boundary():
    expected = latch(tolerance_ms=2)
    result = compare(expected, latch(3002), bench())
    assert result.outcome == "PASS" and "trace" in result.verification_scope
    assert "3004" in result.verification_scope and "3006" in result.verification_scope
    assert compare(expected, latch(3003), bench()).outcome == "FAIL"
    assert compare(expected, latch(reset_delay_ms=12), bench()).outcome == "FAIL"
    assert compare(expected, latch(), inputs()).outcome == "UNKNOWN"


def test_held_edge_retrigger_and_pending_reset_cancellation():
    domain = events(
        (0, {"A": False, "B": False}),
        (1, {"A": True}),
        (2, {"B": True}),
        (3, {"B": False}),
        (5, {"A": False}),
        (8, {"A": True}),
        (15, {"B": True}),
    )
    observed = compare(latch(3), latch(3), domain)
    assert observed.outcome == "PASS" and "cancel" in observed.verification_scope
    assert compare(latch(3), latch(3, reset=eq("B", False)), domain).outcome != "PASS"


def test_timeout_must_be_specified_and_exercised():
    expected = latch(3, reset=False, timeout_ms=5, reset_value=False)
    assert compare(expected, latch(3, reset=False), bench()).outcome == "UNKNOWN"
    assert compare(expected, expected, bench()).outcome == "PASS"
    assert (
        compare(expected, latch(3, reset=False, timeout_ms=6, reset_value=False), bench()).outcome
        == "FAIL"
    )


def test_trace_requires_valid_inputs_order_and_actual_reset_coverage():
    for domain in (
        events((0, {"A": False, "B": False}), (1, {"A": True})),
        events((0, {"A": False, "B": False}), (1, {"A": True}), (1, {"B": True})),
        events((0, {"A": 0, "B": False}), (1, {"A": True}), (4000, {"B": True})),
        events((0, {"A": False}), (1, {"A": True}), (4000, {"B": True})),
    ):
        result = compare(latch(), latch(), domain)
        assert result.outcome == "UNKNOWN" and result.unknowns


def test_mismatched_trigger_and_initial_state_are_not_hidden_by_trace():
    expected = latch()
    level = spec(
        rule(
            eq("A"),
            trigger="LEVEL",
            delay_ms=3000,
            reset=eq("B"),
            reset_value=False,
            reset_delay_ms=0,
        ),
        defaults={"L": False},
    )
    row = compare(expected, level, bench())
    assert row.outcome == "FAIL" and row.counterexample["attribute"] == "trigger"
    initial = expected.model_copy(update={"defaults": {"L": True}})
    assert compare(expected, initial, bench()).outcome == "FAIL"
    extra = expected.model_copy(update={"defaults": {"L": False, "SECOND": True}})
    assert compare(extra, expected, bench()).outcome != "PASS"


def test_boundary_measurements_expose_the_actual_delayed_output():
    result = compare(latch(), latch(30000), bench())
    point = result.counterexample
    assert point["expected_levels"] == (False, True, True)
    assert point["actual_levels"] == (False, False, False)


def test_native_requirement_compares_against_the_pinned_candidate(tmp_path):
    from test_order_interpretation import interpret, link, source
    from test_retrieval import catalog, config

    from busconfig.domain.contracts import Function
    from busconfig.retrieval.evidence import build_order_evidence
    from busconfig.validation.candidate import check_candidate

    row = {
        "Item": "F-LAMP",
        "Control description": "WHEN ANY(A = TRUE, B = TRUE) THEN SET L = TRUE",
    }
    order = link(
        interpret(
            source(tmp_path, "LOGIC", [row]), signal_ids=("A", "B", "L"), behavior_domain=inputs()
        )
    )
    for op, status in (("ALL", "FAIL"), ("ANY", "PASS")):
        candidate = config("C", "F-LAMP").model_copy(
            update={
                "applicability": "always",
                "source_block_ids": ("RAW",),
                "formal_behavior": spec(rule(Predicate(operator=op, operands=(eq("A"), eq("B"))))),
            }
        )
        knowledge = catalog([candidate], "F-LAMP")
        ctx = build_order_evidence(order, Function(function_id="F-LAMP"), knowledge)
        assessment = check_candidate(ctx, candidate)
        assert assessment.eligible == (op == "ANY")
        [check] = assessment.checks
        assert check.outcome == status and check.method == "TRUTH_TABLE"
        assert check.requirement_ids == (ctx.requirements[0].requirement_id,)
        assert "RAW" in check.evidence_ids and check.verification_scope
        assert check.operands.order_value and check.operands.candidate_value
        if op == "ALL":
            assert check.counterexample["inputs"]["A"] is True


def test_deep_or_unverifiable_event_semantics_cannot_get_an_automatic_pass():
    expected = latch()
    for unknown in (
        latch(3, reset=False),
        latch(3000, reset=False, timeout_ms=1, reset_value=False),
    ):
        assert compare(expected, unknown, bench()).outcome == "UNKNOWN"
    no_timers = inputs()
    assert compare(expected, expected, no_timers).outcome == "UNKNOWN"


def test_mutated_native_requirement_cannot_replace_its_source_ast(tmp_path):
    from test_order_interpretation import interpret, link, source
    from test_retrieval import catalog, config

    from busconfig.domain.contracts import Function
    from busconfig.retrieval.evidence import build_order_evidence
    from busconfig.validation.candidate import check_candidate

    row = {
        "Item": "F-LAMP",
        "Control description": "WHEN ANY(A = TRUE, B = TRUE) THEN SET L = TRUE",
    }
    order = link(
        interpret(
            source(tmp_path, "MUTATE", [row]), signal_ids=("A", "B", "L"), behavior_domain=inputs()
        )
    )
    other = Predicate(operator="ALL", operands=(eq("A"), eq("B")))
    candidate = config("C", "F-LAMP").model_copy(
        update={
            "applicability": "always",
            "source_block_ids": ("RAW",),
            "formal_behavior": spec(rule(other)),
        }
    )
    knowledge = catalog([candidate], "F-LAMP")
    [req] = order.requirements
    fake = req.model_copy(update={"behavior": req.behavior.model_copy(update={"condition": other})})
    changed = order.model_copy(update={"requirements": (fake,)})
    ctx = build_order_evidence(changed, Function(function_id="F-LAMP"), knowledge)
    record = check_candidate(ctx, candidate)
    assert not record.eligible and record.checks[0].outcome == "UNKNOWN"


def test_bad_predicate_types_cannot_hide_under_a_true_sibling():
    masked = Predicate(operator="ANY", operands=(eq("A"), eq("B", 0)))
    result = compare(
        spec(rule(eq("A"))), spec(rule(masked)), inputs({"A": (True,), "B": (True, False)})
    )
    assert result.outcome == "UNKNOWN"


def test_candidate_tolerance_must_fit_inside_the_required_window():
    for delay, jitter, allowed, status in (
        (3000, 4, 0, "FAIL"),
        (3002, 2, 3, "FAIL"),
        (3002, 1, 3, "PASS"),
    ):
        result = compare(latch(tolerance_ms=allowed), latch(delay, tolerance_ms=jitter), bench())
        assert result.outcome == status
        if status == "FAIL":
            assert result.counterexample["candidate_tolerance_ms"] == jitter


def test_empty_domains_and_excessive_signal_cardinality_are_unverified():
    constant = spec(defaults={"L": False})
    assert compare(constant, constant, inputs({})).outcome == "UNKNOWN"
    many = inputs(
        {"A": (True, False), "B": (True, False), "X": tuple(range(16384))}, traces=bench().traces
    )
    assert compare(latch(), latch(), many).outcome == "UNKNOWN"


@pytest.mark.parametrize("scope", ["HISTORICAL_REFERENCE", "PLANNED_USE"])
def test_reference_only_block_cannot_narrow_a_behavior_domain(tmp_path, scope):
    from test_order_interpretation import interpret, link, source
    from test_retrieval import catalog, config

    from busconfig.domain.contracts import Function
    from busconfig.retrieval.evidence import build_order_evidence
    from busconfig.validation.candidate import check_candidate

    row = {
        "Item": "F-LAMP",
        "Control description": "WHEN ANY(A = TRUE, B = TRUE) THEN SET L = TRUE",
        "Previous": "A and B always true",
    }
    doc = source(
        tmp_path,
        "BOTH",
        [row],
        scopes={"CURRENT_ORDER": ("Item", "Control description"), scope: ("Previous",)},
    )
    [old] = [a for a in doc.assertions if a.statement_scope == scope]
    domain = inputs({"A": (True,), "B": (True,)}, evidence_ids=old.source_block_ids)
    order = link(interpret(doc, signal_ids=("A", "B", "L"), behavior_domain=domain))
    cand = config("C", "F-LAMP").model_copy(
        update={
            "applicability": "always",
            "source_block_ids": ("RAW",),
            "formal_behavior": spec(rule(Predicate(operator="ALL", operands=(eq("A"), eq("B"))))),
        }
    )
    ctx = build_order_evidence(order, Function(function_id="F-LAMP"), catalog([cand], "F-LAMP"))
    verdict = check_candidate(ctx, cand)
    assert not verdict.eligible and verdict.checks[0].outcome == "UNKNOWN"
