"""Synthetic source cells and their public, versioned Mica native import path."""

import json
from hashlib import sha256
from pathlib import Path

import pytest
from openpyxl import Workbook

from busconfig.domain.contracts import LinkedOrder, SourceDocument, ValueState
from busconfig.domain.serialization import canonical_json
from busconfig.orders.linker import replay_linked_order
from busconfig.orders.mica import reviewed_aliases, scope_issues
from busconfig.orders.native import inspect_order_sources, native_document_id
from busconfig.orders.replay import replay_issue
from synthetic.renderers.pebble import LOGIC, PINS, REVISION, SCOPES, SWITCH


def workbook(folder, role, *rows, edit=None, version="v2"):
    """Author independently of the parser and its header registry."""
    path = folder / f"{role}.xlsx"
    book = Workbook()
    sheet = book.active
    sheet.title = role
    sheet.append([f"{REVISION}  ·  {role}"])
    headers = tuple(rows[0])
    sheet.append([SCOPES.get(k, "CURRENT_ORDER") for k in headers])
    sheet.append(headers)
    if role != "pins":
        sheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(headers))
    for row in rows:
        sheet.append([row[k] for k in headers])
    if edit:
        edit(sheet)
    book.save(path)
    book.close()
    byte_hash = "sha256:" + sha256(path.read_bytes()).hexdigest()
    layout = f"mica-{role}-{version}"
    reader = "xlsx-values-v2"
    return SourceDocument(
        document_id=native_document_id(role, REVISION, byte_hash, reader, layout),
        role=role,
        business_revision=REVISION,
        layout_profile=layout,
        parser_version=reader,
        original_path=str(path),
        byte_hash=byte_hash,
    )


def read(knowledge, *documents, **kwargs):
    order, receipts = inspect_order_sources(documents, knowledge, **kwargs)
    assert all(p.completeness.complete for p in receipts)
    assert not list(scope_issues(order))
    assert replay_issue(order) is None
    restored = replay_linked_order(canonical_json(order), reviewed_aliases())
    assert canonical_json(restored) == canonical_json(order)
    return order


def test_pins_logic_and_switches_share_one_instance_and_keep_native_scope(tmp_path, release):
    order = read(
        release,
        workbook(tmp_path, "pins", PINS),
        workbook(tmp_path, "logic", LOGIC),
        workbook(tmp_path, "switches", SWITCH),
    )
    assert not order.issues
    [instance] = order.instances
    assert instance.function_id == "F-LEVEL"
    assert len(order.links) == 3 and all(
        link.disposition == "ACCEPTED" and link.method == "EXACT_COMPONENT_ID"
        for link in order.links
    )
    facts = {f.property: f.value for f in order.facts}
    assert (
        facts.items()
        >= {
            "controller": "CTRL-A",
            "connector": "K2",
            "pin": "7",
            "hardware_revision": "R1",
            "direction": "IN",
            "port_role": "STEP",
            "binding": "DIAL-A",
            "positions": 2,
            "mechanism": "momentary",
            "sequence": (0, 2, 4, 6, 0),
            "indicator_color": "amber",
            "backlight_color": "ice",
            "switch_type": "rocker",
            "connection_mode": "HARDWIRED",
        }.items()
    )
    assert "communication_id" not in facts
    assert not {"CTRL-B/K2.7@R0", "spare", "No change"}.intersection(facts.values())
    blocks = {b.block_id: b for b in order.source_blocks}
    clauses = {c.raw_text: c for c in order.clauses}
    for raw, scope, cell in (
        ("CTRL-B/K2.7@R0", "HISTORICAL_REFERENCE", "J4"),
        ("spare", "PLANNED_USE", "K4"),
        ("硬线", "CURRENT_ORDER", "L4"),
    ):
        clause = clauses[raw]
        assert clause.statement_scope == scope
        assert blocks[clause.source_span.block_id].locator.cells == (cell,)
    assert clauses["No change"].kind == "CONTEXT"
    assert len(order.requirements) == 3
    assert len(next(f for f in order.facts if f.property == "sequence").assertion_ids) == 2


def test_can_id_without_signal_definition_does_not_establish_a_signal(tmp_path, release):
    order = read(
        release,
        workbook(tmp_path, "switches", SWITCH | {"Rocker switch ID": "0x123"}),
    )
    facts = {f.property: f.value for f in order.facts}
    assert facts["connection_mode"] == "CAN" and facts["communication_id"] == "0x123"
    assert "SIGNAL_DEFINITION_MISSING" in {i.code for i in order.issues}
    assert order.unresolved_items and not order.links


