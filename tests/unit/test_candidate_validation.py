"""Engineering comparisons over synthetic native order sources and a pinned catalog."""

import json

import pytest
from test_order_interpretation import interpret, link, source
from test_retrieval import catalog, config

from busconfig.domain.contracts import AttributeValue, Function, ValueState


def reviewed(value, *, state=None, review="CONFIRMED"):
    return AttributeValue(
        value_state=state or (ValueState.KNOWN if value is not None else ValueState.MISSING),
        value=value,
        evidence_ids=("K-1",),
        review_state=review,
    )


def sample(tmp_path, required, offered, *, definitions=None, raw=None):
    from busconfig.domain.contracts import AttributeSpec
    from busconfig.retrieval.evidence import build_order_evidence

    def encode(value):
        if isinstance(value, (tuple, list, dict)):
            return "JSON " + json.dumps(value)
        return str(value).upper() if type(value) is bool else str(value)

    text = ["FUNCTION F-LAMP REQUIRED"]
    text.extend(f"SET {k} = {encode(v)}" for k, v in required.items())
    rows = raw or [{"Item": "F-LAMP", "Control description": "\n".join(text)}]
    order = link(interpret(source(tmp_path, "NATIVE", rows)))
    assert not order.residual_demands
    fields = definitions or {k: {} for k in sorted(required.keys() | offered.keys())}
    revision = config("L1", "F-LAMP").model_copy(
        update={
            "applicability": "always",
            "source_block_ids": ("K-1",),
            "conditions": tuple(AttributeSpec(attribute_code=k, **d) for k, d in fields.items()),
            "attributes": {
                f"configuration/{k}": v if isinstance(v, AttributeValue) else reviewed(v)
                for k, v in offered.items()
            },
        }
    )
    knowledge = catalog([revision], "F-LAMP")
    return build_order_evidence(order, Function(function_id="F-LAMP"), knowledge), revision


def assess(tmp_path, required, offered, **kwargs):
    from busconfig.validation.candidate import check_candidate

    context, candidate = sample(tmp_path, required, offered, **kwargs)
    assessment = check_candidate(context, candidate)
    assert assessment.context_hash == context.context_hash
    assert all(c.comparator and c.method and c.operands and c.reason for c in assessment.checks)
    return assessment


def field(result, key):
    [row] = [c for c in result.checks if c.operands.target == key]
    return row


def test_two_positions_are_not_five_states(tmp_path):
    fields = {
        "positions": {"value_type": "INTEGER", "unit": "1"},
        "sequence": {"value_type": "ORDERED_SEQUENCE", "comparison_operator": "SEQUENCE_EQUALS"},
    }
    values = {"positions": 2, "sequence": [0, 2, 4, 6, 0]}
    result = assess(tmp_path, values, values, definitions=fields)
    assert result.eligible
    assert field(result, "positions").operands.order_value == 2
    row = field(result, "sequence")
    assert row.operands.candidate_value == (0, 2, 4, 6, 0)
    assert row.outcome == "PASS" and "K-1" in row.evidence_ids
    assert any(ref.startswith("ASSERT-") for ref in row.evidence_ids)
    wrong = assess(
        tmp_path, values, {"positions": 5, "sequence": [0, 2, 6, 4, 0]}, definitions=fields
    )
    assert not wrong.eligible
    assert all(field(wrong, k).outcome == "FAIL" for k in values)


@pytest.mark.parametrize(
    "left,right",
    [
        ({}, {"mechanism": "latching"}),
        ({"mechanism": "latching"}, {}),
        ({"mechanism": "latching"}, {"mechanism": reviewed(None)}),
        ({"mechanism": "latching"}, {"mechanism": reviewed("latching", review="UNREVIEWED")}),
        ({"mechanism": "latching"}, {"mechanism": reviewed(None, state=ValueState.NOT_APPLICABLE)}),
    ],
)
def test_missing_critical_attribute_is_unknown(tmp_path, left, right):
    result = assess(tmp_path, left, right)
    assert field(result, "mechanism").outcome == "UNKNOWN"
    assert not result.evidence_sufficient and not result.eligible


