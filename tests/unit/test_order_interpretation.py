import inspect
from hashlib import sha256

import pytest
from openpyxl import Workbook

from busconfig.domain.contracts import (
    AliasRegistry,
    CompletenessPolicy,
    LayoutProfile,
    OrderContext,
    OrderSnapshot,
    SourceDocument,
    ValueState,
)
from busconfig.domain.serialization import canonical_json
from busconfig.ingest.xlsx_parser import PARSER_VERSION, parse_xlsx
from busconfig.orders.interpreter import interpret_order
from busconfig.orders.linker import resolve_links


def source(tmp_path, label, rows, *, role="logic", scopes=None):
    book = Workbook()
    sheet = book.active
    sheet.title = role
    scopes = scopes or {"CURRENT_ORDER": tuple(rows[0])}
    sheet.append(["Synthetic order"])
    sheet.append([scope for scope, headers in scopes.items() for _ in headers])
    headers = [header for names in scopes.values() for header in names]
    sheet.append(headers)
    for row in rows:
        sheet.append([row.get(header) for header in headers])
    path = tmp_path / f"{label}.xlsx"
    book.save(path)
    profile = LayoutProfile(
        profile_id=f"test-{role}",
        role=role,
        sheet=role,
        preamble_rows=1,
        required_headers=scopes,
    )
    return parse_xlsx(
        SourceDocument(
            document_id=label,
            role=role,
            business_revision="r1",
            byte_hash="sha256:" + sha256(path.read_bytes()).hexdigest(),
            original_path=str(path),
            layout_profile=profile.profile_id,
            parser_version=PARSER_VERSION,
        ),
        profile,
    )


def interpret(*parsed, catalog=("F-LAMP",), **context):
    return interpret_order(
        list(parsed),
        OrderContext(order_snapshot_id="SYNTH-R1", catalog_function_ids=catalog, **context),
    )


def link(order, **registry):
    return resolve_links(order, AliasRegistry(**registry))


def test_unregistered_prose_remains_unparsed(tmp_path):
    text = "Keep glowing in sympathy with an operator's intent."
    parsed = source(tmp_path, "E41", [{"Item": "F-LAMP", "Control description": text}])
    result = link(interpret(parsed))
    clause = next(c for c in result.clauses if c.raw_text == text)
    assert clause.disposition == "UNRESOLVED"
    assert clause.statement_scope == "CURRENT_ORDER"
    assert clause.source_span.text_span.end == len(text)
    assert any(
        i.code == "UNPARSED_REQUIREMENT" and clause.clause_id in i.evidence_ids
        for i in result.issues
    )
    assert result.residual_demands[0].clause_id == clause.clause_id
    assert not result.requirements


def test_requirement_extraction_has_no_candidate_input(tmp_path):
    assert tuple(inspect.signature(interpret_order).parameters) == ("parsed", "context")
    parsed = source(
        tmp_path,
        "LOG",
        [
            {
                "Item": "F-LAMP",
                "Control description": "FUNCTION F-LAMP REQUIRED",
            }
        ],
    )
    known = interpret(parsed)
    unknown = interpret(parsed, catalog=())
    assert canonical_json(known.clauses) == canonical_json(unknown.clauses)
    assert known.requirements == unknown.requirements
    assert link(known).root_demands[0].demand_state == "REQUIRED"


@pytest.mark.parametrize(
    "text",
    [
        "WHEN ALL(BUTTON = TRUE, NOT(ANY(CLEAR = TRUE, MODE = OFF))) "
        "THEN SET LAMP = FALSE AFTER 10 ms RESET WHEN ACK = TRUE",
        "当 全部(BUTTON = 真, 非(任一(CLEAR = 真, MODE = OFF))) "
        "则 设置 LAMP = 假 延迟 10 毫秒 复位 当 ACK = 真",
    ],
)
def test_registered_behavior_preserves_typed_condition_output_timing_and_reset(tmp_path, text):
    parsed = source(
        tmp_path,
        "LOG",
        [
            {
                "Item": "F-LAMP",
                "Control description": f"  {text}\nKeep it pleasant.",
            }
        ],
    )
    result = interpret(parsed, signal_ids=("BUTTON", "CLEAR", "MODE", "LAMP", "ACK"))
    requirements = result.requirements
    assert len(requirements) == 1
    behavior = requirements[0].behavior
    assert behavior.condition.operator == "ALL"
    assert behavior.condition.operands[1].operands[0].operator == "ANY"
    assert behavior.output == "LAMP" and behavior.value is False
    assert behavior.delay_ms == 10
    assert behavior.reset.signal == "ACK" and behavior.reset.value is True
    first = next(c for c in result.clauses if c.template_id == "behavior-v1")
    assert first.source_span.text_span.start == 2
    assert first.source_span.text_span.end == len(text) + 2
    assert any(
        c.raw_text == "Keep it pleasant." and c.disposition == "UNRESOLVED" for c in result.clauses
    )


