"""T09.1 native prerequisites. Exercise the same authoring and release boundaries as the CLI."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge, snapshot_bytes

ARCHIVE = Path("tests/fixtures/anchors")


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    from synthetic.renderers.demo import render_demo

    folder = tmp_path_factory.mktemp("current") / "bundle"
    render_demo(folder)
    return folder


def compile_demo(folder):
    path = folder / "knowledge"
    inputs = KnowledgeInputs.model_validate_json((path / "knowledge-inputs.json").read_bytes())
    return compile_knowledge(inputs, directory=path)


def test_demo_builds_reproducible_sources_without_changing_native_inputs(tmp_path, demo):
    from synthetic.renderers.demo import render_demo

    copy = tmp_path / "second"
    render_demo(copy)
    manifest = (demo / "manifest.json").read_bytes()
    assert (copy / "manifest.json").read_bytes() == manifest
    assert {file.relative_to(demo).as_posix() for file in demo.rglob("*") if file.is_file()} == (
        {item["path"] for item in json.loads(manifest)["files"]} | {"manifest.json"}
    )
    for item in json.loads(manifest)["files"]:
        path = demo / item["path"]
        assert sha256(path.read_bytes()).hexdigest() == item["sha256"]
    for file in (ARCHIVE / "orders").rglob("*.xlsx"):
        assert (demo / file.relative_to(ARCHIVE)).read_bytes() == file.read_bytes()
    assert not any("gold" in p.name or "expected" in p.name for p in demo.rglob("*"))
    legacy = compile_demo(ARCHIVE).validated_snapshot()
    assert snapshot_bytes(legacy) == Path("docs/examples/mica-knowledge/snapshot.json").read_bytes()


def test_complete_demo_release_projects_native_pairs_parent_and_connected_trace(demo):
    release = compile_demo(demo).validated_snapshot()
    revisions = {c.config_revision_id: c for c in release.config_revisions}
    assert len(revisions) == 13
    level = revisions["LEVEL-A.1"]
    assert level.attributes["configuration/binding"].value == "DIAL-A"
    assert level.attributes["configuration/mechanism"].value == "momentary"
    assert level.attributes["configuration/sequence"].value == (0, 2, 5, 0)
    assert level.attributes["configuration/awake_step"].value is True
    refs = level.attributes["configuration/awake_step"].evidence_ids
    assert set(refs) <= set(level.parent_block_ids) and refs
    assert revisions["GLINT.1"].attributes["configuration/resets_on_clear"].value is False
    assert revisions["SEND.1"].attributes["configuration/emit_delay_ms"].value == 0
    assert revisions["SEND.1"].ports[0].signal_identity == "CALL-EDGE"
    assert revisions["PULSE.1"].formal_behavior.rules[0].reset_delay_ms == 12
    assert [r.rule_revision_id for r in release.contents.rules.rules] == ["FOLLOW.1"]
    [template] = release.contents.compositions
    assert template.template_revision_id == "RELAY.1"
    assert [s.ms for s in template.trace] == [0, 20, 28, 60, 72, 100]
    assert template.trace[1].changes["count"] == 1
    assert type(release).model_validate_json(snapshot_bytes(release)) == release


@pytest.mark.parametrize(
    "defect", ["text", "wrong_owner", "revision", "behavior", "library", "duplicate"]
)
def test_engineering_review_is_bound_to_each_effective_revision(demo, defect):
    path = demo / "knowledge"
    data = json.loads((path / "knowledge-inputs.json").read_bytes())
    review = data["engineering"]
    entry = next(r for r in review["revisions"] if r["config_revision_id"] == "SEND.1")
    if defect == "text":
        entry["citations"][next(iter(entry["citations"]))] = "fabricated"
    elif defect == "wrong_owner":
        entry["function_id"] = "F-TAG"
    elif defect == "revision":
        review["revisions"].remove(entry)
    elif defect == "behavior":
        entry["formal_behavior"]["evidence_ids"] = ["NOT-IN-DOC"]
    elif defect == "duplicate":
        review["revisions"].append(entry)
    else:
        review["library_hash"] = "sha256:" + "0" * 64
    result = compile_knowledge(
        KnowledgeInputs.model_validate_json(json.dumps(data)), directory=path
    )
    assert any(i.code == "ENGINEERING_REVIEW_INVALID" for i in result.issues)
    with pytest.raises(ValueError, match="BLOCKED"):
        result.validated_snapshot()


@pytest.fixture(scope="module")
def knowledge(demo):
    return compile_demo(demo).validated_snapshot()


def native(folder, name, knowledge):
    from busconfig.orders.native import load_native_order

    return load_native_order(folder / "orders" / name, knowledge)


@pytest.mark.parametrize(
    "name, required, eligible",
    [
        ("E01", {"F-LEVEL"}, {"LEVEL-A.1"}),
        ("M32-r1", {"F-LEVEL"}, {"LEVEL-A.1"}),
        ("M35-r1", {"F-BEACON"}, set()),
        ("M36-r1", {"F-BEACON"}, set()),
        ("M37-r1", {"F-BEACON"}, set()),
        ("M39-r1", {"F-TAG"}, {"INK.2", "WAX.1"}),
        ("M41-r1", {"F-CALL", "F-LAMP"}, {"STORE.1", "SEND.1", "DC.1"}),
        ("M42-r2", {"F-CALL"}, {"STORE.1"}),
    ],
)
def test_native_clauses_are_replayed_and_checked_per_device(
    demo, knowledge, name, required, eligible
):
    from busconfig.domain.contracts import Function, LinkedOrder
    from busconfig.orders.replay import NativeEvidence, replay_issue
    from busconfig.retrieval.evidence import build_order_evidence
    from busconfig.validation.candidate import check_candidate

    order = native(demo, name, knowledge)
    assert LinkedOrder.model_validate_json(order.model_dump_json()) == order
    assert replay_issue(order) is None
    assert not order.issues and not order.residual_demands
    assert {a.function_id for a in order.root_demands if a.demand_state == "REQUIRED"} == required
    assert all(a.demand_state != "NOT_REQUIRED" for a in order.root_demands)
    accepted = set()
    for function in sorted(required):
        context = build_order_evidence(order, Function(function_id=function), knowledge)
        assert context.requirements and context.identity_sources
        evidence = NativeEvidence(context)
        for r in context.requirements:
            assert evidence.verified(r)
            assert set(r.source_assertion_ids) <= evidence.support
        for c in knowledge.config_revisions:
            if c.function_id != function:
                continue
            result = check_candidate(context, c)
            if result.eligible:
                assert {r.requirement_id for r in context.requirements} == {
                    k
                    for check in result.checks
                    if check.independently_supported
                    for k in check.requirement_ids
                }
                accepted.add(c.config_revision_id)
    assert accepted == eligible


def test_native_current_historical_and_planned_have_separate_locators(demo, knowledge):
    order = native(demo, "M32-r1", knowledge)
    [instance] = order.instances
    assert instance.function_id == "F-LEVEL"
    assert len([link for link in order.links if link.disposition == "ACCEPTED"]) == 3
    facts = {f.property: f for f in order.facts}
    assert facts["binding"].value == "DIAL-A"
    assert facts["sequence"].value == (0, 2, 5, 0)
    assert len(facts["mechanism"].assertion_ids) == 2
    blocks = {b.block_id: b for b in order.source_blocks}
    for text, scope, cell in [
        ("DIAL-B", "HISTORICAL_REFERENCE", "D6"),
        ("spare input", "PLANNED_USE", "E6"),
    ]:
        [c] = [c for c in order.clauses if c.raw_text == text]
        assert c.statement_scope == scope and c.disposition == "IRRELEVANT"
        assert blocks[c.source_span.block_id].locator.cells == (cell,)
    assert not any(f.value in ("DIAL-B", "spare input") for f in order.facts)
    pair = native(demo, "M37-r1", knowledge)
    assert len(pair.instances) == 2 and all(i.function_id == "F-BEACON" for i in pair.instances)


def test_native_signed_false_slash_and_submitted_rows(demo, knowledge):
    def tag_state(folder):
        order = native(demo, folder, knowledge)
        return next(a.demand_state for a in order.root_demands if a.function_id == "F-TAG")

    assert tag_state("M33-r1") == "NOT_REQUIRED"
    assert tag_state("M34-r1") == "UNDETERMINED"
    order = native(demo, "M38-r1", knowledge)
    assert "MULTIPLE_CONFIGS_FOR_FUNCTION" in {i.code for i in order.issues}
    [raw] = order.context.selection_sources
    assert [r.config_revision_id for r in raw.rows] == ["INK.1", "INK.2"]
    assert raw.document.business_revision == "TRIM-D4" and raw.sheet == "Submission"
    [parent] = native(demo, "M42-r2", knowledge).context.selection_sources
    assert parent.scope == "HISTORICAL_REFERENCE"
    assert parent.document.business_revision == "CALL-D1"
    assert parent.parent_order == "M42-r1" and parent.parent_knowledge == "MICA-K1"
    assert [r.config_revision_id for r in parent.rows] == ["SEND.1", "PULSE.1"]


def mutate_native(folder, tmp_path, name, role, transform):
    import shutil

    from openpyxl import load_workbook

    inventory = json.loads((folder / "manifest.json").read_bytes())
    source = folder / "orders" / name
    target = tmp_path / "orders" / name
    shutil.copytree(source, target)
    path = target / (role + ".xlsx")
    item = next(e for e in inventory["files"] if e["path"] == path.relative_to(tmp_path).as_posix())
    workbook = load_workbook(path)
    transform(workbook.active, item)
    workbook.save(path)
    workbook.close()
    item["sha256"] = sha256(path.read_bytes()).hexdigest()
    (tmp_path / "manifest.json").write_text(json.dumps(inventory), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "defect", ["bytes", "revision", "title", "path", "role", "extra", "duplicate"]
)
def test_native_inventory_fails_closed(demo, tmp_path, knowledge, defect):
    def change(sheet, item):
        if defect == "revision":
            item["business_revision"] = "NEXT"
        if defect == "title":
            sheet["A1"] = "OTHER  ·  logic"
        if defect == "path":
            item["path"] = "orders/M32-r1/../logic.xlsx"
        if defect == "role":
            item["role"] = "submission"

    path = mutate_native(demo, tmp_path, "M32-r1", "logic", change)
    if defect == "bytes":
        path.write_bytes(b"changed")
    if defect == "extra":
        (path.parent / "new.xlsx").write_bytes(b"unmapped")
    if defect == "duplicate":
        manifest = tmp_path / "manifest.json"
        inventory = json.loads(manifest.read_bytes())
        inventory["files"].append(
            next(e for e in inventory["files"] if e["path"].endswith("M32-r1/logic.xlsx"))
        )
        manifest.write_text(json.dumps(inventory))
    with pytest.raises(ValueError):
        native(tmp_path, "M32-r1", knowledge)


def test_native_unknown_suffix_and_current_disagreement_are_blocking(demo, tmp_path, knowledge):
    def extra(sheet, item):
        sheet["B4"] = sheet["B4"].value + " Also set something else."

    mutate_native(demo, tmp_path / "one", "E01", "logic", extra)
    unresolved = native(tmp_path / "one", "E01", knowledge)
    assert [u.code for u in unresolved.residual_demands] == ["UNPARSED_REQUIREMENT"]
    assert not unresolved.requirements

    def conflict(sheet, item):
        sheet["B5"] = "latching"

    mutate_native(demo, tmp_path / "two", "M32-r1", "switches", conflict)
    order = native(tmp_path / "two", "M32-r1", knowledge)
    [mechanism] = [f for f in order.facts if f.property == "mechanism"]
    assert mechanism.value_state == "CONFLICT" and len(mechanism.assertion_ids) == 2
    assert "SOURCE_CONFLICT" in {i.code for i in order.issues}


def test_native_joint_trace_needs_the_actual_interface(demo, tmp_path, knowledge):
    from busconfig.validation.composition import verify_composition

    [template] = knowledge.contents.compositions
    pair = {"F-CALL": "SEND.1", "F-LAMP": "PULSE.1"}
    order = native(demo, "M40-r1", knowledge)
    result = verify_composition(template, pair, order, knowledge)
    assert result.behavior.outcome == "PASS", result.remaining_unknowns
    [wire] = [f for f in order.facts if f.property == "call_interface"]
    assert set(wire.assertion_ids) <= set(result.behavior.evidence_ids)

    def changed(sheet, item):
        sheet["B4"] = "DIAL-A"

    mutate_native(demo, tmp_path, "M40-r1", "pins", changed)
    other = native(tmp_path, "M40-r1", knowledge)
    assert verify_composition(template, pair, other, knowledge).behavior.outcome == "UNKNOWN"


def test_tampered_derived_value_fails_span_replay(demo, knowledge):
    from busconfig.orders.replay import replay_issue

    order = native(demo, "E01", knowledge)
    altered = order.model_copy(
        update={
            "facts": tuple(
                f.model_copy(update={"value": "DIAL-B"}) if f.property == "binding" else f
                for f in order.facts
            ),
            "assertions": tuple(
                a.model_copy(update={"value": "DIAL-B"}) if a.property == "binding" else a
                for a in order.assertions
            ),
        }
    )
    assert replay_issue(altered).code == "SOURCE_REPLAY_MISMATCH"


def test_wheel_layouts_match_the_reviewed_native_profiles():
    from busconfig.ingest.xlsx_parser import load_layout_profile
    from busconfig.orders.native import mica_layout

    for role in ("logic", "pins", "switches", "trim"):
        assert mica_layout(role) == load_layout_profile(Path(f"config/layouts/mica-{role}-v1.yaml"))


def test_projected_clause_contributes_each_distinct_property_once(demo, knowledge):
    from busconfig.retrieval.candidates import discover_candidates

    trace = discover_candidates(
        native(demo, "E01", knowledge), knowledge, policy="row", row_limit=13
    )
    [match] = [h for q in trace.queries for h in q.hits if h.config_revision_id == "LEVEL-A.1"]
    assert {c.attribute for c in match.contributions} >= {"mechanism", "binding", "sequence"}
    assert trace.scores["LEVEL-A.1"] == 2
    trace = discover_candidates(
        native(demo, "M36-r1", knowledge), knowledge, policy="row", row_limit=13
    )
    assert (trace.scores["GLINT.1"], trace.scores["SHADE.1"]) == (2, 0)


def test_separate_complete_schedule_and_disputed_current_tables(demo, knowledge):
    complete = native(demo, "complete", knowledge)
    states = {a.function_id: a.demand_state for a in complete.root_demands}
    assert states.pop("F-LEVEL") == "REQUIRED"
    assert len(states) == 4 and set(states.values()) == {"NOT_REQUIRED"}
    assert not complete.issues
    conflict = native(demo, "E19", knowledge)
    [f] = [f for f in conflict.facts if f.property == "binding"]
    assert f.value_state == "CONFLICT"
    assert {a.value for a in conflict.assertions if a.assertion_id in f.assertion_ids} == {
        "DIAL-A",
        "DIAL-B",
    }
    assert {i.code for i in conflict.issues} == {"SOURCE_CONFLICT"}


@pytest.mark.parametrize("label", ["F-NEW", "Weather lamp", None, "F-LEVEL"])
def test_orphan_fit_cannot_disappear_from_a_complete_order(demo, knowledge, tmp_path, label):
    from busconfig.pipeline import run_pipeline

    def append(sheet, _item):
        sheet.append((label, True, None, "trim desk"))

    mutate_native(demo, tmp_path, "complete", "trim", append)
    order = native(tmp_path, "complete", knowledge)
    draft = run_pipeline(order, knowledge)
    assert not draft.validation.approval_eligible
    block = next(
        b for b in order.source_blocks if b.locator.sheet == "trim" and b.locator.cells == ("B8",)
    )
    clause = next(c for c in order.clauses if c.source_span.block_id == block.block_id)
    assert any(r.clause_id == clause.clause_id for r in order.residual_demands)
    assert any(
        i.code in ("UNMAPPED_REQUIREMENT", "CATALOG_UNKNOWN_REQUIREMENT")
        and block.block_id in i.evidence_ids
        for i in draft.validation.issues
    )


@pytest.mark.parametrize("role,grouped", [("trim", False), ("trim", True), ("logic", False)])
def test_hidden_demand_or_exclusion_cannot_pass_approval(demo, knowledge, tmp_path, role, grouped):
    from busconfig.pipeline import run_pipeline

    def change(sheet, item):
        if grouped:
            sheet.column_dimensions.group("B", "D", hidden=True)
        else:
            sheet.column_dimensions["B"].hidden = True

    mutate_native(demo, tmp_path, "complete", role, change)
    order = native(tmp_path, "complete", knowledge)
    report = run_pipeline(order, knowledge).validation
    assert not report.approval_eligible and "PARSE_INCOMPLETE" in {i.code for i in report.issues}
    assert all(a.demand_state != "NOT_REQUIRED" for a in order.root_demands)


def test_current_connection_conflicts_with_signed_exclusion(demo, knowledge, tmp_path):
    import shutil

    from openpyxl import load_workbook

    from busconfig.pipeline import run_pipeline

    src = demo / "orders" / "complete"
    dst = tmp_path / "orders" / "complete"
    shutil.copytree(src, dst)
    inventory = json.loads((demo / "manifest.json").read_bytes())
    entry = next(e for e in inventory["files"] if e["path"] == "orders/M36-r1/pins.xlsx")
    example = next(e for e in inventory["files"] if e["path"] == "orders/complete/trim.xlsx")
    revision = example["business_revision"]
    book = load_workbook(demo / entry["path"])
    book.active["A1"] = f"{revision}  ·  pins"
    book.save(dst / "pins.xlsx")
    book.close()
    replacement = {
        **entry,
        "path": "orders/complete/pins.xlsx",
        "business_revision": revision,
        "sha256": sha256((dst / "pins.xlsx").read_bytes()).hexdigest(),
    }
    inventory["files"].append(replacement)
    (tmp_path / "manifest.json").write_text(json.dumps(inventory))
    result = run_pipeline(native(tmp_path, "complete", knowledge), knowledge)
    beacon = next(a for a in result.plan.assessments if a.function_id == "F-BEACON")
    assert beacon.demand_state == "UNDETERMINED"
    assert not result.validation.approval_eligible
    assert any(
        i.resolution_target == "F-BEACON" and i.code == "SOURCE_CONFLICT" and i.evidence_ids
        for i in result.validation.issues
    )


@pytest.mark.parametrize("folder", ["complete", "M38-r1", "M42-r2"])
def test_approved_profile_reloads_submission_and_historical_evidence(demo, knowledge, folder):
    from busconfig.domain.serialization import canonical_json
    from busconfig.orders.linker import replay_linked_order
    from busconfig.orders.mica import reviewed_aliases

    order = native(demo, folder, knowledge)
    assert replay_linked_order(canonical_json(order), reviewed_aliases()) == order