@pytest.mark.parametrize(
    "key,wanted,actual",
    [
        ("controller", "Amber", "Saffron"),
        ("pin", "P1", "P2"),
        ("direction", "IN", "OUT"),
        ("interface", "CAN", "HARDWIRE"),
        ("signal", "S1", "S2"),
        ("mechanism", "momentary", "latching"),
        ("polarity", "HIGH", "LOW"),
        ("endpoint", "PANEL", "DOOR"),
        ("network", "Blue", "Green"),
    ],
)
def test_identity_and_mode_are_exact_conditions(tmp_path, key, wanted, actual):
    result = assess(
        tmp_path,
        {key: wanted, "lens": "red"},
        {key: actual, "lens": "red"},
        definitions={key: {}, "lens": {"decision_role": "PREFERENCE"}},
    )
    row = field(result, key)
    assert not result.eligible and row.outcome == "FAIL"
    assert row.counterexample and row.operands.order_value == wanted
    assert field(result, "lens").outcome == "PASS"


def test_binding_pairs_do_not_become_two_sets(tmp_path):
    pair = [
        {"controller": "C", "pin": "P1", "role": "S1", "direction": "IN"},
        {"controller": "C", "pin": "P2", "role": "S2", "direction": "IN"},
    ]
    fields = {
        "bindings": {
            "value_type": "BINDING_LIST",
            "comparison_operator": "SET_EQUALS",
            "binding_fields": ("controller", "pin", "role", "direction"),
        }
    }
    swapped = [dict(p, role=other["role"]) for p, other in zip(pair, pair[::-1], strict=True)]
    required = {"bindings": pair}
    assert assess(tmp_path, required, {"bindings": pair[::-1]}, definitions=fields).eligible
    assert (
        field(
            assess(tmp_path, required, {"bindings": swapped}, definitions=fields), "bindings"
        ).outcome
        == "FAIL"
    )
    del pair[0]["controller"]
    assert (
        field(assess(tmp_path, required, required, definitions=fields), "bindings").outcome
        == "UNKNOWN"
    )


@pytest.mark.parametrize(
    "required,offered,status",
    [
        ({"value": 0, "unit": "ms"}, 0, "PASS"),
        ({"value": 3, "unit": "s"}, 3, "UNKNOWN"),
        (3, 3, "UNKNOWN"),
        ({"value": 3, "unit": "ms"}, 30, "FAIL"),
        ({"value": False, "unit": "ms"}, 0, "UNKNOWN"),
    ],
)
def test_time_unit_must_be_known_and_consistent(tmp_path, required, offered, status):
    result = assess(
        tmp_path,
        {"delay": required},
        {"delay": offered},
        definitions={"delay": {"value_type": "INTEGER", "unit": "ms"}},
    )
    assert field(result, "delay").outcome == status
    assert result.eligible == (status == "PASS")


@pytest.mark.parametrize(
    "raw",
    [
        '{"pin":"a","pin":"b"}',
        '{"delay":NaN}',
        "[true] extra",
        "null",
        "[[[[[[[[[[[[[[true]]]]]]]]]]]]]]",
    ],
)
def test_invalid_structured_properties_stay_unparsed(tmp_path, raw):
    rows = [{"Item": "F-LAMP", "Control description": "SET inputs = JSON " + raw}]
    order = link(interpret(source(tmp_path, "JSON", rows)))
    assert [d.code for d in order.residual_demands] == ["UNPARSED_REQUIREMENT"]


def test_structured_native_operands_survive_linking(tmp_path):
    rows = [{"Item": "F-LAMP", "Control description": "SET sequence = JSON [0,2,4,6,0]"}]
    order = link(interpret(source(tmp_path, "JSON", rows)))
    assert not order.residual_demands
    assert order.facts[0].value == (0, 2, 4, 6, 0)
    assert type(order).model_validate_json(order.model_dump_json()) == order


