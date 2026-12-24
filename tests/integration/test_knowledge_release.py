"""Exercise the local release boundary with native fictional sources and pinned disk replay."""

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from openpyxl import load_workbook

from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.knowledge import snapshots
from busconfig.knowledge.command import compile_command

ROOT = Path(__file__).resolve().parents[2]
ANCHORS = ROOT / "tests/fixtures/anchors/knowledge"


def digest(path):
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture
def bundle(tmp_path):
    return shutil.copytree(ANCHORS, tmp_path / "input")


def _save_library(bundle, manifest, doc):
    path = bundle / manifest["library"]["original_path"]
    doc.save(path)
    manifest["library"]["byte_hash"] = digest(path)
    attrs = bundle / manifest["attributes"]["original_path"]
    book = load_workbook(attrs)
    sheet = book["ConfigAttributes"]
    col = next(c.column for c in sheet[1] if c.value == "document_hash")
    for row in range(2, sheet.max_row + 1):
        sheet.cell(row, col).value = digest(path)
    book.save(attrs)
    book.close()
    manifest["attributes"]["byte_hash"] = digest(attrs)
    save(bundle / "knowledge-inputs.json", manifest)


@pytest.mark.parametrize("duplicate", ["pPr", "pStyle"])
@pytest.mark.parametrize("normal_first", [True, False])
def test_competing_paragraph_styles_block_release_in_either_order(bundle, duplicate, normal_first):
    manifest = read(bundle / "knowledge-inputs.json")
    doc = Document(bundle / manifest["library"]["original_path"])
    paragraph = next(p for p in doc.paragraphs if p.text == "LEVEL-A.1")
    properties = paragraph._p.get_or_add_pPr()
    heading = properties.find(qn("w:pStyle"))
    assert heading.get(qn("w:val")) == "Heading2"
    normal = OxmlElement("w:pStyle")
    normal.set(qn("w:val"), "Normal")
    if duplicate == "pPr":
        original = properties
        extra = OxmlElement("w:pPr")
        extra.append(normal)
    else:
        original, extra = heading, normal
    if normal_first:
        original.addprevious(extra)
    else:
        original.addnext(extra)
    _save_library(bundle, manifest, doc)

    inputs = snapshots.KnowledgeInputs.model_validate_json(
        (bundle / "knowledge-inputs.json").read_bytes()
    )
    result = snapshots.compile_knowledge(inputs, directory=bundle)
    library = result.draft_snapshot.contents.library
    with pytest.raises(ValueError, match="KNOWLEDGE_PUBLICATION_BLOCKED"):
        result.validated_snapshot()
    assert not library.completeness.complete
    block = next(b for b in library.source_blocks if b.raw_text == "LEVEL-A.1")
    assert block.effective_status == "UNRESOLVED"
    assert any(
        issue.severity == "BLOCKING"
        and issue.scope == inputs.library.document_id
        and issue.evidence_ids == (block.block_id,)
        and issue.resolution_target == block.locator.xml_path
        and duplicate in issue.message
        for issue in result.issues
    )
    assert not result.draft_snapshot.config_revisions


def test_snapshot_hash_covers_the_complete_exported_payload(release):
    record = json.loads(canonical_json(release))
    pin = record.pop("snapshot_id")
    assert pin == canonical_hash(record)
    record["contents"]["inputs"]["release_membership"]["source_ref"] += " (changed)"
    with pytest.raises(ValueError, match="KNOWLEDGE_SNAPSHOT_HASH_MISMATCH"):
        snapshots.CompiledKnowledgeSnapshot.model_validate_json(
            canonical_json({"snapshot_id": pin, **record})
        )


def _recorded_problem(path):
    snapshot = snapshots.CompiledKnowledgeSnapshot.model_validate_json(path.read_bytes())
    return snapshots.SnapshotCompilation(
        draft_snapshot=snapshot, issues=snapshot.contents.issues
    ).recorded_problem()


def _repin(path, data):
    data.pop("snapshot_id")
    data["snapshot_id"] = canonical_hash(data)
    path.write_bytes(canonical_json(data) + b"\n")
    path.with_suffix(".sha256").write_text(f"{digest(path)[7:]}  snapshot.json\n")
    assert snapshots.CompiledKnowledgeSnapshot.model_validate_json(path.read_bytes())
    return data["snapshot_id"]


