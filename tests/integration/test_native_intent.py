"""Synthetic current facts and device identities must survive through signing checks."""

import pytest

from busconfig.domain.contracts import ValueState
from busconfig.domain.serialization import canonical_json
from busconfig.ingest.xlsx_parser import parse_xlsx
from busconfig.orders.linker import replay_linked_order
from busconfig.orders.mica import native_order_id, reviewed_aliases, scope_issues
from busconfig.orders.native import (
    inspect_order_sources,
    link_order_receipts,
    mica_layout,
    native_document_id,
)
from busconfig.orders.replay import replay_issue
from tests.integration.test_native_profiles import LOGIC, PINS, REVISION, SWITCH, read, workbook

NO_OWNER = {"Component ID": "VAPOR-A", "Function ID": "F-WATER"}
CONTROLS = {
    "pins": PINS | NO_OWNER | {"Logic description": "SET direction = IN"},
    "logic": LOGIC | NO_OWNER | {"Control description": "SET mechanism = momentary"},
    "switches": SWITCH | NO_OWNER | {"Functional logic": "SET mechanism = momentary"},
}


@pytest.mark.parametrize("role", CONTROLS)
def test_outside_current_facts_need_one_mapping_per_row_without_creating_demand(
    tmp_path, release, role
):
    doc = workbook(tmp_path, role, CONTROLS[role])
    order = read(release, doc)
    assert not any(d.demand_state == "REQUIRED" for d in order.root_demands)
    [item] = order.residual_demands
    assert item.function_id == "F-WATER" and item.requirement_id is None
    assert item.code == "CATALOG_UNKNOWN_REQUIREMENT"
    [gap] = [i for i in order.issues if i.code == item.code]
    assert item.clause_id == gap.resolution_target and item.clause_id in gap.evidence_ids
    cited = [b for b in order.source_blocks if b.block_id in gap.evidence_ids]
    assert any(b.raw_text == "F-WATER" for b in cited)
    assert any(b.raw_text.startswith("SET ") for b in cited)
    assert not any(b.formatting.get("statement_scope") != "CURRENT_ORDER" for b in cited)
    assert gap.issue_id in order.unresolved_items


def test_outside_demand_and_its_other_properties_do_not_duplicate_a_residual(tmp_path, release):
    row = CONTROLS["pins"] | {"Logic description": "FUNCTION F-WATER REQUIRED\nSET direction = IN"}
    order = read(release, workbook(tmp_path, "pins", row))
    [item] = order.residual_demands
    assert item.requirement_id and item.function_id == "F-WATER"


@pytest.mark.parametrize("location", [False, 0, "UNKNOWN", "未知", "roof left", "no/path"])
def test_bad_location_cannot_support_identity_or_disappear(tmp_path, release, location):
    docs = [
        workbook(tmp_path, role, row | {"Location": location})
        for role, row in (("logic", LOGIC), ("pins", PINS))
    ]
    order = read(release, *docs)
    invalid = [i for i in order.issues if i.code == "IDENTITY_INCOMPLETE"]
    assert len(invalid) == 2 and len(order.instances) == 2
    assert not any(link.disposition == "ACCEPTED" for link in order.links)
    for a in order.assertions:
        if a.property == "Location":
            assert a.value_state == ValueState.KNOWN and type(a.value) is type(location)
            assert a.value == location and any(
                a.source_block_ids[0] in i.evidence_ids for i in invalid
            )


@pytest.mark.parametrize("location", [None, "/", "roof"])
def test_absent_optional_location_and_scoped_identifiers(tmp_path, release, location):
    order = read(
        release,
        workbook(tmp_path, "logic", LOGIC | {"Location": location}),
        workbook(tmp_path, "pins", PINS | {"Location": location}),
    )
    assert not order.issues and len(order.instances) == 1
    assert all(
        a.value_state == (ValueState.MISSING if location != "roof" else ValueState.KNOWN)
        for a in order.assertions
        if a.property == "Location"
    )
    other = read(
        release,
        workbook(tmp_path, "logic", LOGIC),
        workbook(tmp_path, "pins", PINS | {"Location": "rear"}),
    )
    assert len(other.instances) == 2 and "AMBIGUOUS_JOIN" in {i.code for i in other.issues}