def test_candidate_must_belong_to_owner_and_exact_release(tmp_path):
    from busconfig.validation.candidate import check_candidate

    ctx, c = sample(tmp_path, {"pin": "P1"}, {"pin": "P1"})
    for change in ({"revision": "2"}, {"function_id": "F-CALL"}, {"behavior": "other"}):
        with pytest.raises(ValueError, match="pinned|owner"):
            check_candidate(ctx, c.model_copy(update=change))
    with pytest.raises(ValueError, match="pinned"):
        check_candidate(ctx.model_copy(update={"knowledge_snapshot_id": "TEST-K2"}), c)


def test_different_instances_are_all_checked(tmp_path):
    raw = [
        {"Item": "F-LAMP", "Component ID": key, "Control description": f"SET pin = {value}"}
        for key, value in (("A", "P1"), ("B", "P2"))
    ]
    result = assess(tmp_path, {}, {"pin": "P1"}, raw=raw)
    rows = [c for c in result.checks if c.operands.target == "pin"]
    assert len({c.instance_id for c in rows}) == 2
    assert {c.outcome for c in rows} == {"PASS", "FAIL"} and not result.eligible


def test_display_and_preference_do_not_overrule_a_pass(tmp_path):
    result = assess(
        tmp_path,
        {"switch": "momentary", "lens": "red"},
        {"switch": "momentary", "lens": "blue", "label": "ink"},
        definitions={
            "switch": {},
            "lens": {"decision_role": "PREFERENCE"},
            "label": {"decision_role": "DISPLAY_ONLY"},
        },
    )
    assert result.eligible and field(result, "lens").outcome == "FAIL"
    assert field(result, "label").outcome == "UNKNOWN" and result.preference_count == 0


@pytest.mark.parametrize(
    "flag,expected", [(False, "NOT_APPLICABLE"), (True, "UNKNOWN"), (None, "UNKNOWN")]
)
def test_applicability_requires_an_explicit_typed_predicate(tmp_path, flag, expected):
    from busconfig.domain.contracts import Predicate

    required = {} if flag is None else {"enabled": flag}
    fields = {"pin": {"applies_when": Predicate(operator="EQ", signal="enabled", value=True)}}
    result = assess(tmp_path, required, {"pin": "A"}, definitions=fields)
    row = field(result, "pin")
    assert row.outcome == expected
    if flag is False:
        assert row.applicable is False and row.evidence_ids


def test_unknown_fields_and_unsupported_rules_never_auto_pass(tmp_path):
    result = assess(
        tmp_path,
        {"novel": "opaque", "switch": "momentary"},
        {"switch": "momentary"},
        definitions={"switch": {}},
    )
    assert not result.eligible and field(result, "novel").outcome == "UNKNOWN"
    result = assess(
        tmp_path, {"p": "X"}, {"p": "X"}, definitions={"p": {"value_type": "BEHAVIOR_REFERENCE"}}
    )
    assert not result.eligible and field(result, "p").outcome == "UNKNOWN"


def test_native_release_checks_roundtrip_with_packet(tmp_path):
    from pathlib import Path

    from busconfig.knowledge.snapshots import load_published_snapshot
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_comparison_packet, build_order_evidence
    from busconfig.validation.candidate import check_candidate

    path = Path(__file__).resolve().parents[2] / "docs/examples/mica-knowledge/snapshot.json"
    k = load_published_snapshot(
        path, expected_snapshot_id=json.loads(path.read_bytes())["snapshot_id"]
    )
    row = {
        "Item": "F-BEACON",
        "Control description": (
            "FUNCTION F-BEACON REQUIRED\nSET mechanism = momentary\nSET resets_on_clear = FALSE"
        ),
    }
    order = link(interpret(source(tmp_path, "B", [row]), catalog=k.function_ids))
    ctx = build_order_evidence(order, Function(function_id="F-BEACON"), k)
    family = retrieve_candidates(ctx, k)
    [revision] = family.candidates
    result = check_candidate(ctx, revision)
    assert result.eligible
    reset = field(result, "resets_on_clear")
    assert reset.operands.order_value is False and reset.operands.candidate_value is False
    assert set(reset.evidence_ids).intersection(revision.source_block_ids)
    packet = build_comparison_packet(ctx, family, [result])
    assert type(packet).model_validate_json(packet.model_dump_json()) == packet
    [excluded] = family.exclusions
    assert field(check_candidate(ctx, excluded.candidate), "resets_on_clear").outcome == "FAIL"