def test_cli_reads_explicit_layout_without_changing_the_legacy_knowledge(tmp_path):
    from busconfig.cli import main

    root = tmp_path / "orders" / "pebble"
    root.mkdir(parents=True)
    docs = (
        workbook(root, "logic", LOGIC),
        workbook(root, "switches", SWITCH),
        workbook(root, "pins", PINS),
    )
    files = [
        dict(
            role=doc.role,
            path=f"orders/pebble/{doc.role}.xlsx",
            layout_profile=doc.layout_profile,
            business_revision=REVISION,
            sha256=doc.byte_hash[7:],
        )
        for doc in docs
    ]
    (tmp_path / "manifest.json").write_text(json.dumps({"files": files}))
    folder = Path("docs/examples/mica-knowledge")
    knowledge_id = json.loads((folder / "snapshot.json").read_bytes())["snapshot_id"]
    target = tmp_path / "draft"
    assert (
        main(
            [
                "run",
                "--order",
                str(root),
                "--knowledge",
                str(folder),
                "--knowledge-id",
                knowledge_id,
                "--output",
                str(target),
                "--model",
                "disabled",
            ]
        )
        == 0
    )
    order = LinkedOrder.model_validate_json((target / "order.json").read_bytes())
    assert not order.issues and not list(scope_issues(order))
    assert {d.layout_profile for d in order.source_documents} == {d.layout_profile for d in docs}
    facts = {f.property: f.value for f in order.facts}
    assert facts["sequence"] == (0, 2, 4, 6, 0) and facts["positions"] == 2
    assert facts["controller"] == "CTRL-A" and facts["connection_mode"] == "HARDWIRED"
    assert not json.loads((target / "validation.json").read_bytes())["approval_eligible"]


def test_explicit_upload_profile_replays_on_worker_and_v1_metadata_is_unchanged(tmp_path, release):
    from types import SimpleNamespace

    from busconfig.api.intake import Upload, _documents
    from busconfig.api.uploads import Part
    from busconfig.domain.contracts import OrderSnapshot
    from busconfig.persistence.evidence import input_snapshot
    from busconfig.workflow.files import BlobStore
    from busconfig.workflow.stages import inspect_documents

    doc = workbook(tmp_path, "logic", LOGIC)
    part = Part("logic", "logic.xlsx", Path(doc.original_path).read_bytes())
    args = dict(
        expected_generation=0, expected_decision_revision_id=None, revisions={"logic": REVISION}
    )
    legacy = Upload(**args)
    assert "layout_profiles" not in json.loads(canonical_json(legacy))
    history = SimpleNamespace(prior_reader_ids=lambda documents: set())
    assert _documents(history, (), legacy, [part])["logic"].layout_profile == "mica-logic-v1"
    for profiles in (
        {"pins": "mica-pins-v2"},
        {"logic": "mica-pins-v2"},
        {"logic": "mica-logic-v3"},
    ):
        with pytest.raises(ValueError):
            _documents(history, (), Upload(**args, layout_profiles=profiles), [part])
    command = Upload(**args, layout_profiles={"logic": doc.layout_profile})
    [source] = _documents(history, (), command, [part]).values()
    assert source.document_id == doc.document_id and source.layout_profile == doc.layout_profile
    store = BlobStore(tmp_path / "store")
    store.put(part.data)
    initial = OrderSnapshot(
        order_id="P", snapshot_id="INIT", input_generation=0, documents=(), context={}
    )
    order, (receipt,) = inspect_documents(store, [source], release, snapshot=initial)
    assert receipt.completeness.complete and not order.issues
    snapshot = input_snapshot("P", 1, order)
    replay, _ = inspect_documents(
        store, snapshot.documents, release, snapshot=snapshot, rebind=True
    )
    assert canonical_json(replay) == canonical_json(order)


CAN = {
    "Rocker switch ID": "0x123",
    "Network ID": "BLUE",
    "Frame format": "STANDARD",
    "Signal ID": "UP",
    "Decoding": "BIT2_HIGH",
}
SWITCH_FACTS = {
    "positions": 2,
    "sequence": (0, 2, 4, 6, 0),
    "mechanism": "momentary",
    "indicator_color": "amber",
    "backlight_color": "ice",
    "switch_type": "rocker",
    "connection_mode": "HARDWIRED",
}
CAN_FACTS = {
    "connection_mode": "CAN",
    "communication_id": "0x123",
    "network": "BLUE",
    "frame_format": "STANDARD",
    "signal": "UP",
    "decoding": "BIT2_HIGH",
}