def _recorded_v2_problem(path):
    data = read(path)
    data["contents"]["compiler_version"] = "knowledge-v2"
    _repin(path, data)
    return _recorded_problem(path)


def test_unchanged_v2_knowledge_requires_native_recompilation(bundle, tmp_path, monkeypatch):
    from busconfig.persistence import catalog
    from busconfig.persistence.records import Conflict

    # Recreate a release for which the serialized Word blocks are identical.
    # They cannot establish whether a second paragraph style was discarded.
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 0
    path = out / "snapshot.json"
    current = read(path)
    old = read(path)
    old["contents"]["compiler_version"] = "knowledge-v2"
    pin = _repin(path, old)
    # The exact release checked into docs/examples/mica-knowledge at 7497b8f.
    assert pin == "sha256:aee46323567681d062a860dff5686fe4f05e731adf41eb1dc7b8f90960ec764a"
    stored = canonical_json(old)
    monkeypatch.setattr(catalog, "read_bytes", lambda c, k: stored)
    prior = catalog.read_recorded(None, pin)
    assert prior.problem == "KNOWLEDGE_REVIEW_REQUIRED"
    assert canonical_json(prior.snapshot) == stored
    with pytest.raises(Conflict, match="KNOWLEDGE_REVIEW_REQUIRED"):
        catalog.read_snapshot(None, pin)
    with pytest.raises(ValueError, match="KNOWLEDGE_PUBLICATION_BLOCKED"):
        catalog.checked(prior.snapshot)
    with pytest.raises(ValueError, match="KNOWLEDGE_PUBLICATION_BLOCKED"):
        snapshots.load_published_snapshot(path, expected_snapshot_id=pin)
    assert current["contents"]["compiler_version"] == "knowledge-v3"
    assert current["snapshot_id"] != pin
    assert current["contents"]["library"] == old["contents"]["library"]


def test_undeclared_compiler_cannot_inherit_current_publication_authority(release):
    record = json.loads(canonical_json(release))
    del record["contents"]["compiler_version"]
    with pytest.raises(ValueError, match="compiler_version"):
        snapshots.CompiledKnowledgeSnapshot.model_validate_json(canonical_json(record))


def _track(paragraph, kind, text):
    wrapper = OxmlElement(f"w:{kind}")
    wrapper.set(qn("w:id"), "50" if kind == "ins" else "51")
    run = paragraph.add_run(text)._r
    if kind == "del":
        run.find(qn("w:t")).tag = qn("w:delText")
    wrapper.append(run)
    paragraph._p.append(wrapper)


def _change_reset_field(bundle, mode):
    manifest = read(bundle / "knowledge-inputs.json")
    doc = Document(bundle / manifest["library"]["original_path"])
    table = doc.tables[4]
    original = table.rows[3].cells
    assert [c.text for c in original] == ["resets_on_clear", "False"]
    if mode == "split-value":
        original[1].text = "Fa"
        _track(original[1].paragraphs[0], "ins", "lse")
    elif mode == "unique":
        original[0].text = "resets_"
        _track(original[0].paragraphs[0], "ins", "on_clear")
    else:
        label, value = table.add_row().cells
        value.text = "True"
        p = label.paragraphs[0]
        if mode == "deleted":
            _track(p, "del", "resets_on_clear")
        elif mode == "longer":
            p.add_run("resets_on_clear")
            _track(p, "ins", "_aux")
        elif mode == "separate":
            p.add_run("resets_")
            _track(label.add_paragraph(), "ins", "on_clear")
        else:
            p.add_run("resets_")
            if mode in ("delete", "replace"):
                _track(p, "del", "old")
            if mode in ("insert", "replace", "other"):
                _track(p, "ins", "on_click" if mode == "other" else "on_clear")
            else:
                p.add_run("on_clear")
    _save_library(bundle, manifest, doc)