def test_unknown_critical_operand_from_an_unreviewed_model_cannot_pass(tmp_path):
    from busconfig.validation.candidate import check_candidate

    ctx, c = sample(tmp_path, {"pin": "P1"}, {"pin": "P1"})
    claims = tuple(a.model_copy(update={"origin": "MODEL_PROPOSAL"}) for a in ctx.assertions)
    result = check_candidate(ctx.model_copy(update={"assertions": claims}), c)
    assert not result.eligible and field(result, "pin").outcome == "UNKNOWN"


def test_ambiguous_or_conflicting_facts_cannot_pass(tmp_path):
    rows = [{"Item": "F-LAMP", "Control description": "SET pin = A\nSET pin = B"}]
    result = assess(tmp_path, {}, {"pin": "A"}, raw=rows)
    assert not result.eligible and field(result, "pin").operands.order_state == ValueState.CONFLICT
    assert any(i.code == "SOURCE_CONFLICT" for i in result.issues)


def test_numeric_limits_and_typed_sets(tmp_path):
    fields = {
        "duration_ms": {
            "value_type": "INTEGER",
            "unit": "ms",
            "comparison_operator": "RANGE_WITHIN",
        },
        "bits": {"value_type": "SET", "comparison_operator": "SET_CONTAINS"},
    }
    wanted = {"duration_ms": [0, 30], "bits": [0, False]}
    for value in (0, 30):
        assert assess(
            tmp_path, wanted, {"duration_ms": value, "bits": [False, 0, 1]}, definitions=fields
        ).eligible
    mismatch = assess(tmp_path, wanted, {"duration_ms": 31, "bits": [0]}, definitions=fields)
    assert not mismatch.eligible and all(c.outcome == "FAIL" for c in mismatch.checks)


def test_malformed_structured_evidence_never_rounds_into_a_pass(tmp_path):
    raw = 'SET ratio = JSON {"value":0.100000000000000001,"unit":"1"}'
    rows = [{"Item": "F-LAMP", "Control description": raw}]
    order = link(interpret(source(tmp_path, "MEASURE", [dict(row) for row in rows])))
    assert order.residual_demands and not order.facts


def test_unrecognized_condition_in_released_family_cannot_disappear(tmp_path):
    from busconfig.validation.candidate import check_candidate

    ctx, c = sample(
        tmp_path, {"pin": "P1"}, {"pin": "P1", "unknown_field": "X"}, definitions={"pin": {}}
    )
    assert not check_candidate(ctx, c).eligible


def test_wrong_numeric_type_in_guard_does_not_prove_inapplicability(tmp_path):
    from busconfig.domain.contracts import Predicate

    result = assess(
        tmp_path,
        {"enabled": 0},
        {"pin": "A"},
        definitions={
            "pin": {"applies_when": Predicate(operator="EQ", signal="enabled", value=True)}
        },
    )
    assert field(result, "pin").outcome == "UNKNOWN" and not result.eligible


def test_changed_comparison_role_invalidates_a_pinned_assessment(tmp_path):
    from busconfig.validation.candidate import check_candidate

    ctx, c = sample(
        tmp_path, {"pin": "A", "switch": "momentary"}, {"pin": "B", "switch": "momentary"}
    )
    edits = tuple(
        s.model_copy(update={"decision_role": "DISPLAY_ONLY"}) if s.attribute_code == "pin" else s
        for s in ctx.conditions
    )
    with pytest.raises(ValueError, match="pinned"):
        check_candidate(ctx.model_copy(update={"conditions": edits}), c)