def example_knowledge(values, *, roles=None):
    """Create an independent fictional family, with one reviewed operand per key."""
    from busconfig.domain.contracts import (
        AttributeSpec,
        AttributeValue,
        ConfigRevision,
        KnowledgeSnapshot,
    )

    specs = {
        "positions": {"value_type": "INTEGER", "unit": "1"},
        "sequence": {"value_type": "ORDERED_SEQUENCE", "comparison_operator": "SEQUENCE_EQUALS"},
        "bindings": {
            "value_type": "BINDING_LIST",
            "comparison_operator": "SET_EQUALS",
            "binding_fields": ("controller", "connector", "pin", "hardware_revision"),
        },
    }
    for code, role in (roles or {}).items():
        specs.setdefault(code, {})["decision_role"] = role
    candidate = ConfigRevision(
        config_revision_id="M.1",
        configuration_id="M",
        function_id="F-LEVEL",
        revision="1",
        behavior="",
        applicability="always",
        source_block_ids=("K1",),
        conditions=tuple(AttributeSpec(attribute_code=k, **specs.get(k, {})) for k in values),
        attributes={
            "configuration/" + k: AttributeValue(
                value_state=ValueState.KNOWN,
                value=v,
                evidence_ids=("K1",),
                review_state="CONFIRMED",
            )
            for k, v in values.items()
        },
    )
    return KnowledgeSnapshot(
        snapshot_id="DEMO",
        function_ids=("F-LEVEL",),
        config_revisions=(candidate,),
        attribute_revision_ids=(),
        rule_revision_ids=(),
        composition_template_revision_ids=(),
    )


def check_fields(document, values, *, roles=None):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.evidence import build_order_evidence
    from busconfig.validation.candidate import check_candidate

    knowledge = example_knowledge(values, roles=roles)
    [candidate] = knowledge.config_revisions
    order = read(knowledge, document)
    evidence = build_order_evidence(order, Function(function_id="F-LEVEL"), knowledge)
    return check_candidate(evidence, candidate)


@pytest.mark.parametrize(
    ("row", "expected"), [(SWITCH, SWITCH_FACTS), (SWITCH | CAN, SWITCH_FACTS | CAN_FACTS)]
)
def test_reviewed_switch_comparisons_use_typed_scoped_evidence(tmp_path, row, expected):
    document = workbook(tmp_path, "switches", row)
    assessment = check_fields(document, expected)
    assert assessment.eligible
    assert {c.operands.target for c in assessment.checks if c.outcome == "PASS"} == set(expected)
    for check in assessment.checks:
        assert any(ref.startswith("ASSERT-") for ref in check.evidence_ids)
        assert check.instance_id is not None
    other = "CAN" if expected["connection_mode"] == "HARDWIRED" else "HARDWIRED"
    bad = check_fields(document, expected | {"positions": 5, "connection_mode": other})
    assert not bad.eligible
    assert {c.operands.target for c in bad.checks if c.outcome == "FAIL"} == {
        "positions",
        "connection_mode",
    }
    omitted = check_fields(document, {k: v for k, v in expected.items() if k != "positions"})
    assert not omitted.eligible
    assert any(c.operands.target == "positions" and c.outcome == "UNKNOWN" for c in omitted.checks)


@pytest.mark.parametrize("missing", tuple(CAN))
def test_can_requires_every_signal_cell(tmp_path, release, missing):
    row = SWITCH | CAN | {missing: "CAN" if missing == "Rocker switch ID" else "/"}
    doc = workbook(tmp_path, "switches", row)
    order = read(release, doc)
    [issue] = [i for i in order.issues if i.code == "SIGNAL_DEFINITION_MISSING"]
    assert any(
        b.block_id in issue.evidence_ids and b.formatting["header"] == missing
        for b in order.source_blocks
    )
    assert not check_fields(doc, SWITCH_FACTS | CAN_FACTS).eligible
    assert not check_fields(doc, SWITCH_FACTS | {"connection_mode": "CAN"}).eligible


