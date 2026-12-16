"""A native scalar and its typed interpretation have one review scope."""

import pytest

from busconfig.domain.serialization import canonical_json
from busconfig.orders.linker import replay_linked_order
from busconfig.orders.mica import reviewed_aliases
from tests.integration.test_connection_reviews import _fact_edit
from tests.integration.test_export_api import approve_request
from tests.integration.test_missing_fields_review import _missing
from tests.integration.test_native_profiles import CAN, CAN_FACTS, PINS, SWITCH, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial
from tests.integration.test_published_bindings import PAIR, _publish
from tests.integration.test_signal_edits import _change, _resolve
from tests.integration.test_source_behavior_http import BASE
from tests.level_cases import switch_release


@pytest.mark.parametrize(
    ("header", "key", "other"),
    [
        ("Network ID", "network", "SAND"),
        ("Signal ID", "signal", "SIDE"),
        ("Frame format", "frame_format", "EXTENDED"),
        ("Decoding", "decoding", "BIT0_HIGH"),
        ("Mechanism", "mechanism", "latching"),
        ("Current connection", "binding", "DIAL-C"),
    ],
)
def test_one_correction_per_disputed_value_preserves_both_native_cells(
    tmp_path, release, header, key, other
):
    role, row = ("pins", PINS) if key == "binding" else ("switches", SWITCH | CAN)
    doc = workbook(tmp_path, role, row, row | {header: other})
    parent = read(release, doc)
    raw = [a for a in parent.assertions if a.property == header]
    assert len(raw) == 2
    [conflict] = [f for f in parent.facts if f.property == key]
    assert conflict.value_state == "CONFLICT"
    child = read(release, doc, review=_fact_edit(parent, key, row[header]))
    assert parent.assertions == child.assertions
    assert not child.issues
    assert replay_linked_order(canonical_json(child), reviewed_aliases()) == child
    [answer] = [f for f in child.facts if f.property == key]
    assert answer.review_state == "CONFIRMED"
    blocks = {a.source_block_ids[0] for a in raw}
    assert blocks <= {
        a.source_block_ids[0] for a in child.assertions if a.assertion_id in answer.assertion_ids
    }


@pytest.mark.parametrize(
    ("header", "key", "value", "column"),
    [
        ("Mechanism", "mechanism", "momentary", "Functional logic"),
        ("Current connection", "binding", "DIAL-A", "Logic description"),
    ],
)
@pytest.mark.parametrize("blank", ["/", "   ", "\t", "\u3000"])
def test_corroborating_text_needs_an_explicit_answer_for_a_blank_cell(
    tmp_path, release, header, key, value, column, blank
):
    doc = _missing(tmp_path, header, **{column: BASE, header: blank})
    parent = read(release, doc)
    [missing] = [a for a in parent.assertions if a.property == header]
    assert missing.raw_text == blank
    assert missing.value_state == ("MISSING" if blank == "/" else "KNOWN")
    [gap] = [i for i in parent.issues if i.code == "MISSING_ORDER_FIELD"]
    assert set(missing.source_block_ids) <= set(gap.evidence_ids)
    child = read(release, doc, review=_fact_edit(parent, key, value))
    assert not child.issues
    [edited] = [f for f in child.facts if f.property == key]
    assert missing.assertion_id in edited.assertion_ids and len(edited.assertion_ids) >= 2
    assert edited.review_state == "CONFIRMED" and child.assertions == parent.assertions
    assert replay_linked_order(canonical_json(child), reviewed_aliases()) == child