def test_unregistered_signal_and_unsupported_tail_remain_whole(tmp_path):
    clauses = (
        "WHEN BUTTON = TRUE THEN SET LAMP = 0",
        "WHEN ACK = TRUE THEN SET LAMP = 0, unless the operator objects",
    )
    parsed = source(
        tmp_path, "LOG", [{"Item": "F-LAMP", "Control description": line} for line in clauses]
    )
    result = interpret(parsed, signal_ids=("ACK", "LAMP"))
    assert not result.requirements
    assert {c.raw_text for c in result.clauses if c.disposition == "UNRESOLVED"} == set(clauses)


def test_missing_baseline_is_blocking(tmp_path):
    parsed = source(
        tmp_path,
        "LOG",
        [
            {
                "Item": "F-LAMP",
                "Control description": "BASELINE MICA-R0",
            }
        ],
    )
    result = link(interpret(parsed))
    [issue] = [i for i in result.issues if i.code == "BASELINE_MISSING"]
    assert issue.severity == "BLOCKING"
    assert issue.resolution_target == "MICA-R0"
    assert result.clarifications[0].evidence_ids == issue.evidence_ids


def test_catalog_unknown_requirement_is_retained(tmp_path):
    parsed = source(
        tmp_path,
        "LOG",
        [
            {
                "Item": "F-UV",
                "Control description": "FUNCTION F-UV REQUIRED",
            }
        ],
    )
    result = link(interpret(parsed))
    [requirement] = result.requirements
    [residual] = result.residual_demands
    assert residual.requirement_id == requirement.requirement_id
    assert residual.function_id == "F-UV"
    assert residual.code == "CATALOG_UNKNOWN_REQUIREMENT"
    assert result.root_demands[0].demand_state == "UNDETERMINED"
    assert type(result).model_validate_json(canonical_json(result)) == result


def test_explicit_absence_needs_reviewed_completeness_and_missing_is_unknown(tmp_path):
    parsed = source(
        tmp_path,
        "TRIM",
        [
            {
                "Component": "F-LAMP",
                "Fitted": False,
                "Signed by": "trim desk",
            }
        ],
        role="trim",
    )
    order = interpret(parsed, catalog=("F-LAMP", "F-SPARE"))
    assert [d.demand_state for d in link(order).root_demands] == ["UNDETERMINED"] * 2
    policy = CompletenessPolicy(
        policy_id="FIT.1",
        layout_profile="test-trim",
        subject="F-LAMP",
        function_id="F-LAMP",
        signer="trim desk",
        reviewer="review desk",
        source_ref="SYNTH-FIT",
    )
    result = link(order, completeness_policies=(policy,))
    assert [d.demand_state for d in result.root_demands] == ["NOT_REQUIRED", "UNDETERMINED"]
    fitted = next(f for f in result.facts if f.property == "Fitted")
    assert fitted.value_state == ValueState.KNOWN and fitted.value is False
    assert result.demand_evidence[0].policy_id == "FIT.1"


def test_linked_order_rejects_dropping_an_unresolved_clause_or_residual(tmp_path):
    parsed = source(
        tmp_path,
        "LOG",
        [
            {
                "Item": "F-UV",
                "Control description": "FUNCTION F-UV REQUIRED\nKeep glowing like yesterday.",
            }
        ],
    )
    result = link(interpret(parsed))
    with pytest.raises(ValueError, match="residual demand"):
        result.model_copy(update={"residual_demands": ()})
    with pytest.raises(ValueError, match="blocking issue"):
        result.model_copy(
            update={"issues": tuple(i for i in result.issues if i.code != "UNPARSED_REQUIREMENT")}
        )