@pytest.mark.parametrize("raw", [None, "/", " ", "UNKNOWN", "0x20000000", "CAN/0x123", False])
def test_unknown_connection_never_supplies_a_passing_literal(tmp_path, release, raw):
    doc = workbook(tmp_path, "switches", SWITCH | {"Rocker switch ID": raw})
    order = read(release, doc)
    [mode] = [f for f in order.facts if f.property == "connection_mode"]
    assert mode.value_state == ValueState.MISSING
    assert any(i.code == "CONNECTION_MODE_UNKNOWN" for i in order.issues)
    [native] = [a for a in order.assertions if a.property == "Rocker switch ID"]
    assert native.raw_text == ("" if raw is None else str(raw))
    if raw is False:
        assert native.value is False and native.value_state == ValueState.KNOWN
    result = check_fields(doc, SWITCH_FACTS | {"connection_mode": "UNKNOWN"})
    assert not result.eligible
    assert (
        next(c.outcome for c in result.checks if c.operands.target == "connection_mode")
        == "UNKNOWN"
    )


@pytest.mark.parametrize(("value", "projected"), [(0, "0x0"), (291, "0x123"), ("0X00aB", "0xAB")])
def test_zero_and_raw_frame_spelling_survive_normalization(tmp_path, release, value, projected):
    order = read(
        release, workbook(tmp_path, "switches", SWITCH | CAN | {"Rocker switch ID": value})
    )
    assert not order.issues
    assert next(f.value for f in order.facts if f.property == "communication_id") == projected
    source = next(a for a in order.assertions if a.property == "Rocker switch ID")
    assert source.value == value and type(source.value) is type(value)


@pytest.mark.parametrize("raw", [None, "/", False, 0, "2", "=1+1"])
def test_positions_blank_wrong_type_and_formula_are_distinct(tmp_path, release, raw):
    doc = workbook(tmp_path, "switches", SWITCH | {"Physical positions": raw})
    order, (receipt,) = inspect_order_sources([doc], release)
    assert replay_issue(order) is None
    native = next(a for a in order.assertions if a.property == "Physical positions")
    assert native.raw_text == ("" if raw is None else str(raw))
    assert not any(
        f.property == "positions" and f.value_state == ValueState.KNOWN for f in order.facts
    )
    if raw == "=1+1":
        assert not receipt.completeness.complete and native.value_state == ValueState.MISSING
    elif raw in (None, "/"):
        assert native.value_state == ValueState.MISSING
        assert "MISSING_ORDER_FIELD" in {i.code for i in order.issues}
    else:
        assert native.value == raw and type(native.value) is type(raw)
        assert "UNPARSED_REQUIREMENT" in {i.code for i in order.issues}


def test_same_contact_number_different_controllers_keep_each_device(tmp_path, release):
    rear = PINS | {"Controller endpoint": "CTRL-B/K2.7@R2", "Component ID": "PAD-R"}
    order = read(release, workbook(tmp_path, "pins", PINS, rear))
    assert not order.issues
    assert len(order.instances) == 2 and all(i.function_id == "F-LEVEL" for i in order.instances)
    assert len(order.links) == 1 and order.links[0].disposition == "REJECTED"
    assert len([a for a in order.root_demands if a.demand_state == "REQUIRED"]) == 1
    pairs = []
    for instance in order.instances:
        fields = {f.property: f.value for f in order.facts if f.subject_id == instance.instance_id}
        pairs.append(
            (fields["controller"], fields["connector"], fields["pin"], fields["hardware_revision"])
        )
    assert sorted(pairs) == [("CTRL-A", "K2", "7", "R1"), ("CTRL-B", "K2", "7", "R2")]


def test_multiple_endpoints_keep_pairs_and_shared_row_behavior(tmp_path, release):
    row = PINS | {
        "Controller endpoint": "CTRL-A/K2.7@R1|CTRL-B/K9.6@R2",
        "Logic description": (
            "WHEN ALL(POWER = TRUE, STEP = TRUE) THEN SET L = TRUE\n"
            "WHEN ALL(POWER = TRUE, STEP = FALSE) THEN SET L = FALSE"
        ),
    }
    doc = workbook(tmp_path, "pins", row)
    order = read(release, doc, signal_ids=("POWER", "STEP", "L"))
    assert not order.issues
    [instance] = order.instances
    values = next(f.value for f in order.facts if f.property == "bindings")
    assert [dict(v) for v in values] == [
        dict(controller="CTRL-A", connector="K2", pin="7", hardware_revision="R1"),
        dict(controller="CTRL-B", connector="K9", pin="6", hardware_revision="R2"),
    ]
    assert len(order.requirements) == 2
    for requirement in order.requirements:
        assert requirement.scope == instance.instance_id
        assert requirement.behavior.condition.operator == "ALL"
        assert requirement.behavior.condition.operands[0].signal == "POWER"
    assert len({c.source_span.block_id for c in order.clauses if c.requirement_id}) == 1


