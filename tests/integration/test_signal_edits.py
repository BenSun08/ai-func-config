"""One corrected fact can leave another explicit disagreement on the same device."""

import pytest

from busconfig.domain.contracts import ReviewState, ValueState
from busconfig.domain.serialization import canonical_json
from busconfig.orders.linker import replay_linked_order
from busconfig.orders.mica import reviewed_aliases
from busconfig.pipeline import run_pipeline
from tests.integration.test_connection_reviews import _fact_edit
from tests.integration.test_export_api import approve_request
from tests.integration.test_native_profiles import CAN, CAN_FACTS, SWITCH, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial
from tests.integration.test_source_behavior_http import BASE
from tests.level_cases import switch_release

_OTHER = {
    "connection_mode": "HARDWIRED",
    "network": "SKY",
    "signal": "DOWN",
    "decoding": "BIT7",
}


def _switch(folder, *conflicts, **changes):
    logic = "\n".join([BASE, *(f"SET {k} = {_OTHER[k]}" for k in conflicts)])
    row = (
        SWITCH
        | CAN
        | {
            "Functional logic": logic,
            "Controlled state sequence": "0/2/5/0",
            "Rocker switch ID": "0x800",
        }
    )
    return workbook(folder, "switches", row | changes)


def _resolve(order, values):
    answers = []
    for name, value in values.items():
        [answer] = _fact_edit(order, name, value).facts
        answers.append(
            answer.model_copy(update={"request_hash": "sha256:" + str(len(answers) + 1) * 64})
        )
    return ReviewState(facts=tuple(answers))


@pytest.mark.parametrize("other", sorted(_OTHER))
def test_format_can_be_confirmed_while_another_field_stays_in_conflict(tmp_path, release, other):
    source = _switch(tmp_path, other)
    order = read(release, source)
    [fact] = [f for f in order.facts if f.property == other]
    assert fact.value_state == ValueState.CONFLICT
    [issue] = [i for i in order.issues if i.resolution_target == fact.fact_id]
    assert issue.code == "SOURCE_CONFLICT"
    answers = {"frame_format": "EXTENDED"}
    middle = read(release, source, review=_resolve(order, answers))
    assert (
        issue in middle.issues
        and fact in middle.facts
        and issue.issue_id in middle.unresolved_items
    )
    assert middle.assertions == order.assertions
    assert not run_pipeline(middle, release).validation.approval_eligible
    answers[other] = CAN_FACTS[other]
    final = read(release, source, review=_resolve(order, answers))
    assert final.assertions == order.assertions and not final.issues


def test_three_disagreements_can_be_resolved_one_at_a_time(tmp_path, release):
    source = _switch(tmp_path, "connection_mode", "network", "signal")
    order = read(release, source)
    original = {
        fact.property: fact.fact_id
        for fact in order.facts
        if fact.value_state == ValueState.CONFLICT
    }
    assert set(original) == {"connection_mode", "network", "signal"}
    answers = {}
    for name in ("frame_format", "signal", "connection_mode", "network"):
        answers[name] = "EXTENDED" if name == "frame_format" else CAN_FACTS[name]
        revised = read(release, source, review=_resolve(order, answers))
        outstanding = {original[key] for key in original.keys() - answers.keys()}
        assert outstanding == {
            i.resolution_target for i in revised.issues if i.resolution_target in original.values()
        }
        assert revised.assertions == order.assertions
        if outstanding:
            assert not run_pipeline(revised, release).validation.approval_eligible
    assert not revised.issues


@pytest.mark.parametrize(
    "change",
    [
        {"Decoding": "/"},
        {"Frame format": "STANDARD"},
        {"Rocker switch ID": "0x20000000"},
    ],
)
def test_unrelated_disagreement_never_supplies_a_missing_or_invalid_native_value(
    tmp_path, release, change
):
    source = _switch(tmp_path, "network", **change)
    order = read(release, source)
    value = "STANDARD" if "Frame format" in change else "EXTENDED"
    with pytest.raises(ValueError, match="reviewed"):
        read(release, source, review=_resolve(order, {"frame_format": value}))


