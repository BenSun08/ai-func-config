"""A scoped reviewer can settle exactly the missing scalar named by the answer."""

from types import SimpleNamespace

import pytest

from busconfig.domain.contracts import ReviewState, ValueState
from busconfig.domain.order_sources import order_id
from busconfig.domain.serialization import canonical_json
from busconfig.orders import linker
from busconfig.orders.linker import replay_linked_order
from busconfig.orders.mica import reviewed_aliases
from tests.integration.test_connection_reviews import _fact_edit
from tests.integration.test_export_api import approve_request
from tests.integration.test_native_profiles import PINS, SWITCH, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial
from tests.integration.test_source_behavior_http import BASE
from tests.level_cases import switch_release

_STEP = (
    "Tide step. While the gallery is awake advance through 0/2/5/0, once per actuation.\n"
    "While asleep ignore it."
)
_CASES = (
    ("connection_mode", "connection_mode", "HARDWIRED", "CONNECTION_MODE_UNKNOWN"),
    ("Mechanism", "mechanism", "momentary", "MISSING_ORDER_FIELD"),
    ("Current connection", "binding", "DIAL-A", "MISSING_ORDER_FIELD"),
)


def _missing(folder, field, **changes):
    row = SWITCH | {
        "Functional logic": _STEP + "\nSET binding = DIAL-A",
        "Controlled state sequence": "0/2/5/0",
    }
    if field == "Current connection":
        return workbook(folder, "pins", PINS | {field: "/", "Logic description": _STEP} | changes)
    if field == "connection_mode":
        row.update({"Functional logic": BASE, "Rocker switch ID": "/"})
    else:
        row[field] = "/"
    return workbook(folder, "switches", row | changes)


def _review(parent, field, key, value):
    [slot] = [f for f in parent.facts if f.property == field]
    source = SimpleNamespace(facts=[slot.model_copy(update={"property": key})])
    [answer] = _fact_edit(source, key, value).facts
    fact_id = order_id("FACT", parent.order_snapshot_id, answer.subject_id, key)
    changed = answer.model_copy(update={"fact_id": fact_id, "property": key})
    return ReviewState(facts=(changed,))


@pytest.mark.parametrize(("source", "key", "value", "code"), _CASES)
def test_answer_only_supersedes_its_own_missing_slot(tmp_path, release, source, key, value, code):
    doc = _missing(tmp_path, source)
    parent = read(release, doc)
    [fact] = [f for f in parent.facts if f.property == source]
    assert fact.value_state == ValueState.MISSING
    [gap] = [i for i in parent.issues if i.code == code]
    review = _review(parent, source, key, value)
    child = read(release, doc, review=review)
    assert child.source_blocks == parent.source_blocks and child.assertions == parent.assertions
    [answer] = [f for f in child.facts if f.property == key]
    assert answer.review_state == "CONFIRMED" and answer.value == value
    assert answer.assertion_ids == fact.assertion_ids
    assert gap not in child.issues and gap.issue_id not in child.source_issue_ids
    assert child.issues == tuple(i for i in parent.issues if i != gap)


@pytest.mark.parametrize(("source", "key", "value", "code"), _CASES)
def test_old_source_decisions_retain_the_original_gap(
    tmp_path, release, monkeypatch, source, key, value, code
):
    doc = _missing(tmp_path, source)
    parent = read(release, doc)
    review = _review(parent, source, key, value)
    with monkeypatch.context() as old:
        old.setattr(linker, "link_policy", lambda order, registry=None: "order-link-v4")
        original = read(release, doc, review=review)
    assert original.issues == parent.issues and any(i.code == code for i in original.issues)
    assert replay_linked_order(canonical_json(original), reviewed_aliases()) == original
    assert not read(release, doc, review=review).issues


@pytest.mark.parametrize("space", ["   ", "\t", "\u3000"])
@pytest.mark.parametrize(("source", "key", "value", "code"), _CASES[1:])
def test_whitespace_uses_the_original_empty_slot(
    tmp_path, release, source, key, value, code, space
):
    doc = _missing(tmp_path, source, **{source: space})
    parent = read(release, doc)
    [claim] = [a for a in parent.assertions if a.property == source]
    assert claim.raw_text == claim.value == space and claim.value_state == "KNOWN"
    [fact] = [f for f in parent.facts if f.property == source]
    assert fact.value_state == ValueState.MISSING
    assert fact.assertion_ids == (claim.assertion_id,)
    [gap] = [i for i in parent.issues if i.code == code]
    child = read(release, doc, review=_review(parent, source, key, value))
    assert child.source_blocks == parent.source_blocks and child.assertions == parent.assertions
    assert gap not in child.issues and not child.source_issue_ids
    [answer] = [f for f in child.facts if f.property == key]
    assert answer.value == value and answer.review_state == "CONFIRMED"
    assert replay_linked_order(canonical_json(child), reviewed_aliases()) == child