@pytest.mark.parametrize("mode", ["plain", "insert", "delete", "replace", "split-value"])
def test_final_field_conflict_or_split_value_blocks_release(bundle, tmp_path, mode):
    _change_reset_field(bundle, mode)
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 2
    assert "BODY_SOURCE_UNRESOLVED" in {i["code"] for i in read(out / "issues.json")}
    assert not (out / "snapshot.json").exists()


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("unique", "resets_on_clear\nFalse"),
        ("longer", "resets_on_clear_aux\nTrue"),
        ("separate", "resets_\non_clear\nTrue"),
        ("deleted", "lilac\nTrue"),
    ],
)
def test_final_field_uses_only_current_runs_in_one_paragraph(bundle, tmp_path, mode, expected):
    _change_reset_field(bundle, mode)
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 0
    path = out / "snapshot.json"
    snap = snapshots.load_published_snapshot(path, expected_snapshot_id=read(path)["snapshot_id"])
    unit = next(c for c in snap.config_revisions if c.config_revision_id == "GLINT.1")
    assert expected in unit.behavior
    assert _recorded_problem(path) is None
    assert unit.attributes["configuration/resets_on_clear"].value is False
    runs = [b for b in snap.contents.library.source_blocks if b.formatting.get("paragraph_path")]
    assert runs
    for block in runs:
        assert (block.block_id in unit.source_block_ids) == (block.effective_status == "CURRENT")
    # The later v2 policy already supported a label split across current runs.
    assert _recorded_v2_problem(path) == "KNOWLEDGE_REVIEW_REQUIRED"


def test_disk_replay_detects_duplicate_final_field_in_revision_runs(bundle, tmp_path):
    _change_reset_field(bundle, "other")
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 0
    path = out / "snapshot.json"
    data = read(path)
    # A previously accepted snapshot with equal-length conflicting final text,
    # consistent value citation, current body projection, checksum and content pin.
    blocks = data["contents"]["library"]["source_blocks"]
    next(b for b in blocks if b["raw_text"] == "on_click")["raw_text"] = "on_clear"
    unit = next(c for c in data["config_revisions"] if c["config_revision_id"] == "GLINT.1")
    assert "resets_on_click\nTrue" in unit["behavior"]
    unit["behavior"] = unit["behavior"].replace("on_click", "on_clear")
    pin = _repin(path, data)
    with pytest.raises(ValueError, match="Expected one exact scoped library field"):
        snapshots.load_published_snapshot(path, expected_snapshot_id=pin)
    with pytest.raises(ValueError, match="Expected one exact scoped library field"):
        _recorded_problem(path)
    assert _recorded_v2_problem(path) == "KNOWLEDGE_REVIEW_REQUIRED"


@pytest.mark.parametrize("change", ["missing", "elsewhere"])
def test_disk_replay_checks_final_field_paragraph_against_locator(bundle, tmp_path, change):
    _change_reset_field(bundle, "other")
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 0
    path = out / "snapshot.json"
    data = read(path)
    blocks = data["contents"]["library"]["source_blocks"]
    formatting = next(b for b in blocks if b["raw_text"] == "on_click")["formatting"]
    if change == "missing":
        formatting.pop("paragraph_path")
    else:
        formatting["paragraph_path"] += "/w:ins[1]"
    unit = next(c for c in data["config_revisions"] if c["config_revision_id"] == "GLINT.1")
    unit["behavior"] = unit["behavior"].replace("resets_on_click", "resets_\non_click")
    pin = _repin(path, data)
    with pytest.raises(ValueError, match="paragraph"):
        snapshots.load_published_snapshot(path, expected_snapshot_id=pin)
    with pytest.raises(ValueError, match="paragraph"):
        _recorded_problem(path)
    with pytest.raises(ValueError, match="paragraph"):
        _recorded_v2_problem(path)


def _declare_wake_step(native_bundle, tmp_path, kind, role):
    bundle = shutil.copytree(native_bundle / "knowledge", tmp_path / "input")
    manifest = read(bundle / "knowledge-inputs.json")
    attrs = bundle / manifest["attributes"]["original_path"]
    book = load_workbook(attrs)
    sheet = book["AttributeDefinitions"]
    # Engineering supplies the claim. The workbook only defines the field.
    assert all(row[2] != "awake_step" for row in book["ConfigAttributes"].values)
    definition = {
        "attribute_code": "awake_step",
        "value_type": kind,
        "unit": None,
        "domain": None,
        "applicability_predicate": "always",
        "comparison_operator": "EQ",
        "decision_role": role,
        "order_evidence_hints": "Level wake input",
        "definition_evidence": "Reviewed step",
        "missing_policy": "UNKNOWN",
        "schema_version": "1.0",
    }
    sheet.append([definition[c.value] for c in sheet[1]])
    book.save(attrs)
    book.close()
    manifest["attributes"]["byte_hash"] = digest(attrs)
    save(bundle / "knowledge-inputs.json", manifest)
    return bundle