def test_report_preserves_soft_differences_and_blocks_critical_failures(tmp_path):
    from busconfig.domain.contracts import ValidationReport

    check = assess(
        tmp_path,
        {"pin": "A", "lens": "red"},
        {"pin": "A", "lens": "blue"},
        definitions={"pin": {}, "lens": {"decision_role": "PREFERENCE"}},
    )
    assert check.eligible
    report = ValidationReport(
        report_id="R",
        decision_revision_id="D",
        payload_hash="sha256:" + "a" * 64,
        validator_version="test",
        checks=check.checks,
        issues=(),
        evidence_ids=(),
        approval_eligible=True,
    )
    assert field(report, "lens").outcome == "FAIL"
    for row in (
        field(check, "lens").model_copy(update={"decision_role": "REQUIRED_CONDITION"}),
        field(check, "pin").model_copy(update={"method": "MODEL_COMPARISON"}),
    ):
        with pytest.raises(ValueError, match="eligible"):
            report.model_copy(update={"checks": (row,), "report_hash": None})


def test_foreign_evidence_cannot_support_a_candidate(tmp_path):
    offered = reviewed("A").model_copy(update={"evidence_ids": ("MISSING-BLOCK",)})
    result = assess(tmp_path, {"pin": "A"}, {"pin": offered})
    assert not result.eligible and field(result, "pin").outcome == "UNKNOWN"


def test_excessive_decimal_exponent_remains_unparsed(tmp_path):
    row = {"Item": "F-LAMP", "Control description": "SET times = JSON [1e999999999999999999999]"}
    order = link(interpret(source(tmp_path, "OVERFLOW", [row])))
    assert not order.facts and order.residual_demands[0].code == "UNPARSED_REQUIREMENT"


@pytest.mark.parametrize(
    "change",
    [
        {"outcome": "NOT_APPLICABLE", "applicable": False, "method": "MODEL_COMPARISON"},
        {"outcome": "NOT_APPLICABLE", "applicable": False},
        {"evidence_ids": ()},
        {"applicable": False},
    ],
)
def test_eligibility_requires_an_independent_applicable_pass(tmp_path, change):
    result = assess(tmp_path, {"pin": "A"}, {"pin": "A"})
    row = result.checks[0].model_copy(update=change)
    assert not result.model_copy(update={"checks": (row,)}).eligible
    preference = row.model_copy(
        update={"decision_role": "PREFERENCE", "method": "MODEL_COMPARISON"}
    )
    assert result.model_copy(update={"checks": (*result.checks, preference)}).preference_count == 0


def test_agreed_derived_value_must_still_match_the_source_clause(tmp_path):
    from busconfig.validation.candidate import check_candidate

    ctx, c = sample(tmp_path, {"pin": "B"}, {"pin": "A"})
    claims = tuple(
        a.model_copy(update={"value": "A"}) if a.property == "pin" else a for a in ctx.assertions
    )
    facts = tuple(
        f.model_copy(update={"value": "A"}) if f.property == "pin" else f for f in ctx.facts
    )
    changed = ctx.model_copy(update={"facts": facts, "assertions": claims})
    assert not check_candidate(changed, c).eligible


@pytest.mark.parametrize(
    "kind,op", [("ORDERED_SEQUENCE", "SEQUENCE_EQUALS"), ("SET", "SET_EQUALS")]
)
def test_blank_member_is_not_a_confirmed_value(tmp_path, kind, op):
    value = {"seq": [" "]}
    assert not assess(
        tmp_path, value, value, definitions={"seq": {"value_type": kind, "comparison_operator": op}}
    ).eligible


@pytest.mark.parametrize(
    "value,offered,operator,status",
    [
        (0, 0, "EQ", "PASS"),
        (0, 0.0, "EQ", "PASS"),
        (False, 0, "EQ", "UNKNOWN"),
        (0, False, "EQ", "UNKNOWN"),
        ([0, 1.5], 1, "RANGE_WITHIN", "PASS"),
        ([0, 1.5], 2, "RANGE_WITHIN", "FAIL"),
        ([False, 1.5], 1, "RANGE_WITHIN", "UNKNOWN"),
    ],
)
def test_decimal_follows_released_integer_and_float_contract(
    tmp_path, value, offered, operator, status
):
    row = assess(
        tmp_path,
        {"delay_ms": value},
        {"delay_ms": offered},
        definitions={
            "delay_ms": {"value_type": "DECIMAL", "unit": "ms", "comparison_operator": operator}
        },
    )
    assert field(row, "delay_ms").outcome == status


