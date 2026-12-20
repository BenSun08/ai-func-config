"""Check a reviewed frame against its own original switch ID through replay and approval."""

from types import SimpleNamespace

import pytest

from busconfig.domain.order_sources import LINK_POLICY
from busconfig.domain.serialization import canonical_json
from busconfig.orders import linker
from busconfig.orders.linker import replay_linked_order
from busconfig.orders.mica import reviewed_aliases
from tests.integration.test_connection_reviews import _fact_edit
from tests.integration.test_export_api import approve_request
from tests.integration.test_native_profiles import CAN, CAN_FACTS, LOGIC, SWITCH, read, workbook
from tests.integration.test_native_profiles_http import run_sources, scoped_trial
from tests.integration.test_source_behavior_http import BASE
from tests.level_cases import switch_release

WIDE = SWITCH | CAN | {"Rocker switch ID": "0x800"}


@pytest.mark.parametrize("message", ["0x800", 2048, "0x1FFFFFFF"])
def test_review_applies_to_native_frame_and_linked_claim_without_rewriting_evidence(
    tmp_path, release, message
):
    docs = (
        workbook(tmp_path, "switches", WIDE | {"Rocker switch ID": message}),
        workbook(tmp_path, "logic", LOGIC | {"Control description": "SET frame_format = EXTENDED"}),
    )
    parent = read(release, *docs)
    assert len(parent.issues) == 2 and all(i.code == "SOURCE_CONFLICT" for i in parent.issues)
    review = _fact_edit(parent, "frame_format", "EXTENDED")
    child = read(release, *docs, review=review)
    assert not child.issues and not child.unresolved_items and not child.clarifications
    assert child.assertions == parent.assertions and child.clauses == parent.clauses
    assert child.source_blocks == parent.source_blocks
    [frame] = [f for f in child.facts if f.property == "frame_format"]
    assert (frame.review_state, frame.value) == ("CONFIRMED", "EXTENDED")
    assert {a.value for a in child.assertions if a.assertion_id in frame.assertion_ids} == {
        "STANDARD",
        "EXTENDED",
    }
    [original] = [f for f in parent.facts if f.property == "communication_id"]
    assert original in child.facts and original.value == ("0x800" if message == 2048 else message)


def test_review_keeps_missing_native_decoding_and_another_devices_frame_conflict(tmp_path, release):
    first = WIDE | {"Decoding": "/", "Functional logic": "SET decoding = BIT2_HIGH"}
    other = WIDE | {"Component ID": "PAD-OTHER", "Location": "floor"}
    doc = workbook(tmp_path, "switches", first, other)
    parent = read(release, doc)
    [gap] = [i for i in parent.issues if i.code == "SIGNAL_DEFINITION_MISSING"]
    [independent] = [
        i
        for i in parent.issues
        if i.code == "SOURCE_CONFLICT" and i.resolution_target != gap.resolution_target
    ]
    target = SimpleNamespace(
        facts=[f for f in parent.facts if f.subject_id == gap.resolution_target]
    )
    child = read(release, doc, review=_fact_edit(target, "frame_format", "EXTENDED"))
    assert child.issues == (gap, independent)
    assert child.source_issue_ids == (gap.issue_id, independent.issue_id)
    assert child.assertions == parent.assertions


def test_review_does_not_clear_an_unrelated_conflict_on_the_same_row(tmp_path, release):
    doc = workbook(tmp_path, "switches", WIDE | {"Functional logic": "FUNCTION F-TAG REQUIRED"})
    parent = read(release, doc)
    [other] = [i for i in parent.issues if "function named" in i.message]
    owners = [i for i in parent.issues if i.resolution_target in {"F-LEVEL", "F-TAG"}]
    assert len(owners) == 2 and {i.resolution_target for i in owners} == {"F-LEVEL", "F-TAG"}
    assert all(i.code == "SOURCE_CONFLICT" and i.severity == "BLOCKING" for i in owners)
    child = read(release, doc, review=_fact_edit(parent, "frame_format", "EXTENDED"))
    assert sorted(child.issues, key=lambda i: i.issue_id) == sorted(
        [other, *owners], key=lambda i: i.issue_id
    )
    assert set(child.unresolved_items) == {i.issue_id for i in child.issues}


