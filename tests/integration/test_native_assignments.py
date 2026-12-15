"""Property statements must respect native engineering constraints in extended orders."""

import json

import pytest

from busconfig.domain.contracts import ValueState
from busconfig.pipeline import run_pipeline
from tests.integration.test_native_profiles import (
    CAN,
    CAN_FACTS,
    LOGIC,
    PINS,
    SWITCH,
    SWITCH_FACTS,
    example_knowledge,
    read,
    workbook,
)

REQUIRED = "FUNCTION F-LEVEL REQUIRED\n"
SIGNAL = {k: v for k, v in CAN_FACTS.items() if k not in ("connection_mode", "communication_id")}
EXTRA = "\n".join(f"SET {key} = {value}" for key, value in SIGNAL.items())


def report(order, knowledge):
    result = run_pipeline(order, knowledge)
    result.check_binding()
    return result.validation


@pytest.mark.parametrize(
    ("statement", "value"),
    [
        ("SET connection_mode = UNKNOWN", "UNKNOWN"),
        ("SET connection_mode = CAN", "CAN"),
        ("SET positions = 0", 0),
        ("SET sequence = JSON [0,1000]", (0, 1000)),
        ("SET indicator_color = UNKNOWN", "UNKNOWN"),
        ("SET network = BLUE", "BLUE"),
        ("SET communication_id = UNCHECKED", "UNCHECKED"),
    ],
)
def test_invalid_or_incomplete_fact_cannot_pass_even_a_matching_operand(tmp_path, statement, value):
    key = statement.split()[1]
    knowledge = example_knowledge({key: value})
    row = LOGIC | {"Control description": REQUIRED + statement}
    order = read(knowledge, workbook(tmp_path, "logic", row))
    validation = report(order, knowledge)
    assert not validation.approval_eligible
    if value in ("BLUE", "CAN"):
        expected = "SIGNAL_DEFINITION_MISSING"
    else:
        expected = "UNPARSED_REQUIREMENT"
        assert not any(f.property == key and f.value_state == ValueState.KNOWN for f in order.facts)
    assert expected in {i.code for i in order.issues}
    assert expected in {i.code for i in validation.issues}


@pytest.mark.parametrize("source", ["switches", "logic", "pins", "v1"])
def test_hardwired_and_can_cannot_be_combined_even_across_linked_descriptions(tmp_path, source):
    knowledge = example_knowledge(SWITCH_FACTS | SIGNAL)
    switch = SWITCH
    docs = []
    if source == "switches":
        switch = switch | {"Functional logic": REQUIRED + EXTRA}
    elif source == "v1":
        switch = switch | {"Component ID": "MICA-SHELF"}
        row = {"Item": "Shelf light", "Control description": EXTRA, "Reset on CLEAR": None}
        docs.append(workbook(tmp_path, "logic", row, version="v1"))
    elif source == "logic":
        docs.append(workbook(tmp_path, "logic", LOGIC | {"Control description": EXTRA}))
    else:
        docs.append(workbook(tmp_path, "pins", PINS | {"Logic description": EXTRA}))
    order = read(knowledge, workbook(tmp_path, "switches", switch), *docs)
    assert len(order.instances) == 1
    validation = report(order, knowledge)
    assert not validation.approval_eligible
    [conflict] = [i for i in order.issues if i.code == "SOURCE_CONFLICT"]
    headers = {
        b.formatting["header"] for b in order.source_blocks if b.block_id in conflict.evidence_ids
    }
    assert "Rocker switch ID" in headers
    assert headers.intersection({"Control description", "Logic description", "Functional logic"})
    assert conflict.issue_id in order.unresolved_items