@pytest.mark.parametrize(
    "kind,role",
    [
        ("BOOLEAN", "PREFERENCE"),
        ("BOOLEAN", "DISPLAY_ONLY"),
        ("STRING_ID", "REQUIRED_CONDITION"),
    ],
)
def test_engineering_claim_checks_global_definition_before_release(
    native_bundle, tmp_path, kind, role
):
    bundle = _declare_wake_step(native_bundle, tmp_path, kind, role)
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 2
    [issue] = read(out / "issues.json")
    assert issue["code"] == "ENGINEERING_REVIEW_INVALID"
    assert "awake_step" in issue["message"]
    assert "LEVEL-A.1" in issue["message"]
    assert read(out / "draft.json")["contents"]["issues"] == [issue]
    assert not (out / "snapshot.json").exists()


def test_compatible_engineering_claim_reaches_retrieval_and_rechecks_on_reload(
    native_bundle, tmp_path
):
    from busconfig.orders.native import load_native_order
    from busconfig.pipeline import run_pipeline

    bundle = _declare_wake_step(native_bundle, tmp_path, "BOOLEAN", "REQUIRED_CONDITION")
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 0
    path = out / "snapshot.json"
    data = read(path)
    snap = snapshots.load_published_snapshot(path, expected_snapshot_id=data["snapshot_id"])
    order = load_native_order(native_bundle / "orders" / "E01", snap)
    draft = run_pipeline(order, snap)
    draft.check_binding()
    assert draft.plan.selections == {"F-LEVEL": "LEVEL-A.1"}

    definitions = data["contents"]["attributes"]["definitions"]
    field = next(d for d in definitions if d["attribute_code"] == "awake_step")
    field["decision_role"] = "PREFERENCE"
    pin = _repin(path, data)
    with pytest.raises(ValueError, match="awake_step"):
        snapshots.load_published_snapshot(path, expected_snapshot_id=pin)
    with pytest.raises(ValueError, match="awake_step"):
        _recorded_problem(path)
    assert _recorded_v2_problem(path) == "KNOWLEDGE_REVIEW_REQUIRED"


def test_render_then_compile_and_replay_in_fresh_directory(tmp_path):
    subprocess.run(
        [
            sys.executable,
            "-m",
            "synthetic.renderers.fixtures",
            "--suite",
            "anchors",
            "--output",
            tmp_path / "runtime/anchors",
        ],
        cwd=ROOT,
        check=True,
    )
    command = [
        sys.executable,
        "-m",
        "busconfig.cli",
        "knowledge",
        "compile",
        "--input",
        "runtime/anchors/knowledge",
        "--output",
    ]
    subprocess.run([*command, "runtime/knowledge"], cwd=tmp_path, check=True)
    draft = tmp_path / "runtime/knowledge"
    assert read(draft / "issues.json") == []
    assert not (draft / "snapshot.json").exists()
    subprocess.run([*command, "release", "--publish"], cwd=tmp_path, check=True)
    release = tmp_path / "release/snapshot.json"
    example = ROOT / "docs/examples/mica-knowledge/snapshot.json"
    assert release.read_bytes() == example.read_bytes() == (draft / "draft.json").read_bytes()
    assert snapshots.load_published_snapshot(
        release, expected_snapshot_id=read(example)["snapshot_id"]
    )