def test_review_covers_every_native_row_in_the_fact_and_rejects_missing_references(
    tmp_path, release
):
    doc = workbook(tmp_path, "switches", WIDE, WIDE | {"Rocker switch ID": 2048})
    parent = read(release, doc)
    assert len(parent.source_issue_ids) == 2
    review = _fact_edit(parent, "frame_format", "EXTENDED")
    [answer] = review.facts
    assert len(answer.assertion_ids) == 2
    child = read(release, doc, review=review)
    assert not child.issues and child.assertions == parent.assertions
    partial = answer.model_copy(update={"assertion_ids": answer.assertion_ids[:1]})
    with pytest.raises(ValueError, match="reviewed assertion scope"):
        read(release, doc, review=review.model_copy(update={"facts": (partial,)}))


@pytest.mark.parametrize(
    "policy", [v for v in ("order-link-v2", "order-link-v3") if v != LINK_POLICY]
)
def test_previous_link_policy_retains_its_original_source_issue(
    tmp_path, release, monkeypatch, policy
):
    doc = workbook(tmp_path, "switches", WIDE)
    parent = read(release, doc)
    review = _fact_edit(parent, "frame_format", "EXTENDED")
    with monkeypatch.context() as old:
        old.setattr(linker, "link_policy", lambda order, registry=None: policy)
        historical = read(release, doc, review=review)
    assert historical.source_issue_ids == parent.source_issue_ids
    assert historical.issues == parent.issues
    assert replay_linked_order(canonical_json(historical), reviewed_aliases()) == historical
    assert not read(release, doc, review=review).issues


def test_http_frame_correction_replays_approves_and_cannot_be_narrowed(site, tmp_path):
    release = switch_release(
        tmp_path,
        signal_fields=CAN_FACTS | {"communication_id": "0x800", "frame_format": "EXTENDED"},
    )
    row = WIDE | {"Functional logic": BASE, "Controlled state sequence": "0/2/5/0"}
    docs = [scoped_trial(tmp_path)[0], workbook(tmp_path, "switches", row)]
    preview, run, parent = run_sources(site, release, docs)
    assert run["status"] == "WAITING_REVIEW" and not parent["can_approve"]
    [fact] = [f for f in parent["facts"] if f["property"] == "frame_format"]
    assert fact["value"] == "STANDARD"
    answer = dict(
        kind="fact",
        expected_generation=1,
        expected_decision_revision_id=parent["decision_revision_id"],
        fact_id=fact["fact_id"],
        value="EXTENDED",
        reason="Correct the format while retaining the original message ID",
        basis="Synthetic signal inventory",
    )
    url = "/orders/TRIAL/clarifications"
    result = site.post(url, "review-format", answer)
    revision = result["decision_revision_id"]
    child = site.get("/decisions/" + revision)
    assert child["input_generation"] == 2
    assert child["can_approve"] and child["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    evidence = site.runner.repo.evidence(revision).order
    assert replay_linked_order(canonical_json(evidence), reviewed_aliases()) == evidence
    assert not evidence.issues
    signed = approve_request(site, child)
    assert signed["validation_hash"] == child["validation_hash"]
    narrow = answer | dict(
        expected_generation=2, expected_decision_revision_id=revision, value="STANDARD"
    )
    assert site.post(url, "narrow", narrow, 409)["code"] == "INVALID_FACT"
    current = site.get("/orders/TRIAL")
    assert current["input_generation"] == 2 and current["current_approval"]
    assert site.get("/orders/TRIAL/imports/IN-1") == preview
    old = site.get("/decisions/" + parent["decision_revision_id"])
    assert old["validation_hash"] == parent["validation_hash"]
    assert "SOURCE_CONFLICT" in {i["code"] for i in old["report"]["issues"]}