def test_no_change_without_description_cannot_inherit_an_unpinned_baseline(tmp_path, release):
    for baseline in (None, "Mica-R0"):
        row = LOGIC | {"Control description": "/", "Baseline revision": baseline}
        order = read(release, workbook(tmp_path, "logic", row))
        assert not order.requirements and not order.linked_baselines
        assert "CURRENT_DESCRIPTION_MISSING" in {i.code for i in order.issues}
        assert ("BASELINE_MISSING" in {i.code for i in order.issues}) == bool(baseline)
        assert not any(a.demand_state == "REQUIRED" for a in order.root_demands)


def test_unsupported_parent_never_becomes_an_unconditional_action(tmp_path, release):
    row = LOGIC | {"Control description": "WHEN POWER = TRUE:\n  SET mode = ON"}
    order = read(release, workbook(tmp_path, "logic", row), signal_ids=("POWER",))
    assert not any(f.property == "mode" for f in order.facts)
    assert len(order.residual_demands) == 2


def test_legacy_native_order_still_replays_byte_for_byte(load_case):
    frozen = Path("docs/examples/m1/E01/order.json").read_bytes()
    assert canonical_json(load_case("E01")) + b"\n" == frozen
    assert canonical_json(replay_linked_order(frozen, reviewed_aliases())) + b"\n" == frozen


def test_v2_replay_cannot_drop_a_source_stage_signal_blocker(tmp_path, release):
    doc = workbook(tmp_path, "switches", SWITCH | {"Rocker switch ID": "0x123"})
    order = read(release, doc)
    edited = order.model_copy(
        update=dict(issues=(), source_issue_ids=(), unresolved_items=(), clarifications=())
    )
    assert replay_issue(edited).code == "SOURCE_REPLAY_MISMATCH"
    with pytest.raises(ValueError, match="replay"):
        replay_linked_order(canonical_json(edited), reviewed_aliases())


def test_missing_decoding_and_contradictory_frame_are_independent(tmp_path, release):
    row = SWITCH | CAN | {"Rocker switch ID": "0x800", "Decoding": "/"}
    order = read(release, workbook(tmp_path, "switches", row))
    assert {i.code for i in order.issues} == {"SIGNAL_DEFINITION_MISSING", "SOURCE_CONFLICT"}
    extended = row | {"Frame format": "EXTENDED", "Decoding": "BIT2_HIGH"}
    assert not read(release, workbook(tmp_path, "switches", extended)).issues


def test_signal_requires_its_own_supported_cell_not_a_same_named_property(tmp_path, release):
    imported = (
        SWITCH
        | CAN
        | {
            "Decoding": "UNKNOWN",
            "Functional logic": "FUNCTION F-LEVEL REQUIRED\nSET decoding = BIT2_HIGH",
        }
    )
    order = read(release, workbook(tmp_path, "switches", imported))
    assert {i.code for i in order.issues} == {"UNPARSED_REQUIREMENT", "SIGNAL_DEFINITION_MISSING"}
    hardwire = SWITCH | {"Signal ID": "UP"}
    order = read(release, workbook(tmp_path, "switches", hardwire))
    assert {i.code for i in order.issues} == {"SOURCE_CONFLICT"}


def test_conflicting_description_does_not_silently_switch_functions(tmp_path, release):
    conflicted = LOGIC | {"Control description": "FUNCTION F-TAG REQUIRED"}
    order = read(release, workbook(tmp_path, "logic", conflicted))
    conflicts = [i for i in order.issues if i.code == "SOURCE_CONFLICT"]
    [native] = [a for a in order.assertions if a.property == "Function ID"]
    [row] = [i for i in conflicts if i.resolution_target == native.subject_id]
    assert {
        b.formatting["header"] for b in order.source_blocks if b.block_id in row.evidence_ids
    } == {"Function ID", "Control description"}
    assert len(conflicts) == 3
    assert {i.resolution_target for i in conflicts} == {native.subject_id, "F-TAG", "F-LEVEL"}
    for issue in conflicts:
        assert set(row.evidence_ids) <= set(issue.evidence_ids)