def test_declared_binding_cannot_be_silently_skipped(tmp_path):
    from busconfig.domain.contracts import SignalBinding
    from busconfig.validation.candidate import check_candidate

    ctx, cand = sample(
        tmp_path, {"controller": "C1", "pin": "P1"}, {"controller": "C1", "pin": "P1"}
    )
    binding = SignalBinding(
        binding_id="E",
        signal_role="button",
        source_entity_id=ctx.instances[0].instance_id,
        target_entity_id="P1",
        controller_id="C2",
        network_id=None,
        interface="HARDWIRE",
        polarity="HIGH",
        evidence_ids=(ctx.assertions[0].assertion_id,),
    )
    result = check_candidate(ctx.model_copy(update={"bindings": (binding,)}), cand)
    assert not result.eligible and any(
        c.outcome == "UNKNOWN" and c.reason == "UNVERIFIED_BINDING" for c in result.checks
    )


@pytest.mark.parametrize("material", [True, False])
def test_no_positive_clause_does_not_clear_material_output(tmp_path, material):
    from test_behavior import eq, inputs, rule, spec

    from busconfig.retrieval.evidence import build_order_evidence
    from busconfig.validation.candidate import check_candidate

    _, cand = sample(tmp_path, {"pin": "P1"}, {"pin": "P1"})
    behavior = spec(rule(eq("A"), "SHARED")).model_copy(update={"evidence_ids": ("K-1",)})
    cand = cand.model_copy(update={"formal_behavior": behavior})
    k = catalog([cand], "F-LAMP")
    row = {"Item": "F-LAMP", "Control description": "FUNCTION F-LAMP REQUIRED\nSET pin = P1"}
    order = link(
        interpret(
            source(tmp_path, "MAT", [row]),
            signal_ids=("A", "L", "SHARED"),
            behavior_domain=inputs(
                {"A": (True, False)}, material_outputs=("SHARED",) if material else ()
            ),
        )
    )
    ctx = build_order_evidence(order, Function(function_id="F-LAMP"), k)
    result = check_candidate(ctx, cand)
    assert result.eligible is not material
    if material:
        assert any(
            c.reason == "UNASSESSED_MATERIAL_OUTPUT" and "SHARED" in c.operands.target
            for c in result.checks
        )


@pytest.mark.parametrize("same", [True, False])
def test_behavior_is_verified_per_resolved_instance(tmp_path, same):
    from test_behavior import eq, inputs, rule, spec

    from busconfig.domain.contracts import Predicate
    from busconfig.retrieval.evidence import build_order_evidence
    from busconfig.validation.candidate import check_candidate

    behavior = spec(rule(Predicate(operator="ANY", operands=(eq("A"), eq("B")))))
    cand = config("C", "F-LAMP").model_copy(
        update={
            "applicability": "always",
            "source_block_ids": ("RAW",),
            "formal_behavior": behavior,
        }
    )
    k = catalog([cand], "F-LAMP")

    def row(key, signal):
        return {
            "Item": "F-LAMP",
            "Component ID": key,
            "Control description": f"WHEN {signal} = TRUE THEN SET L = TRUE",
        }

    order = link(
        interpret(
            source(tmp_path, "FRONT", [row("P1", "A")]),
            source(tmp_path, "REAR", [row("P1" if same else "P2", "B")]),
            signal_ids=("A", "B", "L"),
            behavior_domain=inputs(material_outputs=("L",)),
        )
    )
    ctx = build_order_evidence(order, Function(function_id="F-LAMP"), k)
    assert len(ctx.instances) == (1 if same else 2)
    result = check_candidate(ctx, cand)
    assert result.eligible is same
    assert {c.instance_id for c in result.checks} == {i.instance_id for i in ctx.instances}


