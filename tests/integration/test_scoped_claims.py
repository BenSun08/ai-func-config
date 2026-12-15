"""The same current evidence must not acquire two different scopes across Mica layouts."""

import pytest

from busconfig.pipeline import run_pipeline
from tests.integration.test_native_profiles import SWITCH, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources
from tests.integration.test_source_behavior_http import BASE
from tests.level_cases import switch_release

_TAG = ("Route tag", "Aisle and desk beacons", "Stop request", "Call lamp")


def _rows(folder, text, label="Route tag", *, signed=True):
    exclude = [
        {"Component": name, "Fitted": False, "Socket": "/", "Signed by": "trim desk"}
        for name in _TAG
        if signed or name != "Route tag"
    ]
    primary = {"Item": "Shelf light", "Control description": BASE, "Reset on CLEAR": None}
    other = dict(primary, Item=label)
    other["Control description"] = text
    return [
        workbook(folder, "trim", *exclude, version="v1"),
        workbook(folder, "logic", primary, other, version="v1"),
    ]


@pytest.mark.parametrize(
    "field,value",
    [
        ("frame_format", "STANDARD"),
        ("network", "SAND"),
        ("signal", "SILL"),
        ("decoding", "STRIPE"),
        ("communication_id", "FRAME_3"),
        ("connection_mode", "CAN"),
        ("binding", "SAND"),
    ],
)
@pytest.mark.parametrize("space", ["", "  "])
def test_signal_conflicts_with_signed_exclusion_even_without_message_id(
    tmp_path, release, field, value, space
):
    current = f"SET {field} = {value}"
    docs = _rows(tmp_path, "SET lens = RED\n" + space + current)
    order = read(release, *docs)
    [tag] = [r for r in order.root_demands if r.function_id == "F-TAG"]
    [assertion] = [a for a in order.assertions if a.property == field and a.raw_text == current]
    assert (tag.demand_state, tag.resolution) == ("UNDETERMINED", "CONFLICT")
    [finding] = [
        i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == "F-TAG"
    ]
    assert assertion.assertion_id in finding.evidence_ids
    assert not run_pipeline(order, release).validation.approval_eligible


@pytest.mark.parametrize("label", ["Route tag", "F-TAG", "F-WATER"])
@pytest.mark.parametrize("declaration", ["FUNCTION F-LEVEL REQUIRED", "功能 F-LEVEL 必需"])
def test_explicit_demand_must_agree_with_its_native_owner(tmp_path, release, label, declaration):
    order = read(release, *_rows(tmp_path, declaration + "\nSET mechanism = latching", label))
    run = run_pipeline(order, release)
    assert not run.validation.approval_eligible
    assert any(i.code == "SOURCE_CONFLICT" for i in order.issues)


@pytest.mark.parametrize("statement", ["FUNCTION F-LEVEL REQUIRED", "功能 F-LEVEL 缺席"])
def test_both_disputed_owners_keep_the_label_and_clause(tmp_path, release, statement):
    order = read(release, *_rows(tmp_path, statement))
    [demand] = [c for c in order.clauses if c.raw_text == statement]
    [label] = [a for a in order.assertions if a.property == "Item" and a.value == "Route tag"]
    expected = {
        demand.clause_id,
        demand.source_span.block_id,
        *demand.assertion_ids,
        *label.source_block_ids,
        "MICA-ALIAS-TAG-logic.1",
    }
    for owner in ("F-LEVEL", "F-TAG"):
        [root] = [r for r in order.root_demands if r.function_id == owner]
        assert (root.demand_state, root.resolution) == ("UNDETERMINED", "CONFLICT")
        [issue] = [
            i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == owner
        ]
        assert expected <= set(issue.evidence_ids)
        [basis] = [item for item in order.demand_evidence if item.function_id == owner]
        assert expected <= set(basis.evidence_ids)


def test_supported_negative_keeps_its_matching_native_scope(tmp_path, release):
    order = read(release, *_rows(tmp_path, "FUNCTION F-TAG ABSENT"))
    assert not order.issues
    assert run_pipeline(order, release).validation.approval_eligible


@pytest.mark.parametrize("text", ["SET lens = RED", "SET lens = RED\n  SET socket = SAND"])
def test_ordinary_properties_remain_distinct_from_current_wiring(tmp_path, release, text):
    order = read(release, *_rows(tmp_path, text))
    assert run_pipeline(order, release).validation.approval_eligible


@pytest.mark.parametrize(
    "text", ["SET signal = SILL", "FUNCTION F-LEVEL REQUIRED\nSET mechanism = latching"]
)
def test_inconsistent_row_prevents_an_approval(site, tmp_path, release, text):
    _, _, decision = run_sources(site, release, _rows(tmp_path, text))
    deny_signature(site, decision)


def test_adding_a_native_switch_does_not_authorize_a_conflicting_owner(site, tmp_path):
    docs = _rows(tmp_path, "FUNCTION F-LEVEL REQUIRED\nSET mechanism = latching")
    switch = SWITCH | {
        "Component ID": "MICA-SHELF",
        "Controlled state sequence": "0/2/5/0",
        "Functional logic": BASE,
    }
    docs.append(workbook(tmp_path, "switches", switch))
    preview, _, decision = run_sources(site, switch_release(tmp_path), docs)
    for owner in ("F-TAG", "F-LEVEL"):
        assert any(
            issue["code"] == "SOURCE_CONFLICT" and issue["resolution_target"] == owner
            for issue in decision["report"]["issues"]
        )
    deny_signature(site, decision)
    assert site.get("/orders/TRIAL/imports/IN-1") == preview


def test_current_signal_cannot_be_dismissed_by_review(site, tmp_path, release):
    docs = _rows(tmp_path, "SET network = SAND\nSET signal = SILL", signed=False)
    _, _, decision = run_sources(site, release, docs)
    command = dict(
        kind="demand",
        function_id="F-TAG",
        expected_generation=1,
        expected_decision_revision_id=decision["decision_revision_id"],
        required=False,
        basis="Synthetic fitment list",
        reason="Contradict current signal details",
    )
    response = site.post("/orders/TRIAL/clarifications", "dismiss", command, 409)
    assert response["code"] == "DEMAND_CONFLICT"
    assert site.get("/orders/TRIAL")["input_generation"] == 1
    deny_signature(site, decision)