@pytest.mark.parametrize("other", sorted(_OTHER))
@pytest.mark.parametrize("with_format_claim", [False, True])
def test_native_width_problem_can_be_left_open_when_correcting_a_different_field(
    tmp_path, release, other, with_format_claim
):
    extra = {}
    if with_format_claim:
        extra["Functional logic"] = (
            BASE + f"\nSET {other} = {_OTHER[other]}\nSET frame_format = EXTENDED"
        )
    doc = _switch(tmp_path, other, **extra)
    parent = read(release, doc)
    [width] = [i for i in parent.issues if "frame range" in i.message]
    answers = {other: CAN_FACTS[other]}
    middle = read(release, doc, review=_resolve(parent, answers))
    assert width in middle.issues and width.issue_id in middle.source_issue_ids
    assert not run_pipeline(middle, release).validation.approval_eligible
    answers["frame_format"] = "STANDARD"
    with pytest.raises(ValueError, match="reviewed signal"):
        read(release, doc, review=_resolve(parent, answers))
    answers["frame_format"] = "EXTENDED"
    child = read(release, doc, review=_resolve(parent, answers))
    assert not child.issues and child.assertions == parent.assertions


def test_message_id_conflicts_require_a_native_correction(tmp_path, release):
    rows = [SWITCH | CAN | {"Rocker switch ID": frame} for frame in ("0x800", "0x801")]
    source = workbook(tmp_path, "switches", *rows)
    order = read(release, source)
    with pytest.raises(ValueError, match="reviewed"):
        read(release, source, review=_resolve(order, {"frame_format": "EXTENDED"}))


def _change(site, parent, field, value, status=200):
    [fact] = [f for f in parent["facts"] if f["property"] == field]
    answer = dict(
        kind="fact",
        fact_id=fact["fact_id"],
        value=value,
        expected_generation=parent["input_generation"],
        expected_decision_revision_id=parent["decision_revision_id"],
        basis="Synthetic device specification",
        reason="Resolve " + field,
    )
    url = "/orders/TRIAL/clarifications"
    key = "correct-" + field + "-" + value
    receipt = site.post(url, key, answer, status)
    if status != 200:
        assert receipt["code"] == "INVALID_FACT"
        assert site.get("/orders/TRIAL")["input_generation"] == parent["input_generation"]
        return
    assert site.post(url, key, answer, status) == receipt
    decision = site.get("/decisions/" + receipt["decision_revision_id"])
    assert decision["input_generation"] == parent["input_generation"] + 1
    replay = site.runner.repo.evidence(decision["decision_revision_id"]).order
    assert replay_linked_order(canonical_json(replay), reviewed_aliases()) == replay
    return decision


@pytest.mark.parametrize("other", ["network", "connection_mode"])
@pytest.mark.parametrize("frame_first", [True, False])
def test_two_reviews_produce_only_one_approvable_generation(site, tmp_path, other, frame_first):
    kb = switch_release(
        tmp_path,
        signal_fields=CAN_FACTS | {"communication_id": "0x800", "frame_format": "EXTENDED"},
    )
    docs = [scoped_trial(tmp_path)[0], _switch(tmp_path, other)]
    preview, _, first = run_sources(site, kb, docs)
    assert not first["can_approve"]
    _change(site, first, "frame_format", "STANDARD", 409)
    corrections = [("frame_format", "EXTENDED"), (other, CAN_FACTS[other])]
    if not frame_first:
        corrections.reverse()
    middle = _change(site, first, *corrections[0])
    assert any(i["code"] == "SOURCE_CONFLICT" for i in middle["report"]["issues"])
    deny_signature(site, middle)
    final = _change(site, middle, *corrections[1])
    assert final["can_approve"] and final["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    signed = approve_request(site, final)
    assert signed["validation_hash"] == final["validation_hash"]
    assert site.get("/orders/TRIAL/imports/IN-1") == preview
    for old in (first, middle):
        stored = site.get("/decisions/" + old["decision_revision_id"])
        assert stored["validation_hash"] == old["validation_hash"]