@pytest.mark.parametrize(
    "key,origin",
    [
        ("Item", "MODEL_PROPOSAL"),
        ("Item", "NATIVE_DOCUMENT"),
        ("Component ID", "MODEL_PROPOSAL"),
    ],
)
def test_identity_replay_blocks_untrusted_owner_or_merged_device(tmp_path, key, origin):
    from busconfig.retrieval.evidence import build_order_evidence
    from busconfig.validation.candidate import check_candidate

    _, cand = sample(tmp_path, {"pin": "P1"}, {"pin": "P1"})
    k = catalog([cand], "F-LAMP", "F-CALL")
    rows = (
        [{"Item": "F-CALL", "Control description": "SET pin = P1"}]
        if key == "Item"
        else [
            {"Item": "F-LAMP", "Component ID": "FRONT", "Control description": "SET pin = P1"},
            {
                "Item": "F-LAMP",
                "Component ID": "REAR",
                "Control description": "FUNCTION F-LAMP REQUIRED",
            },
        ]
    )
    base = interpret(source(tmp_path, "ID", rows), catalog=k.function_ids)
    forged = base.model_copy(
        update={
            "assertions": tuple(
                a.model_copy(
                    update={"value": "F-LAMP" if key == "Item" else "FRONT", "origin": origin}
                )
                if a.property == key and a.value != "FRONT"
                else a
                for a in base.assertions
            )
        }
    )
    ctx = build_order_evidence(link(forged), Function(function_id="F-LAMP"), k)
    record = check_candidate(ctx, cand)
    assert not record.eligible and any(i.code == "SOURCE_REPLAY_MISMATCH" for i in record.issues)


def test_omitted_native_behavior_prevents_field_only_pass(tmp_path):
    from busconfig.retrieval.evidence import build_order_evidence
    from busconfig.validation.candidate import check_candidate

    _, cand = sample(tmp_path, {"pin": "P1"}, {"pin": "P1"})
    k = catalog([cand], "F-LAMP")
    row = {
        "Item": "F-LAMP",
        "Control description": (
            "FUNCTION F-LAMP REQUIRED\nSET pin = P1\nWHEN A = TRUE THEN SET L = TRUE"
        ),
    }
    base = interpret(source(tmp_path, "MISSING", [row]), signal_ids=("A", "L"))
    forged = base.model_copy(
        update={
            "requirements": tuple(r for r in base.requirements if not r.behavior),
            "clauses": tuple(
                c.model_copy(update={"requirement_id": None})
                if c.template_id == "behavior-v1"
                else c
                for c in base.clauses
            ),
        }
    )
    ctx = build_order_evidence(link(forged), Function(function_id="F-LAMP"), k)
    assert not check_candidate(ctx, cand).eligible


def test_evidence_projection_cannot_change_device_identity_after_linking(tmp_path):
    from busconfig.validation.candidate import check_candidate

    ctx, cand = sample(tmp_path, {"pin": "P1"}, {"pin": "P1"})
    changed = tuple(
        a.model_copy(update={"origin": "MODEL_PROPOSAL"}) if a.property == "Item" else a
        for a in ctx.assertions
    )
    assert not check_candidate(ctx.model_copy(update={"assertions": changed}), cand).eligible


def test_human_origin_cannot_replace_native_proof(tmp_path):
    from busconfig.retrieval.evidence import build_order_evidence
    from busconfig.validation.candidate import check_candidate

    _, candidate = sample(tmp_path, {"pin": "A"}, {"pin": "A"})
    row = {"Item": "F-LAMP", "Control description": "SET pin = A"}
    base = interpret(source(tmp_path, "ORIGIN", [row]))
    raw = base.model_copy(
        update={
            "assertions": tuple(
                a.model_copy(update={"origin": "HUMAN_CONFIRMED", "review_state": "CONFIRMED"})
                if a.property == "pin"
                else a
                for a in base.assertions
            )
        }
    )
    ctx = build_order_evidence(
        link(raw), Function(function_id="F-LAMP"), catalog([candidate], "F-LAMP")
    )
    result = check_candidate(ctx, candidate)
    assert not result.eligible and field(result, "pin").outcome == "UNKNOWN"
    assert any(i.code == "SOURCE_REPLAY_MISMATCH" for i in result.issues)