@pytest.mark.parametrize(
    ("header", "key", "value", "column"),
    [
        ("Current connection", "binding", "DIAL-A", "Logic description"),
        ("Mechanism", "mechanism", "momentary", "Functional logic"),
    ],
)
def test_retired_whitespace_answer_preserves_its_original_gap(
    tmp_path, release, monkeypatch, header, key, value, column
):
    from busconfig.domain.order_sources import outdated_links

    doc = _missing(tmp_path, header, **{column: BASE, header: "   "})
    with monkeypatch.context() as old:
        old.setattr(linker, "link_policy", lambda order, registry=None: "order-link-v6")
        before = read(release, doc)
        prior = read(release, doc, review=_fact_edit(before, key, value))
    assert outdated_links(prior)
    assert [i.code for i in prior.issues] == ["MISSING_ORDER_FIELD"]
    assert replay_linked_order(canonical_json(prior), reviewed_aliases()) == prior
    after = read(release, doc)
    assert not outdated_links(after) and after.assertions == prior.assertions
    current = read(release, doc, review=_fact_edit(after, key, value))
    assert not current.issues


def test_v1_literal_whitespace_retains_its_value_in_a_mixed_upload(tmp_path, release):
    row = {
        "Component": "Shelf dial with petal cap",
        "Mechanism": "   ",
        "Preferred lens": "/",
        "Switch model": "/",
    }
    legacy = workbook(tmp_path, "switches", row, version="v1")
    for docs in [(legacy,), (legacy, workbook(tmp_path, "pins", PINS))]:
        linked = read(release, *docs)
        [raw] = [f for f in linked.facts if f.property == "Mechanism"]
        assert raw.value_state == "KNOWN" and raw.value == "   "


def test_same_row_still_needs_the_other_required_field(tmp_path, release):
    doc = _missing(tmp_path, "Mechanism", **{"Physical positions": "/"})
    parent = read(release, doc)
    assert len(parent.issues) == 2
    [independent] = [i for i in parent.issues if "Physical positions" in i.message]
    child = read(release, doc, review=_review(parent, "Mechanism", "mechanism", "momentary"))
    assert child.issues == (independent,)
    assert child.source_issue_ids == child.unresolved_items == (independent.issue_id,)


@pytest.mark.parametrize(("value", "native"), [("CAN", {}), ("HARDWIRED", {"Network ID": "CAN1"})])
def test_missing_mode_cannot_supply_an_id_or_dismiss_signal_fields(
    tmp_path, release, value, native
):
    doc = _missing(tmp_path, "connection_mode", **native)
    order = read(release, doc)
    with pytest.raises(ValueError, match="reviewed signal"):
        read(release, doc, review=_review(order, "connection_mode", "connection_mode", value))


@pytest.mark.parametrize(("source", "key", "value", "code"), _CASES[:2])
def test_offered_switch_correction_closes_the_gap_through_approval(
    tmp_path, site, source, key, value, code
):
    release = switch_release(tmp_path)
    docs = [scoped_trial(tmp_path)[0], _missing(tmp_path, source)]
    preview, _, parent = run_sources(site, release, docs)
    deny_signature(site, parent)
    path = "/decisions/" + parent["decision_revision_id"]
    original = site.runner.repo.evidence(parent["decision_revision_id"]).order
    [gap] = [i for i in original.issues if i.code == code]
    fields = site.get(path + "/functions/F-LEVEL")["correctable_facts"]
    [target] = [ref for ref in fields if fields[ref] == key]
    command = dict(
        kind="fact",
        fact_id=target,
        value=value,
        expected_generation=1,
        expected_decision_revision_id=parent["decision_revision_id"],
        basis="Synthetic switch table",
        reason="Supply " + key,
    )
    url = "/orders/TRIAL/clarifications"
    receipt = site.post(url, "fix", command)
    assert site.post(url, "fix", command) == receipt
    result = site.get("/decisions/" + receipt["decision_revision_id"])
    child = site.runner.repo.evidence(result["decision_revision_id"]).order
    assert child.assertions == original.assertions
    assert replay_linked_order(canonical_json(child), reviewed_aliases()) == child
    assert gap not in child.issues and result["can_approve"]
    assert approve_request(site, result)["validation_hash"] == result["validation_hash"]
    assert site.get("/orders/TRIAL/imports/IN-1") == preview
    assert site.get(path)["validation_hash"] == parent["validation_hash"]