def test_only_pinned_baselines_link_without_inheriting_current_facts(tmp_path, release):
    from busconfig.domain.contracts import OrderSnapshot

    reference = LOGIC | {"Control description": "BASELINE Mica-R0"}
    doc = workbook(tmp_path, "logic", reference)
    missing = read(release, doc)
    assert "BASELINE_MISSING" in {i.code for i in missing.issues}
    baseline = OrderSnapshot(
        order_id="Pebble", snapshot_id="Mica-R0", input_generation=1, documents=(), context={}
    )
    matched = read(
        release, doc, prior_context=missing.context.model_copy(update={"baselines": (baseline,)})
    )
    assert matched.linked_baselines == ("Mica-R0",)
    assert {i.code for i in matched.issues} == {"CURRENT_DESCRIPTION_MISSING"}
    assert not matched.requirements


def test_product_and_controller_pairs_are_independently_required(tmp_path):
    row = PINS | {"Controller endpoint": "CTRL-A/K2.7@R1|CTRL-B/K9.6@R2"}
    doc = workbook(tmp_path, "pins", row)
    first = dict(controller="CTRL-A", connector="K2", pin="7", hardware_revision="R1")
    second = dict(controller="CTRL-B", connector="K9", pin="6", hardware_revision="R2")
    product = dict(direction="IN", port_role="STEP", binding="DIAL-A")
    assert check_fields(doc, dict(product, bindings=(second, first))).eligible
    transposed = (first | {"pin": "6"}, second | {"pin": "7"})
    assert not check_fields(doc, dict(product, bindings=transposed)).eligible
    assert not check_fields(doc, dict(product, bindings=(first, second), binding="DIAL-B")).eligible
    assert not check_fields(doc, dict(bindings=(first, second))).eligible


def test_conflicting_physical_fields_cite_each_original_cell(tmp_path, release):
    row = LOGIC | {"Control description": "SET positions = 3\nSET mechanism = latching"}
    docs = (workbook(tmp_path, "switches", SWITCH), workbook(tmp_path, "logic", row))
    order = read(release, *docs)
    conflicts = {f.property: f for f in order.facts if f.value_state == ValueState.CONFLICT}
    assert set(conflicts) == {"positions", "mechanism"}
    for fact in conflicts.values():
        [issue] = [i for i in order.issues if i.resolution_target == fact.fact_id]
        assert issue.code == "SOURCE_CONFLICT"
        assert set(fact.assertion_ids) <= set(issue.evidence_ids)
        assert {b.document_id for b in order.source_blocks if b.block_id in issue.evidence_ids} == {
            d.document_id for d in docs
        }


def test_unmapped_or_unregistered_profile_does_not_guess(tmp_path, release):
    doc = workbook(tmp_path, "logic", LOGIC | {"Undeclared": "SET spare = TRUE"})
    order, (receipt,) = inspect_order_sources([doc], release)
    assert not receipt.completeness.complete
    assert any(
        b.raw_text == "SET spare = TRUE" and b.effective_status == "UNRESOLVED"
        for b in order.source_blocks
    )
    assert not any(f.property == "spare" for f in order.facts)
    for wrong in ("mica-logic-v3", "mica-switches-v2"):
        with pytest.raises(ValueError):
            inspect_order_sources([doc.model_copy(update={"layout_profile": wrong})], release)


@pytest.mark.parametrize(
    ("header", "code"),
    [
        ("Indicator color", "indicator_color"),
        ("Backlight color", "backlight_color"),
        ("Controlled state sequence", "sequence"),
    ],
)
def test_an_empty_optional_cell_never_supplies_a_pass(tmp_path, release, header, code):
    doc = workbook(tmp_path, "switches", SWITCH | {header: "/"})
    order = read(release, doc)
    assert not order.issues
    source = next(a for a in order.assertions if a.property == header)
    assert source.value_state == ValueState.MISSING and source.raw_text == "/"
    undeclared = check_fields(doc, {k: v for k, v in SWITCH_FACTS.items() if k != code})
    assert undeclared.eligible
    assert not any(c.operands.target == code for c in undeclared.checks)
    for role in ("REQUIRED_CONDITION", "PREFERENCE", "DISPLAY_ONLY"):
        result = check_fields(doc, SWITCH_FACTS, roles={code: role})
        assert result.eligible == (role != "REQUIRED_CONDITION")
        [check] = [c for c in result.checks if c.operands.target == code]
        assert check.outcome == "UNKNOWN" and check.reason == "ORDER_MISSING"