@pytest.mark.parametrize(
    "options,actual,outcome",
    [
        (["local", "announced"], "announced", "PASS"),
        (["local"], "announced", "FAIL"),
        ("local", "local", "PASS"),
        ([], "local", "UNKNOWN"),
        (["local", "other"], "local", "UNKNOWN"),
        (["local", "local"], "local", "UNKNOWN"),
        ([False], "local", "UNKNOWN"),
        (["local"], "unlisted", "UNKNOWN"),
    ],
)
def test_one_of_is_a_reviewed_enum_choice(tmp_path, options, actual, outcome):
    record = assess(
        tmp_path,
        {"mode": options},
        {"mode": actual},
        definitions={
            "mode": {
                "value_type": "ENUM",
                "domain": ("local", "announced"),
                "comparison_operator": "ONE_OF",
            }
        },
    )
    assert field(record, "mode").outcome == outcome
    assert record.eligible == (outcome == "PASS")


def test_manual_subjects_survive_upgrade_without_crossing_instances_or_conditions(
    tmp_path, monkeypatch
):
    from busconfig.domain.contracts import ManualVerification, ReviewState
    from busconfig.domain.serialization import canonical_hash
    from busconfig.retrieval.evidence import build_order_evidence
    from busconfig.validation import candidate

    row = {
        "Item": "F-LAMP",
        "Component ID": "P1",
        "Control description": "WHEN A = TRUE THEN SET L = TRUE\nWHEN B = TRUE THEN SET L = TRUE",
    }
    front = source(tmp_path, "FRONT", [row])
    rear = source(tmp_path, "REAR", [{**row, "Component ID": "P2"}])
    revision = config("C", "F-LAMP").model_copy(
        update={"applicability": "always", "source_block_ids": ("RAW",)}
    )
    knowledge = catalog([revision], "F-LAMP")

    def compare(*records):
        order = link(
            interpret(front, rear, signal_ids=("A", "B", "L"), review=ReviewState(manual=records))
        )
        context = build_order_evidence(order, Function(function_id="F-LAMP"), knowledge)
        return candidate.check_candidate(context, revision)

    def record(check):
        return ManualVerification(
            request_hash=canonical_hash(check.check_id),
            source_revision_id="R1",
            reviewer="reviewer",
            reason="Work order",
            basis="Observed",
            check_id=check.check_id,
            expected_check_hash=canonical_hash(check),
            config_revision_id="C",
            knowledge_snapshot_id=knowledge.snapshot_id,
            function_id="F-LAMP",
            tested_scope="Individual signal test",
            conclusion="PASS",
        )

    before = {c.check_id: c for c in compare().checks}
    assert len(before) == 4 and len({c.instance_id for c in before.values()}) == 2
    original = [record(c) for c in before.values()]
    assert compare(*original).eligible
    monkeypatch.setattr(candidate, "VERSION", candidate.VERSION + "-later")
    after = {c.check_id: c for c in compare(*original).checks}
    assert before.keys() == after.keys()
    for key, c in after.items():
        assert c.reason == "UNVERIFIED_BEHAVIOR" and c.outcome == "UNKNOWN"
        assert c.comparator != before[key].comparator
        assert (c.instance_id, c.requirement_ids) == (
            before[key].instance_id,
            before[key].requirement_ids,
        )
    renewed = [record(c) for c in after.values()]
    partial = compare(renewed[0], *original[1:])
    assert not partial.eligible
    assert [c.check_id for c in partial.checks if c.outcome == "PASS"] == [renewed[0].check_id]
    assert compare(*renewed).eligible
    legacy = original[0].model_copy(update={"check_id": "unbound-old-check", "conclusion": "FAIL"})
    blocked = compare(*renewed, legacy)
    assert not blocked.eligible
    assert any(c.reason == "UNBOUND_MANUAL_VERIFICATION" for c in blocked.checks)