@pytest.mark.parametrize("versioned", [False, True])
def test_explicit_v2_workbook_cannot_reuse_a_v1_generated_id(tmp_path, release, versioned):
    doc = workbook(tmp_path, "logic", LOGIC)
    old = native_document_id(
        "logic", REVISION, doc.byte_hash, doc.parser_version, "mica-logic-v1", versioned=versioned
    )
    fake = doc.model_copy(update={"document_id": old})
    with pytest.raises(ValueError):
        inspect_order_sources([fake], release)
    proper = read(release, doc)
    named = read(release, doc.model_copy(update={"document_id": "DOC-custom-identity"}))
    assert named.order_snapshot_id != proper.order_snapshot_id
    assert all(b.document_id == "DOC-custom-identity" for b in named.source_blocks)


def test_rebuilt_linked_order_rejects_explicitly_reused_generated_identity(tmp_path, release):
    doc = workbook(tmp_path, "logic", LOGIC)
    order = read(release, doc)
    stale = native_document_id(
        "logic", REVISION, doc.byte_hash, doc.parser_version, "mica-logic-v1"
    )
    fake = doc.model_copy(update={"document_id": stale})
    receipt = parse_xlsx(fake, mica_layout("logic", "mica-logic-v2"))
    ctx = order.context.model_copy(update={"order_snapshot_id": native_order_id([fake], ())})
    linked = link_order_receipts([receipt], ctx)
    assert {i.code for i in scope_issues(linked)} == {"UNVERIFIED_ORDER_SCOPE"}
    assert replay_issue(linked).code == "SOURCE_REPLAY_MISMATCH"
    with pytest.raises(ValueError):
        replay_linked_order(canonical_json(linked), reviewed_aliases())


def test_grouped_bindings_compare_whole_endpoints_and_retain_the_input_order(tmp_path, release):
    forward = "CTRL-A/K2.7@R1|CTRL-B/K9.6@R2"
    reverse = "CTRL-B/K9.6@R2|CTRL-A/K2.7@R1"

    def group(value):
        return PINS | {"Controller endpoint": value}

    order = read(release, workbook(tmp_path, "pins", group(forward), group(reverse)))
    assert not order.issues
    [fact] = [f for f in order.facts if f.property == "bindings"]
    assert fact.value_state == ValueState.KNOWN and len(fact.assertion_ids) == 2
    assert {a.raw_text for a in order.assertions if a.assertion_id in fact.assertion_ids} == {
        forward,
        reverse,
    }
    changed = read(
        release, workbook(tmp_path, "pins", group(forward), group("CTRL-B/K9.7@R2|CTRL-A/K2.6@R1"))
    )
    assert any(
        f.property == "bindings" and f.value_state == ValueState.CONFLICT for f in changed.facts
    )
    sequence = read(
        release,
        workbook(tmp_path, "switches", SWITCH, SWITCH | {"Controlled state sequence": "0/6/4/2/0"}),
    )
    assert any(
        f.property == "sequence" and f.value_state == ValueState.CONFLICT for f in sequence.facts
    )


def test_uncatalogued_row_without_native_owner_clause_rejects_malformed_ledger(tmp_path, release):
    order = read(release, workbook(tmp_path, "logic", CONTROLS["logic"]))
    doc = order.model_dump(mode="json")
    [owner] = [c for c in doc["clauses"] if c["raw_text"] == "F-WATER"]
    owner["subject_id"] = "disconnected-owner"
    with pytest.raises(ValueError):
        replay_linked_order(canonical_json(doc), reviewed_aliases())