def test_mixed_explicit_versions_replay_with_their_own_semantics(tmp_path, release):
    v1 = {"Component": "Route tag", "Fitted": False, "Socket": "/", "Signed by": "trim desk"}
    docs = (
        workbook(tmp_path, "logic", LOGIC),
        workbook(tmp_path, "trim", v1, version="v1"),
    )
    order = read(release, *docs)
    assert not order.issues
    states = {d.function_id: d.demand_state for d in order.root_demands}
    assert states["F-LEVEL"] == "REQUIRED" and states["F-TAG"] == "NOT_REQUIRED"
    assert {d.layout_profile for d in order.source_documents} == {"mica-trim-v1", "mica-logic-v2"}


@pytest.mark.parametrize("change", ["hidden", "struck", "duplicate"])
def test_noncurrent_or_ambiguous_controller_cells_stay_in_the_ledger(tmp_path, release, change):
    from openpyxl.styles import Font

    def edit(sheet):
        if change == "hidden":
            sheet.column_dimensions["E"].hidden = True
        elif change == "struck":
            sheet["E4"].font = Font(strike=True)
        else:
            sheet["F3"] = "Controller endpoint"

    doc = workbook(tmp_path, "pins", PINS, edit=edit)
    order, (receipt,) = inspect_order_sources([doc], release)
    assert not receipt.completeness.complete
    [source] = [b for b in order.source_blocks if b.locator.cells == ("E4",)]
    assert source.raw_text == "CTRL-A/K2.7@R1" and source.effective_status == "UNRESOLVED"
    assert not {f.property for f in order.facts}.intersection({"controller", "connector", "pin"})
    assert replay_issue(order) is None


@pytest.mark.parametrize(
    "endpoint",
    [
        "7",
        "CTRL-A/K2.7@R1|",
        "CTRL-A/K2.7@R1|CTRL-A/K2.7@R1",
        "CTRL-A/K2.7@UNKNOWN",
        "CTRL-A/K2.7@R1\nSET pin = 8",
    ],
)
def test_incomplete_or_detached_controller_cannot_match(tmp_path, release, endpoint):
    doc = workbook(tmp_path, "pins", PINS | {"Controller endpoint": endpoint})
    order = read(release, doc)
    assert {"UNPARSED_REQUIREMENT"} <= {i.code for i in order.issues}
    assert not {f.property for f in order.facts}.intersection(
        {"controller", "connector", "pin", "bindings"}
    )


@pytest.mark.parametrize(
    "key", ["Current connection", "Direction", "Port role", "Controller endpoint"]
)
def test_whitespace_cannot_hide_a_missing_required_pin_field(tmp_path, release, key):
    doc = workbook(tmp_path, "pins", PINS | {key: "   "})
    order = read(release, doc)
    assert next(a for a in order.assertions if a.property == key).raw_text == "   "
    assert "MISSING_ORDER_FIELD" in {i.code for i in order.issues}


@pytest.mark.parametrize("key", ["Component ID", "Function ID"])
def test_repeated_unknown_is_not_an_exact_identity_and_other_rows_still_link(
    tmp_path, release, key
):
    uncertain = {"Component ID": "PAD-M", key: "UNKNOWN"}
    docs = (
        workbook(tmp_path, "pins", PINS, PINS | {"Device": "Spare pad"} | uncertain),
        workbook(tmp_path, "switches", SWITCH, SWITCH | {"Component": "Rear pad"} | uncertain),
    )
    order = read(release, *docs)
    subjects = {
        a.subject_id for a in order.assertions if a.property == key and a.value == "UNKNOWN"
    }
    assert len(subjects) == 2
    assert subjects == {
        i.resolution_target for i in order.issues if i.code == "IDENTITY_INCOMPLETE"
    }
    assert subjects == {i.resolution_target for i in order.issues if i.code == "AMBIGUOUS_JOIN"}
    [uncertain_link] = [link for link in order.links if link.disposition == "UNCERTAIN"]
    assert {uncertain_link.source_entity_id, uncertain_link.target_entity_id} == subjects
    [valid] = [link for link in order.links if link.disposition == "ACCEPTED"]
    assert valid.method == "EXACT_COMPONENT_ID"
    assert not subjects.intersection({valid.source_entity_id, valid.target_entity_id})
    assert len(order.instances) == 3


