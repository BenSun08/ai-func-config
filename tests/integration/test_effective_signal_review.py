"""Resolve a mode declaration without replacing native switch evidence."""

import pytest

from tests.integration.test_connection_reviews import _fact_edit
from tests.integration.test_export_api import approve_request
from tests.integration.test_native_profiles import CAN, LOGIC, SWITCH, read, workbook
from tests.integration.test_native_profiles_http import run_sources, scoped_trial
from tests.integration.test_source_behavior_http import BASE
from tests.level_cases import switch_release


@pytest.mark.parametrize("source", ["switches", "logic"])
def test_corrected_mode_reaches_signature_and_preserves_both_claims(tmp_path, site, source):
    release = switch_release(tmp_path)
    declaration = "SET connection_mode = CAN"
    switch = SWITCH | {"Controlled state sequence": "0/2/5/0", "Functional logic": BASE}
    docs = [scoped_trial(tmp_path)[0]]
    if source == "logic":
        docs.append(workbook(tmp_path, "logic", LOGIC | {"Control description": declaration}))
    else:
        switch["Functional logic"] += "\n" + declaration
    docs.append(workbook(tmp_path, "switches", switch))
    _, _, parent = run_sources(site, release, docs)
    [target] = [f for f in parent["facts"] if f["property"] == "connection_mode"]
    assert target["value_state"] == "CONFLICT" and not parent["can_approve"]
    answer = dict(
        kind="fact",
        fact_id=target["fact_id"],
        value="HARDWIRED",
        expected_generation=1,
        expected_decision_revision_id=parent["decision_revision_id"],
        basis="Synthetic harness drawing",
        reason="Correct the connection declaration for the ceiling pad",
    )
    receipt = site.post("/orders/TRIAL/clarifications", "mode", answer)
    child = site.get("/decisions/" + receipt["decision_revision_id"])
    assert child["input_generation"] == 2
    order = site.runner.repo.evidence(child["decision_revision_id"]).order
    [mode] = [f for f in order.facts if f.property == "connection_mode"]
    assert (mode.value, mode.review_state) == ("HARDWIRED", "CONFIRMED")
    assert {a.value for a in order.assertions if a.assertion_id in mode.assertion_ids} == {
        "HARDWIRED",
        "CAN",
    }
    assert "SOURCE_CONFLICT" not in {i.code for i in order.issues}
    assert child["can_approve"] and child["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    assert approve_request(site, child)["validation_hash"] == child["validation_hash"]


@pytest.mark.parametrize("missing", [False, True])
def test_corrected_can_still_requires_every_native_signal_cell(tmp_path, release, missing):
    description = "设置 connection_mode = HARDWIRED\nSET decoding = BIT2_HIGH"
    row = SWITCH | CAN | {"Functional logic": description}
    if missing:
        row["Decoding"] = "/"
    doc = workbook(tmp_path, "switches", row)
    original = read(release, doc)
    review = _fact_edit(original, "connection_mode", "CAN")
    corrected = read(release, doc, review=review)
    assert [i.code for i in corrected.issues] == (["SIGNAL_DEFINITION_MISSING"] if missing else [])
    with pytest.raises(ValueError, match="reviewed signal"):
        read(release, doc, review=_fact_edit(original, "connection_mode", "HARDWIRED"))


@pytest.mark.parametrize("declaration", ["", "\nSET connection_mode = CAN"])
def test_review_resolves_both_native_modes_with_or_without_corroboration(
    tmp_path, release, declaration
):
    wired = SWITCH | {"Functional logic": SWITCH["Functional logic"] + declaration}
    doc = workbook(tmp_path, "switches", wired, SWITCH | CAN)
    original = read(release, doc)
    [mode] = [f for f in original.facts if f.property == "connection_mode"]
    assert mode.value_state == "CONFLICT"
    review = _fact_edit(original, "connection_mode", "CAN")
    corrected = read(release, doc, review=review)
    assert not corrected.issues and corrected.assertions == original.assertions
    values = {f.property: f.value for f in corrected.facts}
    assert values["connection_mode"] == "CAN" and values["communication_id"] == "0x123"


def test_review_on_one_switch_keeps_the_other_devices_missing_signal(tmp_path, release):
    row = SWITCH | {"Functional logic": "SET connection_mode = CAN"}
    other = LOGIC | {"Component ID": "OTHER", "Control description": "SET network = BLUE"}
    docs = workbook(tmp_path, "switches", row), workbook(tmp_path, "logic", other)
    original = read(release, *docs)
    review = _fact_edit(original, "connection_mode", "HARDWIRED")
    corrected = read(release, *docs, review=review)
    [gap] = [i for i in original.issues if i.code == "SIGNAL_DEFINITION_MISSING"]
    assert gap.resolution_target != review.facts[0].subject_id
    assert corrected.issues == (gap,)