@pytest.mark.parametrize(
    ("case", "blank"),
    [
        ("network", "/"),
        ("mechanism", "/"),
        ("blank", "/"),
        ("connection", "/"),
        pytest.param("blank", "   ", id="mechanism-space"),
        pytest.param("connection", "   ", id="connection-space"),
    ],
)
def test_each_native_dispute_has_one_actionable_correction(site, tmp_path, case, blank):
    field = "network" if case == "network" else "mechanism"
    value = "BLUE" if case == "network" else "momentary"
    if case != "connection":
        kb = switch_release(tmp_path, signal_fields=CAN_FACTS if case == "network" else None)
    row = SWITCH | {"Functional logic": BASE, "Controlled state sequence": "0/2/5/0"}
    if case == "network":
        rows = [row | CAN, row | CAN | {"Network ID": "SAND"}]
    elif case == "mechanism":
        rows = [row, row | {"Mechanism": "latching"}]
    else:
        rows = [row | {"Mechanism": blank}]
    if case == "connection":
        field, value = "binding", "DIAL-A"
        kb = _publish(tmp_path)
        row = PINS | {
            "Controller endpoint": PAIR,
            "Current connection": blank,
            "Logic description": BASE,
        }
        doc = workbook(tmp_path, "pins", row)
    else:
        doc = workbook(tmp_path, "switches", *rows)
    docs = [scoped_trial(tmp_path)[0], doc]
    preview, _, parent = run_sources(site, kb, docs)
    deny_signature(site, parent)
    path = "/decisions/" + parent["decision_revision_id"]
    packet = site.get(path + "/functions/F-LEVEL")
    assert list(packet["correctable_facts"].values()).count(field) == 1
    [before] = [f for f in parent["facts"] if f["property"] == field]
    child = _change(site, parent, field, value)
    [after] = [f for f in child["facts"] if f["property"] == field]
    assert after["assertion_ids"] == before["assertion_ids"]
    assert child["can_approve"] and child["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    assert approve_request(site, child)["validation_hash"] == child["validation_hash"]
    assert site.get("/orders/TRIAL/imports/IN-1") == preview
    assert site.get(path)["validation_hash"] == parent["validation_hash"]


@pytest.mark.parametrize("key", ["mechanism", "binding"])
def test_legacy_layout_two_raw_values_are_still_reviewable(tmp_path, release, key):
    if key == "mechanism":
        role = "switches"
        header, values = "Mechanism", ["momentary", "latching"]
        row = {"Component": "Shelf dial with petal cap", "Preferred lens": "/", "Switch model": "/"}
    else:
        role = "pins"
        header, values = "Current connection", ["DIAL-A", "DIAL-B"]
        row = {
            "Device": "Shelf dial",
            "Loom note": "Reed collar",
            "Prior order connection": "/",
            "Planned use": "spare",
        }
    rows = [row | {header: value} for value in values]
    doc = workbook(tmp_path, role, *rows, version="v1")
    parent = read(release, doc)
    assert parent.context.link_policy == "order-link-v7"
    assert len([i for i in parent.issues if i.code == "SOURCE_CONFLICT"]) == 1
    child = read(release, doc, review=_fact_edit(parent, key, values[0]))
    assert not any(i.code == "SOURCE_CONFLICT" for i in child.issues)
    assert parent.assertions == child.assertions


def test_previous_link_receipt_keeps_its_second_question(tmp_path, release, monkeypatch):
    from busconfig.domain.order_sources import outdated_links
    from busconfig.orders import linker

    doc = workbook(tmp_path, "switches", SWITCH | CAN, SWITCH | CAN | {"Network ID": "SAND"})
    with monkeypatch.context() as prior:
        prior.setattr(linker, "link_policy", lambda order, registry=None: "order-link-v5")
        parent = read(release, doc)
        answer = _fact_edit(parent, "network", "BLUE")
        child = read(release, doc, review=answer)
    assert len([i for i in parent.issues if i.code == "SOURCE_CONFLICT"]) == 2
    assert len([i for i in child.issues if i.code == "SOURCE_CONFLICT"]) == 1
    assert replay_linked_order(canonical_json(child), reviewed_aliases()) == child
    assert outdated_links(child)
    assert not read(release, doc, review=answer).issues


@pytest.mark.parametrize("first", ["network", "signal"])
def test_three_native_rows_keep_independent_disputes(tmp_path, release, first):
    row = SWITCH | CAN
    doc = workbook(
        tmp_path, "switches", row, row | {"Network ID": "SAND"}, row | {"Signal ID": "SIDE"}
    )
    order = read(release, doc)
    facts = {f.property: f for f in order.facts if f.value_state == "CONFLICT"}
    assert set(facts) == {"network", "signal"}
    [other] = [key for key in facts if key != first]
    answers = {first: CAN_FACTS[first]}
    middle = read(release, doc, review=_resolve(order, answers))
    [remaining] = middle.issues
    assert remaining.resolution_target == facts[other].fact_id
    assert remaining in order.issues
    answers[other] = CAN_FACTS[other]
    child = read(release, doc, review=_resolve(order, answers))
    assert not child.issues and child.assertions == order.assertions
    assert replay_linked_order(canonical_json(child), reviewed_aliases()) == child
