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