def test_release_preserves_inline_paragraphs_lifecycle_and_empty_families(bundle, tmp_path):
    manifest_path = bundle / "knowledge-inputs.json"
    manifest = read(manifest_path)
    layout_path = bundle / "library-layout.json"
    profile = read(layout_path)
    configs = {
        c["config_revision_id"]: c
        for f in profile["functions"].values()
        for c in f["configurations"].values()
    }
    configs["STORE.1"]["lifecycle"] = "WITHDRAWN"
    configs["INK.1"]["lifecycle"] = "historical"
    members = manifest["release_membership"]["eligible_revisions"]
    members.pop("STORE.1")
    members.pop("SHADE.1")
    members["INK.1"] = "historical"
    label = "Unimplemented synthetic function"
    profile["functions"][label] = {"function_id": "F-EMPTY", "configurations": {}}
    save(layout_path, profile)
    manifest["layout_profile_hash"] = digest(layout_path)
    path = bundle / manifest["library"]["original_path"]
    doc = Document(path)
    doc.add_heading(label, level=profile["function_level"])
    # A tracked insertion separates one final-text number into two native runs.
    following = next(p for p in doc.paragraphs if p.text == "INK.2")
    p = following.insert_paragraph_before("Reset at 1")
    inserted = OxmlElement("w:ins")
    inserted.set(qn("w:id"), "20")
    inserted.append(p.add_run("0")._r)
    p._p.append(inserted)
    p.add_run(" ms")
    _save_library(bundle, manifest, doc)
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 0
    result = snapshots.load_published_snapshot(
        out / "snapshot.json", expected_snapshot_id=read(out / "draft.json")["snapshot_id"]
    )
    assert "F-EMPTY" in result.function_ids and "F-EMPTY" in result.contents.rules.function_ids
    choices = {c.config_revision_id: c for c in result.config_revisions}
    assert "F-EMPTY" not in {c.function_id for c in choices.values()}
    assert "STORE.1" not in choices and "STORE.1" not in result.contents.rules.config_owners
    excluded = [
        f for f in result.contents.attributes.assertions if f.config_revision_id == "SHADE.1"
    ]
    assert excluded and all(
        canonical_hash(f) not in result.attribute_revision_ids for f in excluded
    )
    assert choices["INK.1"].lifecycle == "historical"
    assert "Reset at 10 ms" in choices["INK.1"].behavior.splitlines()
    runs = [b for b in result.contents.library.source_blocks if b.formatting.get("paragraph_path")]
    assert [b.raw_text for b in runs] == ["Reset at 1", "0", " ms"]
    assert all(b.block_id in choices["INK.1"].source_block_ids for b in runs)
    for name, lifecycle in (("withdrawn", "WITHDRAWN"), ("stale", None)):
        members["STORE.1"] = lifecycle
        save(manifest_path, manifest)
        blocked = tmp_path / name
        assert compile_command(bundle, blocked, publish=True) == 2
        assert "LIBRARY_INVALID" in {i["code"] for i in read(blocked / "issues.json")}
        assert not (blocked / "snapshot.json").exists()


@pytest.mark.parametrize(
    "defect",
    [
        "rules",
        "attributes",
        "compositions",
        "functions",
        "behavior",
        "source_ids",
        "rule_locator",
        "attribute_locator",
        "attribute_evidence",
        "attribute_body",
        "candidate_value",
        "profile_owner",
        "unknown_participant",
    ],
)
def test_matching_hash_and_pin_still_require_consistent_projections(tmp_path, defect):
    data = read(ROOT / "docs/examples/mica-knowledge/snapshot.json")
    contents = data["contents"]
    if defect in {"rules", "attributes", "compositions"}:
        key = {
            "rules": "rule_revision_ids",
            "attributes": "attribute_revision_ids",
            "compositions": "composition_template_revision_ids",
        }[defect]
        data[key] = []
    elif defect == "functions":
        data["function_ids"].append("F-UNKNOWN")
    elif defect == "behavior":
        data["config_revisions"][0]["behavior"] = "Unrelated synthetic instruction"
    elif defect == "source_ids":
        data["config_revisions"][0]["source_block_ids"] = []
    elif defect == "rule_locator":
        from busconfig.domain.contracts import SourceDocument, XlsxLocator
        from busconfig.domain.invariants import source_block_id

        rule = contents["rules"]["rules"][0]
        rule["locator"]["sheet"] = "Unrelated"
        rule["source_block_id"] = source_block_id(
            SourceDocument.model_validate(contents["rules"]["source"]),
            XlsxLocator.model_validate_json(canonical_json(rule["locator"])),
        )
    elif defect == "attribute_locator":
        contents["attributes"]["assertions"][0]["sheet_locator"]["cells"] = ["B1"]
    elif defect == "attribute_evidence":
        contents["attributes"]["assertions"][0]["evidence_ids"] = ["unrelated"]
    elif defect == "attribute_body":
        contents["attributes"]["assertions"][0]["body_block"]["raw_text"] = "unrelated"
    elif defect == "candidate_value":
        facts = (f for c in data["config_revisions"] for f in c["attributes"].values())
        next(f for f in facts if f["value"] is False)["value"] = 0
    elif defect == "profile_owner":
        next(iter(contents["profile"]["functions"].values()))["function_id"] = "OTHER"
    else:
        template = contents["compositions"][0]
        contents["compositions"] = [json.loads(json.dumps(template).replace("F-CALL", "ABSENT"))]
    data.pop("snapshot_id")
    pin = canonical_hash(data)
    data["snapshot_id"] = pin
    path = tmp_path / "snapshot.json"
    path.write_bytes(canonical_json(data) + b"\n")
    path.with_suffix(".sha256").write_text(f"{digest(path)[7:]}  snapshot.json\n")
    assert (
        snapshots.CompiledKnowledgeSnapshot.model_validate_json(path.read_bytes()).snapshot_id
        == pin
    )
    with pytest.raises(ValueError):
        snapshots.load_published_snapshot(path, expected_snapshot_id=pin)
    with pytest.raises(ValueError):
        _recorded_problem(path)
    with pytest.raises(ValueError):
        _recorded_v2_problem(path)