def test_matching_exclusion_survives_correction_of_an_unrelated_field(tmp_path, site):
    release = switch_release(tmp_path)
    docs = [scoped_trial(tmp_path)[0], _missing(tmp_path, "Mechanism")]
    _, _, parent = run_sources(site, release, docs)
    path = "/orders/TRIAL/clarifications"
    initial = parent["decision_revision_id"]
    original = site.runner.repo.evidence(initial).order
    [root] = [r for r in original.root_demands if r.function_id == "F-TAG"]
    assert root.demand_state == "UNDETERMINED"
    [signed] = [b for b in original.demand_evidence if b.function_id == "F-TAG"]
    assert signed.policy_id and signed.evidence_ids
    command = dict(
        kind="demand",
        function_id="F-TAG",
        required=False,
        expected_generation=1,
        expected_decision_revision_id=initial,
        basis="Synthetic desk roster",
        reason="Confirm the signed tag exclusion",
    )
    assert (
        site.post(path, "opposite", command | {"required": True}, 409)["code"] == "DEMAND_CONFLICT"
    )
    answer = site.post(path, "exclude", command)
    assert site.post(path, "exclude", command) == answer
    current = answer["decision_revision_id"]
    assert answer["input_generation"] == 2
    preview = site.get("/decisions/" + current)
    deny_signature(site, preview)
    fields = site.get(f"/decisions/{current}/functions/F-LEVEL")["correctable_facts"]
    [target] = [ref for ref in fields if fields[ref] == "mechanism"]
    repair = dict(
        kind="fact",
        fact_id=target,
        value="momentary",
        expected_generation=2,
        expected_decision_revision_id=current,
        basis="Switch table",
        reason="Specify mechanism",
    )
    receipt = site.post(path, "fix", repair)
    assert site.post(path, "fix", repair) == receipt
    assert receipt["input_generation"] == 3
    final = receipt["decision_revision_id"]
    order = site.runner.repo.evidence(final).order
    assert order.assertions == original.assertions
    assert replay_linked_order(canonical_json(order), reviewed_aliases()) == order
    [excluded] = [r for r in order.root_demands if r.function_id == "F-TAG"]
    assert (excluded.demand_state, excluded.resolution) == ("NOT_REQUIRED", "EXCLUDED")
    [review] = order.context.review.demands
    [basis] = [b for b in order.demand_evidence if b.function_id == "F-TAG"]
    assert {review.request_hash, *signed.evidence_ids} == set(basis.evidence_ids)
    inverse = command | dict(
        expected_generation=3, expected_decision_revision_id=final, required=True
    )
    assert site.post(path, "reverse", inverse, 409)["code"] == "DEMAND_CONFLICT"
    decided = inverse | dict(function_id="F-LAMP", required=False)
    assert site.post(path, "already-known", decided, 409)["code"] == "DEMAND_CONFLICT"
    result = site.get("/decisions/" + final)
    assert result["can_approve"] and site.get("/orders/TRIAL")["input_generation"] == 3
    assert approve_request(site, result)["validation_hash"] == result["validation_hash"]
    assert site.get("/decisions/" + current)["validation_hash"] == preview["validation_hash"]


@pytest.mark.parametrize(
    ("field", "key", "value"),
    [*[(f, k, v) for f, k, v, _ in _CASES], ("frame_format", "frame_format", "EXTENDED")],
)
def test_signed_and_reviewed_absences_keep_their_distinct_sources(
    tmp_path, release, field, key, value
):
    from busconfig.domain.contracts import ReviewedDemand
    from tests.integration.test_frame_review import WIDE

    switch = (
        workbook(tmp_path, "switches", WIDE)
        if field == "frame_format"
        else _missing(tmp_path, field)
    )
    docs = [scoped_trial(tmp_path)[0], switch]
    original = read(release, *docs)
    owners = ("F-TAG", "F-LAMP")
    answers = tuple(
        ReviewedDemand(
            request_hash="sha256:" + str(i) * 64,
            reviewer="Desk",
            reason="Confirm exclusion",
            source_revision_id=f"R{i}",
            basis="Signed inventory",
            function_id=owner,
            required=False,
        )
        for i, owner in enumerate(owners, start=1)
    )
    assert all(
        r.demand_state == "UNDETERMINED" for r in original.root_demands if r.function_id in owners
    )
    answered = read(release, *docs, review=ReviewState(demands=answers))
    assert answered.issues
    correction = (
        _fact_edit(answered, key, value)
        if field == "frame_format"
        else _review(answered, field, key, value)
    )
    natural = read(release, *docs, review=correction)
    final = read(release, *docs, review=correction.model_copy(update={"demands": answers}))
    assert not final.issues and final.root_demands == natural.root_demands
    for answer in answers:
        [before] = [b for b in natural.demand_evidence if b.function_id == answer.function_id]
        [after] = [b for b in final.demand_evidence if b.function_id == answer.function_id]
        assert before.policy_id and set(after.evidence_ids) == {
            *before.evidence_ids,
            answer.request_hash,
        }