def test_baseline_is_pinned_and_observations_are_not_inherited(tmp_path):
    previous = source(
        tmp_path,
        "OLD",
        [
            {
                "Item": "F-LAMP",
                "Control description": "FUNCTION F-LAMP REQUIRED",
            }
        ],
    )
    current = source(
        tmp_path,
        "LOG",
        [
            {
                "Item": "F-LAMP",
                "Control description": "基线 MICA-R0",
            }
        ],
    )
    prior = OrderSnapshot(
        snapshot_id="MICA-R0",
        order_id="MICA",
        input_generation=0,
        documents=(previous.document,),
        context={},
    )
    result = link(interpret(current, baselines=(prior,)))
    assert result.linked_baselines == ("MICA-R0",)
    assert result.context.baselines[0].documents == (previous.document,)
    assert not result.issues and not result.requirements
    assert result.root_demands[0].demand_state == "UNDETERMINED"


@pytest.mark.parametrize(
    ("value", "signer"), [(None, "trim desk"), (False, None), (0, "trim desk")]
)
def test_blank_unsigned_or_numeric_fitment_stays_unknown(tmp_path, value, signer):
    parsed = source(
        tmp_path,
        "TRIM",
        [
            {
                "Component": "F-LAMP",
                "Fitted": value,
                "Signed by": signer,
            }
        ],
        role="trim",
    )
    policy = CompletenessPolicy(
        policy_id="FIT.1",
        layout_profile="test-trim",
        subject="F-LAMP",
        function_id="F-LAMP",
        signer="trim desk",
        reviewer="review desk",
        source_ref="SYNTH-FIT",
    )
    result = link(interpret(parsed), completeness_policies=(policy,))
    assert result.root_demands[0].demand_state == "UNDETERMINED"


def test_unrelated_unknown_prose_does_not_erase_stated_root_demand(tmp_path):
    parsed = source(
        tmp_path,
        "LOG",
        [
            {
                "Item": "F-LAMP",
                "Control description": "FUNCTION F-LAMP REQUIRED\nGlow wistfully.",
            }
        ],
    )
    result = link(interpret(parsed))
    assert result.root_demands[0].demand_state == "REQUIRED"
    assert result.residual_demands[0].code == "UNPARSED_REQUIREMENT"
    assert len(result.clarifications) == 1


def test_signed_profile_fitment_can_map_a_label_and_retains_outside_catalog_demand(tmp_path):
    parsed = source(
        tmp_path,
        "TRIM",
        [
            {
                "Component": "Special lamp",
                "Fitted": True,
                "Signed by": "trim desk",
            }
        ],
        role="trim",
    )
    policy = CompletenessPolicy(
        policy_id="FIT.2",
        layout_profile="test-trim",
        subject="Special lamp",
        function_id="F-UV",
        signer="trim desk",
        reviewer="review desk",
        source_ref="SYNTH-FIT",
    )
    registry = {"completeness_policies": (policy,)}
    result = link(interpret(parsed), **registry)
    [residual] = result.residual_demands
    assert residual.function_id == "F-UV"
    assert residual.code == "CATALOG_UNKNOWN_REQUIREMENT"
    result = link(interpret(parsed, catalog=("F-UV",)), **registry)
    assert result.root_demands[0].demand_state == "REQUIRED"
    assert result.demand_evidence[0].policy_id == "FIT.2"


@pytest.mark.parametrize(
    "text",
    [
        "WHEN A = TRUE THEN SET OUT = FALSE POLARITY ACTIVE_LOW AFTER 0 ms",
        "当 A = 真 则 设置 OUT = 假 极性 低有效 延迟 0 毫秒",
    ],
)
def test_explicit_polarity_is_distinct_from_output_value_and_delay(tmp_path, text):
    parsed = source(tmp_path, "LOG", [{"Item": "F-LAMP", "Control description": text}])
    [requirement] = interpret(parsed, signal_ids=("A", "OUT")).requirements
    assert requirement.behavior.polarity == "ACTIVE_LOW"
    assert requirement.behavior.value is False
    assert requirement.behavior.delay_ms == 0