def test_reader_and_writer_share_inclusive_snapshot_budget(bundle, tmp_path, monkeypatch):
    example = ROOT / "docs/examples/mica-knowledge/snapshot.json"
    length = example.stat().st_size
    monkeypatch.setattr(snapshots, "MAX_SNAPSHOT_BYTES", length)
    out = tmp_path / "exact"
    assert compile_command(bundle, out, publish=True) == 0
    path = out / "snapshot.json"
    pin = read(example)["snapshot_id"]
    assert path.stat().st_size == length
    assert snapshots.load_published_snapshot(path, expected_snapshot_id=pin)
    monkeypatch.setattr(snapshots, "MAX_SNAPSHOT_BYTES", length - 1)
    with pytest.raises(ValueError, match="FILE_LIMIT"):
        snapshots.load_published_snapshot(path, expected_snapshot_id=pin)
    for publish in (False, True):
        rejected = tmp_path / str(publish)
        assert compile_command(bundle, rejected, publish=publish) != 0
        assert not rejected.exists()


def _ink_lifecycles(profile, inputs, first, second):
    for function in profile["functions"].values():
        for row in function["configurations"].values():
            rid = row["config_revision_id"]
            if rid in ("INK.1", "INK.2"):
                row["lifecycle"] = first if rid == "INK.1" else second
                inputs["release_membership"]["eligible_revisions"][rid] = row["lifecycle"]


def test_duplicate_active_blocks_publication_before_membership_filtering(bundle, tmp_path):
    inputs = read(bundle / "knowledge-inputs.json")
    layout = bundle / "library-layout.json"
    profile = read(layout)
    _ink_lifecycles(profile, inputs, "active", " AcTiVe\t")
    save(layout, profile)
    inputs["layout_profile_hash"] = digest(layout)
    members = inputs["release_membership"]["eligible_revisions"]
    for folder in ("both", "only-one-reviewed"):
        save(bundle / "knowledge-inputs.json", inputs)
        out = tmp_path / folder
        assert compile_command(bundle, out, publish=True) == 2
        assert not (out / "snapshot.json").exists()
        issues = read(out / "issues.json")
        assert sum(i["code"] == "DUPLICATE_CONFIG_ID" for i in issues) == 2
        members.pop("INK.2", None)


def test_disk_replay_rechecks_active_status_from_all_catalog_entries(bundle, tmp_path):
    inputs = read(bundle / "knowledge-inputs.json")
    layout = bundle / "library-layout.json"
    profile = read(layout)
    _ink_lifecycles(profile, inputs, " Active ", "historical")
    save(layout, profile)
    inputs["layout_profile_hash"] = digest(layout)
    save(bundle / "knowledge-inputs.json", inputs)
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 0
    path = out / "snapshot.json"
    data = read(path)
    current = snapshots.load_published_snapshot(path, expected_snapshot_id=data["snapshot_id"])
    assert [c.lifecycle for c in current.config_revisions if c.configuration_id == "INK"] == [
        " Active ",
        "historical",
    ]

    # An older reader accepted padded active declarations with a clean parse report.
    contents = data["contents"]
    _ink_lifecycles(profile, contents["inputs"], " Active ", "active")
    save(layout, profile)
    contents["inputs"]["layout_profile_hash"] = digest(layout)
    _ink_lifecycles(contents["profile"], contents["inputs"], " Active ", "active")
    for rows in (contents["library"]["configurations"], data["config_revisions"]):
        next(c for c in rows if c["config_revision_id"] == "INK.2")["lifecycle"] = "active"
    _repin(path, data)
    with pytest.raises(ValueError, match="Multiple active"):
        snapshots.load_published_snapshot(path, expected_snapshot_id=data["snapshot_id"])


