"""Single-factor controls on the native Mica development inputs."""

import json
from hashlib import sha256
from shutil import copyfile, copytree

import pytest

from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
from busconfig.orders.native import load_native_order
from busconfig.pipeline import run_pipeline
from evals.runners.freeze import KNOWLEDGE
from synthetic.renderers.ablations import render_ablation


@pytest.fixture(scope="module")
def source(native_bundle, tmp_path_factory):
    # Same six native files as the development freeze, without loading any answers.
    folder = tmp_path_factory.mktemp("knowledge")
    for name in KNOWLEDGE:
        copyfile(native_bundle / "knowledge" / name, folder / name)
    return folder


def _files(folder):
    return {path.name: path.read_bytes() for path in folder.iterdir()}


def _compile(folder):
    inputs = KnowledgeInputs.model_validate_json((folder / "knowledge-inputs.json").read_bytes())
    return compile_knowledge(inputs, directory=folder).validated_snapshot()


@pytest.fixture(scope="module")
def variants(source, tmp_path_factory):
    folder = tmp_path_factory.mktemp("ablations")
    before = _files(source)
    result = {"base": _compile(source)}
    for factor in ("attributes", "rules"):
        render_ablation(source, folder / factor, factor)
        assert _files(source) == before
        result[factor] = _compile(folder / factor)
    assert len({item.snapshot_id for item in result.values()}) == 3
    return result


@pytest.mark.parametrize("factor,role", [("attributes", "attributes"), ("rules", "experience")])
def test_only_one_workbook_and_its_receipt_change(source, variants, factor, role, tmp_path):
    original = _files(source)
    replay = copytree(source, tmp_path / "relocated")
    output = tmp_path / "control"
    render_ablation(replay, output, factor)
    files = _files(output)
    render_ablation(source, tmp_path / "second", factor)
    assert _files(tmp_path / "second") == files
    assert _files(replay) == original
    assert set(files) == set(original)
    manifest = "knowledge-inputs.json"
    data = json.loads(original[manifest])
    receipt = data[role]
    book = receipt["original_path"]
    assert {name for name in files if files[name] != original[name]} == {manifest, book}
    receipt["business_revision"] = f"MICA-ENGINEERING-R1-NO-{factor.upper()}"
    receipt["byte_hash"] = "sha256:" + sha256(files[book]).hexdigest()
    assert json.loads(files[manifest]) == data
    assert _compile(output) == variants[factor]


def test_controls_retain_engineering_and_display_fields(variants):
    base, attributes, rules = (variants[k].contents for k in ("base", "attributes", "rules"))
    assert attributes.rules == base.rules
    assert attributes.attributes.definitions == base.attributes.definitions
    assert len(base.attributes.assertions) == 30
    display = tuple(
        a for a in base.attributes.assertions if a.attribute_code in {"emit_delay_ms", "output"}
    )
    assert len(display) == 3 and attributes.attributes.assertions == display
    assert rules.attributes == base.attributes
    assert rules.rules.fact_paths == base.rules.fact_paths == {"count_once": "BOOLEAN"}
    assert variants["base"].rule_revision_ids == ("FOLLOW.1",)
    [note] = rules.rules.rules
    assert note.rule_revision_id != "FOLLOW.1"
    assert note.action.type == "INFORMATIONAL" and note.condition is None
    for contents in (attributes, rules):
        assert contents.library == base.library
        assert contents.profile == base.profile
        assert contents.inputs.engineering == base.inputs.engineering
        assert contents.compositions == base.compositions


@pytest.mark.parametrize("case", ["complete", "M41-r1"])
def test_development_decisions_change_only_on_the_relevant_control(native_bundle, variants, case):
    drafts = {}
    for key, snapshot in variants.items():
        order = load_native_order(native_bundle / "orders" / case, snapshot)
        drafts[key] = run_pipeline(order, snapshot)
    base, attributes, rules = (drafts[key] for key in ("base", "attributes", "rules"))
    assert base.order == attributes.order == rules.order
    assert "UNKNOWN_REQUIRED_FIELD" in {i.code for i in attributes.validation.issues}
    assert not attributes.plan.selections and not attributes.validation.approval_eligible
    if case == "complete":
        assert base.plan.selections == rules.plan.selections == {"F-LEVEL": "LEVEL-A.1"}
        assert base.validation.approval_eligible and rules.validation.approval_eligible
    else:
        assert base.plan.selections == {"F-CALL": "STORE.1", "F-LAMP": "DC.1"}
        assert any("DEPENDENCY_CONFLICT" in b.reasons for b in base.plan.rejected_branches)
        assert rules.plan.selections == {"F-LAMP": "DC.1"}
        assert "AMBIGUOUS_CHOICE" in {i.code for i in rules.validation.issues}
        assert not rules.plan.rejected_branches and not rules.validation.approval_eligible


def test_reject_unknown_factor_existing_output_and_nested_output(source, tmp_path):
    output = tmp_path / "existing"
    output.mkdir()
    with pytest.raises(FileExistsError):
        render_ablation(source, output, "attributes")
    assert not list(output.iterdir())
    with pytest.raises(ValueError):
        render_ablation(source, tmp_path / "invalid", "combined")
    assert not (tmp_path / "invalid").exists()
    before = _files(source)
    with pytest.raises(ValueError):
        render_ablation(source, source / "nested", "rules")
    assert _files(source) == before


@pytest.mark.parametrize("name", [*KNOWLEDGE, "extra.xlsx"])
def test_reject_source_drift_without_leaving_output(source, tmp_path, name):
    altered = copytree(source, tmp_path / "changed")
    (altered / name).write_bytes(b"changed")
    output = tmp_path / "control"
    with pytest.raises(ValueError):
        render_ablation(altered, output, "rules")
    assert not output.exists()


def test_reject_chained_ablation_and_linked_inputs(source, tmp_path):
    altered = tmp_path / "attributes"
    render_ablation(source, altered, "attributes")
    output = tmp_path / "combined"
    with pytest.raises(ValueError, match="SOURCE_HASH_MISMATCH"):
        render_ablation(altered, output, "rules")
    assert not output.exists()
    linked = tmp_path / "linked"
    linked.mkdir()
    for path in source.iterdir():
        (linked / path.name).symlink_to(path)
    with pytest.raises(ValueError):
        render_ablation(linked, output, "rules")
    assert not output.exists()


def test_resolved_output_path_cannot_create_intermediate_folders_in_source(source, tmp_path):
    original = copytree(source, tmp_path / "base")
    output = original / "temporary" / ".." / ".." / "variant"
    render_ablation(original, output, "rules")
    assert _files(original) == _files(source)
    assert set(_files(tmp_path / "variant")) == set(KNOWLEDGE)