@pytest.mark.parametrize(
    ("key", "operand"),
    [
        ("mechanism", "toggle"),
        ("direction", "BOTH"),
        ("signal", "未知"),
        ("positions", 1000),
        ("positions", True),
        ("positions", "THREE"),
        ("sequence", [False, 1]),
        ("sequence", [-1, 0]),
        ("sequence", [1]),
        ("sequence", [0] * 17),
        ("sequence", "0/1"),
        ("sequence", [1, 1.0]),
        ("controller", "unknown"),
        ("pin", 0),
        ("bindings", [{"controller": "C"}]),
        ("hardware_revision", "UNKNOWN"),
        ("frame_format", "STD"),
        ("connection_mode", {"bad": False}),
        ("communication_id", 536870912),
        ("binding", "UNKNOWN"),
        ("backlight_color", "unknown"),
        ("switch_type", True),
        ("port_role", "UNKNOWN"),
        ("decoding", "/"),
        ("connector", "未知"),
    ],
)
def test_reserved_field_remains_unresolved_with_exact_text(tmp_path, release, key, operand):
    value = (
        "JSON " + json.dumps(operand, ensure_ascii=False)
        if isinstance(operand, (list, dict))
        else "TRUE"
        if operand is True
        else str(operand)
    )
    statement = f"设置 {key} = {value}"
    row = LOGIC | {"Control description": REQUIRED + statement}
    order = read(release, workbook(tmp_path, "logic", row))
    [clause] = [c for c in order.clauses if c.raw_text == statement]
    assert clause.disposition == "UNRESOLVED" and not clause.projects_values
    assert any(c.clause_id == clause.clause_id for c in order.residual_demands)
    assert all(a.property != key for a in order.assertions)


def test_complete_linked_can_corroborates_native_signal(tmp_path):
    knowledge = example_knowledge(SWITCH_FACTS | CAN_FACTS)
    row = LOGIC | {"Control description": EXTRA + "\nSET connection_mode = CAN"}
    order = read(
        knowledge, workbook(tmp_path, "logic", row), workbook(tmp_path, "switches", SWITCH | CAN)
    )
    assert not order.issues
    assert report(order, knowledge).approval_eligible


def test_complete_can_is_scoped_to_one_control_and_never_completes_another(tmp_path, release):
    other = SWITCH | CAN | {"Component ID": "OTHER", "Component": "Remote key"}
    logic = LOGIC | {"Control description": EXTRA}
    order = read(release, workbook(tmp_path, "logic", logic), workbook(tmp_path, "switches", other))
    assert len(order.instances) == 2
    [gap] = [i for i in order.issues if i.code == "SIGNAL_DEFINITION_MISSING"]
    cited = [b for b in order.source_blocks if b.block_id in gap.evidence_ids]
    assert cited and all(b.formatting["header"] == "Control description" for b in cited)
    independent = LOGIC | {"Control description": "SET connection_mode = HARDWIRED"}
    clean = read(
        release, workbook(tmp_path, "logic", independent), workbook(tmp_path, "switches", other)
    )
    assert not clean.issues


def test_valid_bounds_and_unrelated_property_keep_their_types(tmp_path, release):
    text = "\n".join(
        [
            "SET positions = 999",
            "SET sequence = JSON " + json.dumps([0, 999] * 8),
            "SET spare = FALSE",
            "SET indicator_color = amber",
            "SET direction = OUT",
        ]
    )
    order = read(
        release, workbook(tmp_path, "logic", LOGIC | {"Control description": REQUIRED + text})
    )
    assert not order.issues
    facts = {f.property: f for f in order.facts}
    assert facts["sequence"].value == (0, 999) * 8 and facts["positions"].value == 999
    assert facts["spare"].value is False and facts["indicator_color"].value == "amber"
    assert facts["direction"].value == "OUT"


def test_linked_legacy_properties_obey_extended_fields_without_reinterpreting_v1(tmp_path, release):
    logic = {
        "Item": "Shelf light",
        "Control description": "SET positions = 0",
        "Reset on CLEAR": None,
    }
    legacy = workbook(tmp_path, "logic", logic, version="v1")
    original = read(release, legacy)
    assert any(f.property == "positions" and f.value == 0 for f in original.facts)
    switch = workbook(tmp_path, "switches", SWITCH | {"Component ID": "MICA-SHELF"})
    mixed = read(release, legacy, switch)
    assert len(mixed.instances) == 1
    assert any(i.code == "UNPARSED_REQUIREMENT" for i in mixed.issues)
    [positions] = [f for f in mixed.facts if f.property == "positions"]
    assert positions.value == 2 and len(positions.assertion_ids) == 1
    assert read(release, legacy) == original


def test_description_alone_cannot_supply_the_dedicated_decoding(tmp_path, release):
    logic = LOGIC | {"Control description": "SET decoding = BIT2_HIGH"}
    row = SWITCH | CAN | {"Decoding": "/"}
    order = read(release, workbook(tmp_path, "logic", logic), workbook(tmp_path, "switches", row))
    [issue] = [i for i in order.issues if i.code == "SIGNAL_DEFINITION_MISSING"]
    cited = {
        b.formatting["header"] for b in order.source_blocks if b.block_id in issue.evidence_ids
    }
    assert "Decoding" in cited and "Control description" not in cited