def test_manifest_without_membership_requires_review(bundle, tmp_path):
    path = bundle / "knowledge-inputs.json"
    manifest = read(path)
    del manifest["release_membership"]
    save(path, manifest)
    out = tmp_path / "old-manifest"
    assert compile_command(bundle, out, publish=True) == 2
    assert any("release_membership" in issue["message"] for issue in read(out / "issues.json"))
    assert not (out / "snapshot.json").exists()


def test_oversized_snapshot_read_is_bounded_before_decode(tmp_path, monkeypatch):
    from io import BytesIO

    class Oversized(BytesIO):
        def read(self, size=-1):
            assert size == 17
            return super().read(size)

    monkeypatch.setattr(snapshots, "MAX_SNAPSHOT_BYTES", 16)
    monkeypatch.setattr(Path, "open", lambda *args: Oversized(b"x" * 18))
    with pytest.raises(ValueError, match="FILE_LIMIT"):
        snapshots.load_published_snapshot(
            tmp_path / "oversized.json", expected_snapshot_id="unused"
        )


@pytest.mark.parametrize(
    ("mode", "start", "end", "conflict_day"),
    [
        ("window", "2025-01-01", "2025-01-02", "2025-01-01"),
        ("window", "2025-01-02", "2025-01-03", None),
        ("window", "2025-01-03", "2025-01-04", "2025-01-04"),
        ("number", "2025-01-01", None, "2025-01-01"),
    ],
)
def test_rule_contradiction_agrees_with_order_evaluation(
    bundle, tmp_path, mode, start, end, conflict_day
):
    from datetime import date

    from busconfig.domain.contracts import ResolvedFact, ValueState
    from busconfig.knowledge.rule_contracts import FactSet
    from busconfig.knowledge.rules import evaluate_rules

    mp = bundle / "knowledge-inputs.json"
    manifest = read(mp)
    path = bundle / manifest["experience"]["original_path"]
    wb = load_workbook(path)
    sheet = wb["Rules"]
    headers = [c.value for c in sheet[1]]
    records = {
        r[headers.index("rule_type")]: dict(zip(headers, r))
        for r in sheet.iter_rows(min_row=2, values_only=True)
    }
    sheet.delete_rows(2, sheet.max_row - 1)
    prop = "score" if mode == "number" else "options.assist"
    if mode == "number":
        manifest["fact_paths"][prop] = "NUMBER"
    for n, target in enumerate((None, "PULSE.1", "DC.1")):
        kind = "FORBID_CONFIG" if target else "REQUIRE_FUNCTION"
        action = {"function_id": "F-LAMP"}
        if target:
            action["config_revision_id"] = target
        operand = (1.0 if target else 1) if mode == "number" else True
        row = records[kind] | dict(
            rule_id=f"R{n}",
            rule_revision_id=f"R{n}.1",
            effective_from=start,
            effective_through=end,
            effect=json.dumps(action),
            condition=json.dumps({"op": "eq", "path": prop, "value": operand}),
            exceptions="[]",
        )
        sheet.append([row[h] for h in headers])
    if mode == "window":
        row = records["REQUIRE_DEPENDENCY"] | dict(
            exceptions='["R1.1"]', effective_from="2025-01-02", effective_through="2025-01-03"
        )
        sheet.append([row[h] for h in headers])
    wb.save(path)
    wb.close()
    manifest["experience"]["byte_hash"] = digest(path)
    save(mp, manifest)
    out = tmp_path / "result"
    assert compile_command(bundle, out, publish=True) == (2 if conflict_day else 0)
    snapshot = snapshots.CompiledKnowledgeSnapshot.model_validate_json(
        (out / "draft.json").read_bytes()
    )
    issues = [i for i in snapshot.contents.issues if i.code == "DEPENDENCY_CONFLICT"]
    assert bool(issues) == bool(conflict_day)
    if conflict_day:
        assert conflict_day in issues[0].message
    assert (out / "snapshot.json").exists() == (conflict_day is None)
    rules = snapshot.contents.rules
    scope = rules.rules[0].scope
    fact = ResolvedFact(
        fact_id="F",
        order_snapshot_id="S",
        subject_id=scope,
        property=prop,
        value_state=ValueState.KNOWN,
        value=1 if mode == "number" else True,
        assertion_ids=("A",),
        resolution_method="reviewed",
        review_state="CONFIRMED",
    )
    facts = FactSet(
        order_snapshot_id="S",
        scope=scope,
        as_of=date.fromisoformat(conflict_day or start),
        facts=(fact,),
    )
    result = evaluate_rules(facts, rules, {"F-CALL": "SEND.1"})
    assert any(i.code == "DEPENDENCY_CONFLICT" for i in result.issues) == bool(conflict_day)