def test_indented_followup_cannot_escape_a_known_condition(tmp_path, release):
    logic = LOGIC | {"Control description": "WHEN POWER = TRUE THEN SET L = TRUE\n  SET mode = ON"}
    order = read(release, workbook(tmp_path, "logic", logic), signal_ids=("POWER", "L"))
    [conditional] = order.requirements
    assert conditional.behavior.condition.signal == "POWER"
    assert not any(f.property == "mode" for f in order.facts)
    [residual] = order.residual_demands
    assert (
        next(c for c in order.clauses if c.clause_id == residual.clause_id).raw_text
        == "SET mode = ON"
    )


@pytest.mark.parametrize("missing", ["/", "UNKNOWN", "uNkNoWn", "未知", False, None])
def test_incomplete_identity_is_not_conflicting_positive_evidence(tmp_path, release, missing):
    order = read(release, workbook(tmp_path, "logic", LOGIC | {"Function ID": missing}))
    assert {i.code for i in order.issues} == {"IDENTITY_INCOMPLETE"}
    assert {d.function_id for d in order.root_demands if d.demand_state == "REQUIRED"} == {
        "F-LEVEL"
    }


def test_hardwired_blank_can_metadata_is_not_a_signal_claim(tmp_path, release):
    row = SWITCH | {"Rocker switch ID": "HARDWIRED", "Signal ID": "  "}
    order = read(release, workbook(tmp_path, "switches", row))
    assert not order.issues
    assert next(a for a in order.assertions if a.property == "Signal ID").raw_text == "  "
    assert not any(f.property == "signal" for f in order.facts)


@pytest.mark.parametrize("role", ["logic", "pins", "switches"])
def test_declared_layout_matches_the_pinned_reader(role):
    from busconfig.ingest.xlsx_parser import load_layout_profile
    from busconfig.orders.native import mica_layout

    name = f"mica-{role}-v2"
    assert mica_layout(role, name) == load_layout_profile(Path("config/layouts") / f"{name}.yaml")


@pytest.mark.parametrize(
    "leader, indent",
    [
        ("WHEN POWER = TRUE THEN SET L = TRUE", "\u00a0\u00a0"),
        ("WHEN POWER = TRUE THEN SET L = TRUE", "\u2002"),
        ("While asleep ignore it.", "  "),
        (
            "Tide step. While the gallery is awake advance through 0/2/5/0, once per actuation.",
            "\t",
        ),
    ],
)
def test_nested_action_does_not_escape_any_supported_condition(tmp_path, release, leader, indent):
    row = LOGIC | {"Control description": leader + "\n" + indent + "SET mode = ON"}
    order = read(release, workbook(tmp_path, "logic", row), signal_ids=("POWER", "L"))
    assert not any(f.property == "mode" for f in order.facts)
    [pending] = order.residual_demands
    clause = next(c for c in order.clauses if c.clause_id == pending.clause_id)
    assert clause.raw_text == "SET mode = ON"
    assert clause.source_span.text_span.start == len(leader + "\n" + indent)


def test_rendered_profile_bundle_is_repeatable_and_can_be_loaded(tmp_path, release):
    from busconfig.orders.native import load_native_order
    from synthetic.renderers.pebble import render

    def inventory(folder):
        return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

    first = tmp_path / "native"
    second = tmp_path / "repeat"
    render(first)
    original = inventory(first)
    assert len(original) == 4
    with pytest.raises(FileExistsError):
        render(first)
    render(second)
    assert inventory(first) == original == inventory(second)
    order = load_native_order(first / "orders" / "pebble", release)
    assert not order.issues and replay_issue(order) is None
    assert {d.layout_profile for d in order.source_documents} == {
        "mica-logic-v2",
        "mica-pins-v2",
        "mica-switches-v2",
    }
    assert len(order.instances) == 1
    values = {f.property: f.value for f in order.facts}
    assert values["connection_mode"] == "HARDWIRED"
    assert values["controller"] == "CTRL-A" and values["binding"] == "DIAL-A"
    assert values["positions"] == 2 and values["sequence"] == (0, 2, 4, 6, 0)