@pytest.mark.parametrize(
    "defect, expected_rows",
    [
        ("revision-id", [2, 9]),
        ("revision", [2, 9]),
        ("overlap", [2, 9]),
        ("owner", [3]),
        ("type", [2]),
        ("unregistered", [2]),
        ("code-as-input", [2]),
        ("self-dependency", [4]),
        ("same-function-exclusion", [5]),
        ("alternative", [4]),
        ("exception", [4]),
    ],
)
def test_rule_set_failures_preserve_native_rows_and_cannot_choose_their_code(
    bundle, defect, expected_rows
):
    from busconfig.api.knowledge_issues import review_issue

    manifest = bundle / "knowledge-inputs.json"
    description = read(manifest)
    doc = description["experience"]
    path = bundle / doc["original_path"]
    book = load_workbook(path)
    rules = book["Rules"]
    if defect in ("revision-id", "revision", "overlap"):
        rules.append([cell.value for cell in rules[2]])
        if defect != "revision-id":
            rules["C9"] = "ASSIST.2"
        if defect == "overlap":
            rules["B9"] = "2"
    elif defect == "owner":
        rules["I3"] = json.dumps({"function_id": "F-CALL", "config_revision_id": "PULSE.1"})
    elif defect == "type":
        rules["H2"] = json.dumps({"op": "eq", "path": "options.assist", "value": "False"})
    elif defect in ("unregistered", "code-as-input"):
        keyword = "RULE_CARDINALITY_CONFLICT" if defect == "code-as-input" else "options.typo"
        rules["H2"] = json.dumps({"op": "eq", "path": keyword, "value": True})
    elif defect == "same-function-exclusion":
        rules["I5"] = json.dumps(
            {
                "left": {"function_id": "F-LAMP", "config_revision_id": "PULSE.1"},
                "right": {"function_id": "F-LAMP", "config_revision_id": "DC.1"},
            }
        )
    elif defect == "exception":
        rules["K4"] = '["Missing.1"]'
    else:
        action = json.loads(rules["I4"].value)
        if defect == "self-dependency":
            action["function_id"] = "F-CALL"
        action["allowed_configs"] = ["SEND.1"]
        rules["I4"] = json.dumps(action)
    book.save(path)
    book.close()
    doc["byte_hash"] = digest(path)
    save(manifest, description)
    inputs = snapshots.KnowledgeInputs.model_validate_json(manifest.read_bytes())
    compiled = snapshots.compile_knowledge(inputs, directory=bundle)
    assert compiled.draft_snapshot.contents.rules is None
    with pytest.raises(ValueError, match="KNOWLEDGE_PUBLICATION_BLOCKED"):
        compiled.validated_snapshot()
    diagnostics = [review_issue(i, inputs, set()) for i in compiled.issues]
    code = (
        "RULE_CARDINALITY_CONFLICT"
        if defect in ("self-dependency", "same-function-exclusion")
        else "RULE_INVALID"
    )
    assert {i["code"] for i in diagnostics} == {code}
    assert {i["resolution_target"] for i in diagnostics} == {f"Rules!{n}" for n in expected_rows}
    for item in diagnostics:
        assert item["document_id"] == doc["document_id"]
        assert item["evidence_ids"] == (doc["document_id"],)
        assert item["severity"] == "BLOCKING" and item["public_code"] == code
    if defect == "code-as-input":
        assert keyword not in str(diagnostics)


@pytest.mark.parametrize("role", ["compositions", "library"])
def test_bad_profile_cites_the_real_document_even_when_filename_looks_like_a_sheet(bundle, role):
    from busconfig.api.knowledge_issues import review_issue

    manifest = bundle / "knowledge-inputs.json"
    description = read(manifest)
    doc = description[role]
    name = doc["original_path"]
    doc["original_path"] = "Rules!" + name
    doc["layout_profile"] = "unregistered"
    (bundle / name).rename(bundle / doc["original_path"])
    save(manifest, description)
    inputs = snapshots.KnowledgeInputs.model_validate_json(manifest.read_bytes())
    compilation = snapshots.compile_knowledge(inputs, directory=bundle)
    issue = review_issue(compilation.issues[0], inputs, set())
    assert issue["resolution_target"] == doc["original_path"]
    assert issue["document_id"] == doc["document_id"]
