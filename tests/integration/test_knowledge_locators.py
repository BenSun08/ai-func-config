"""Published Word evidence must agree with its own native locators."""

import json
import shutil

import pytest
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from busconfig.domain.contracts import DocxLocator, ParseResult, SourceDocument
from busconfig.domain.invariants import source_block_id
from busconfig.domain.serialization import canonical_json
from busconfig.knowledge.command import compile_command
from busconfig.knowledge.compiler import import_attributes
from busconfig.knowledge.snapshots import load_published_snapshot
from tests.integration.test_knowledge_release import (
    ANCHORS,
    _change_reset_field,
    _repin,
    _save_library,
    read,
)


@pytest.fixture(scope="module")
def revised(tmp_path_factory):
    root = tmp_path_factory.mktemp("word-source")
    bundle = shutil.copytree(ANCHORS, root / "input")
    _change_reset_field(bundle, "other")
    manifest = read(bundle / "knowledge-inputs.json")
    doc = Document(bundle / manifest["library"]["original_path"])
    # An ordinary uncited field, a nested table and a whole inserted paragraph.
    table = doc.tables[4]
    field, value = table.add_row().cells
    field.text = "service_note"
    nested = value.add_table(rows=1, cols=2)
    nested.cell(0, 0).text = "schedule"
    nested.cell(0, 1).text = "annual"
    insertion = OxmlElement("w:ins")
    insertion.set(qn("w:id"), "71")
    note = value.add_paragraph("Inspect before use.")._p
    note.addnext(insertion)
    insertion.append(note)
    doc.add_heading("Service notes", level=8)
    doc.add_paragraph("Read the service entry.")
    _save_library(bundle, manifest, doc)
    out = root / "release"
    assert compile_command(bundle, out, publish=True) == 0
    path = out / "snapshot.json"
    return bundle, path


def _block(data, text):
    return next(b for b in data["contents"]["library"]["source_blocks"] if b["raw_text"] == text)


def _update_locator(data, block, **changes):
    block["locator"].update(changes)
    before = block["block_id"]
    after = source_block_id(
        SourceDocument.model_validate(data["contents"]["inputs"]["library"]),
        DocxLocator.model_validate_json(canonical_json(block["locator"])),
    )
    assert before != after
    # Keep both the ordered library body and the candidate projection consistent.
    encoded = json.dumps(data)
    assert encoded.count(before) == 3
    return json.loads(encoded.replace(before, after))


def _reject(path, data):
    original = data["snapshot_id"]
    pin = _repin(path, data)
    assert pin != original
    with pytest.raises(ValueError, match="PIN_MISMATCH"):
        load_published_snapshot(path, expected_snapshot_id=original)
    with pytest.raises(ValueError, match="DOCX|paragraph"):
        load_published_snapshot(path, expected_snapshot_id=pin)


@pytest.mark.parametrize(
    "change", ["revision", "status", "span", "coverage", "path", "part", "row"]
)
def test_complete_docx_claims_must_track_the_native_inventory(revised, tmp_path, change):
    _, path = revised
    data = read(path)
    block = _block(data, "Inspect before use.")
    loc = block["locator"]
    inventory = data["contents"]["library"]["completeness"]["supported_regions"]
    if change == "revision":
        block["formatting"]["revision_kind"] = "del"
    elif change == "status":
        block["effective_status"] = "DELETED"
        unit = next(c for c in data["config_revisions"] if c["config_revision_id"] == "GLINT.1")
        unit["behavior"] = unit["behavior"].replace("\nInspect before use.", "")
        unit["source_block_ids"].remove(block["block_id"])
    elif change == "span":
        data = _update_locator(data, block, text_span=None)
    elif change == "coverage":
        inventory.pop()
    else:
        old = loc["xml_path"]
        before, after = {
            "part": ("#/w:document", ".other#/w:document"),
            "path": ("/w:ins[1]", "/w:foreign[1]"),
            "row": ("/w:tr[", "/w:tc["),
        }[change]
        updated = old.replace(before, after)
        assert updated != old and inventory[loc["block_index"]] == old
        inventory[loc["block_index"]] = updated
        data = _update_locator(data, block, xml_path=updated)
    _reject(tmp_path / "snapshot.json", data)


def test_replay_preserves_nested_coordinates_and_inserted_paragraph(revised):
    _, path = revised
    data = read(path)
    snap = load_published_snapshot(path, expected_snapshot_id=data["snapshot_id"])
    nested = _block(data, "annual")
    assert nested["locator"]["cell"] == [0, 1]
    assert nested["locator"]["table_path"] == [4, 0]
    note = _block(data, "Inspect before use.")
    assert note["formatting"] == {
        "kind": "paragraph",
        "revision_id": "71",
        "revision_kind": "ins",
    }
    unit = next(c for c in snap.config_revisions if c.config_revision_id == "GLINT.1")
    assert {nested["block_id"], note["block_id"]} <= set(unit.source_block_ids)


@pytest.mark.parametrize("change", ["absent", "paragraph", "cell", "column", "row"])
def test_replay_rejects_a_hidden_second_current_field(revised, tmp_path, change):
    bundle, path = revised
    data = read(path)
    suffix = _block(data, "on_click")
    suffix["raw_text"] = "on_clear"
    unit = next(c for c in data["config_revisions"] if c["config_revision_id"] == "GLINT.1")
    assert "resets_on_click\nTrue" in unit["behavior"]
    if change in ("absent", "paragraph"):
        suffix["formatting"] = {} if change == "absent" else {"kind": "paragraph"}
        unit["behavior"] = unit["behavior"].replace("resets_on_click", "resets_\non_clear")
    else:
        unit["behavior"] = unit["behavior"].replace("on_click", "on_clear")
        row, col = suffix["locator"]["cell"]
        cell = {"cell": None, "column": [row, 1], "row": [row + 1, col]}[change]
        data = _update_locator(data, suffix, cell=cell)
    _reject(tmp_path / "snapshot.json", data)
    report = ParseResult.model_validate_json(canonical_json(data["contents"]["library"]))
    source = SourceDocument.model_validate(data["contents"]["inputs"]["attributes"])
    actual = source.model_copy(update={"original_path": str(bundle / source.original_path)})
    draft = import_attributes(actual, report)
    assert "LIBRARY_UNRESOLVED" in {issue.code for issue in draft.issues}


@pytest.mark.parametrize("change", ["absent", "table", "heading", "column", "parent", "index"])
def test_uncited_native_structure_is_checked_before_field_filtering(revised, tmp_path, change):
    _, path = revised
    data = read(path)
    field = _block(data, "service_note")
    if change == "absent":
        field["formatting"].pop("kind")
    elif change in ("table", "heading"):
        field["formatting"]["kind"] = change
    elif change == "column":
        data = _update_locator(data, field, cell=None)
    elif change == "parent":
        data = _update_locator(data, _block(data, "annual"), table_path=[4, 1])
    else:
        data = _update_locator(data, field, block_index=0)
    _reject(tmp_path / "snapshot.json", data)


@pytest.fixture(scope="module")
def mixed_runs(tmp_path_factory):
    from tests.integration.test_knowledge_release import _track

    root = tmp_path_factory.mktemp("word-order")
    bundle = shutil.copytree(ANCHORS, root / "input")
    _change_reset_field(bundle, "other")
    manifest = read(bundle / "knowledge-inputs.json")
    doc = Document(bundle / manifest["library"]["original_path"])
    paragraph = doc.tables[4].rows[-1].cells[0].paragraphs[0]
    paragraph._p.remove(paragraph._p.find(qn("w:ins")))
    _track(paragraph, "del", "OLD")
    paragraph.add_run("on_click")
    _save_library(bundle, manifest, doc)
    out = root / "release"
    assert compile_command(bundle, out, publish=True) == 0
    return bundle, out / "snapshot.json"


def _exchange(data, left, right):
    library = data["contents"]["library"]
    bodies = next(c for c in library["configurations"] if c["config_revision_id"] == "GLINT.1")
    config = next(c for c in data["config_revisions"] if c["config_revision_id"] == "GLINT.1")
    i = left["locator"]["block_index"]
    j = right["locator"]["block_index"]
    first, second = left["block_id"], right["block_id"]
    for entries in (bodies["body_block_ids"], config["source_block_ids"]):
        a, b = entries.index(first), entries.index(second)
        entries[a], entries[b] = second, first
    for entries in (library["source_blocks"], library["completeness"]["supported_regions"]):
        entries[i], entries[j] = entries[j], entries[i]
    data = _update_locator(data, left, block_index=j)
    return _update_locator(data, data["contents"]["library"]["source_blocks"][i], block_index=i)


@pytest.mark.parametrize("operation", ["backwards", "whole", "split", "before-marker", "return"])
def test_consistent_individual_blocks_cannot_contradict_xml_order(mixed_runs, tmp_path, operation):
    bundle, path = mixed_runs
    data = read(path)
    library = data["contents"]["library"]
    prefix = _block(data, "resets_")
    i = prefix["locator"]["block_index"]
    deleted, tail, value = library["source_blocks"][i + 1 : i + 4]
    assert deleted["effective_status"] == "DELETED" and deleted["raw_text"] == "OLD"
    assert tail["raw_text"] == "on_click" and value["raw_text"] == "True"
    unit = next(c for c in data["config_revisions"] if c["config_revision_id"] == "GLINT.1")
    assert "resets_on_click\nTrue" in unit["behavior"]
    if operation == "backwards":
        tail["raw_text"] = "on_clear"
        unit["behavior"] = unit["behavior"].replace("resets_on_click", "on_clearresets_")
        data = _exchange(data, prefix, tail)
    elif operation == "return":
        unit["behavior"] = unit["behavior"].replace(
            "resets_on_click\nTrue", "resets_\nTrue\non_click"
        )
        data = _exchange(data, tail, value)
    elif operation == "before-marker":
        # A cell names a table with no earlier table marker at this position.
        target = value["locator"]["xml_path"].replace("/w:tbl[5]", "/w:tbl[6]")
        assert target != value["locator"]["xml_path"]
        library["completeness"]["supported_regions"][i + 3] = target
        data = _update_locator(data, value, xml_path=target, table_path=[5])
    else:
        # The value would be both a complete paragraph and a series of runs.
        tail["raw_text"] = "on_clear"
        paragraph = value["locator"]["xml_path"]
        target = paragraph + "/w:r[1]"
        tail["formatting"]["paragraph_path"] = paragraph
        library["completeness"]["supported_regions"][i + 2] = target
        unit["behavior"] = unit["behavior"].replace(
            "resets_on_click\nTrue", "resets_\non_clearTrue"
        )
        data = _update_locator(data, tail, xml_path=target, cell=value["locator"]["cell"])
        if operation == "split":
            unit = next(c for c in data["config_revisions"] if c["config_revision_id"] == "GLINT.1")
            unit["behavior"] = unit["behavior"].replace("on_clearTrue", "Trueon_clear")
            data = _exchange(data, *data["contents"]["library"]["source_blocks"][i + 2 : i + 4])
    _reject(tmp_path / "snapshot.json", data)
    _reject_import(bundle, data)


def _reject_import(bundle, data):
    report = ParseResult.model_validate_json(canonical_json(data["contents"]["library"]))
    source = SourceDocument.model_validate(data["contents"]["inputs"]["attributes"])
    actual = source.model_copy(update={"original_path": str(bundle / source.original_path)})
    assert "LIBRARY_UNRESOLVED" in {i.code for i in import_attributes(actual, report).issues}


def test_run_cannot_skip_its_first_sibling(mixed_runs, tmp_path):
    bundle, path = mixed_runs
    data = read(path)
    tail = _block(data, "on_click")
    loc = tail["locator"]
    assert loc["xml_path"].endswith("/w:r[2]")
    changed = loc["xml_path"].replace("/w:r[2]", "/w:r[3]")
    data["contents"]["library"]["completeness"]["supported_regions"][loc["block_index"]] = changed
    data = _update_locator(data, tail, xml_path=changed)
    _reject(tmp_path / "snapshot.json", data)
    _reject_import(bundle, data)


@pytest.fixture(scope="module")
def repeated_wrapper_id(tmp_path_factory):
    from tests.integration.test_knowledge_release import _track

    root = tmp_path_factory.mktemp("word-wrappers")
    bundle = shutil.copytree(ANCHORS, root / "input")
    _change_reset_field(bundle, "other")
    manifest = read(bundle / "knowledge-inputs.json")
    doc = Document(bundle / manifest["library"]["original_path"])
    paragraph = doc.tables[4].rows[-1].cells[0].paragraphs[0]
    ins = paragraph._p.find(qn("w:ins"))
    ins.set(qn("w:author"), "editor")
    ins.set(qn("w:date"), "2026-01-01T00:00:00Z")
    ins.find(qn("w:r")).find(qn("w:t")).text = "on_"
    ins.append(paragraph.add_run("click")._r)
    # A different wrapper may use the same id with other optional attributes.
    _track(paragraph, "ins", "_extra")
    _save_library(bundle, manifest, doc)
    out = root / "release"
    assert compile_command(bundle, out, publish=True) == 0
    return bundle, out / "snapshot.json"


@pytest.mark.parametrize("change", ["id", "author", "date", "missing", "plain", "number"])
def test_each_physical_revision_has_one_set_of_annotations(repeated_wrapper_id, tmp_path, change):
    bundle, path = repeated_wrapper_id
    data = read(path)
    first = _block(data, "on_")["formatting"]
    last = _block(data, "click")["formatting"]
    extra = _block(data, "_extra")["formatting"]
    assert first == last and first["revision_id"] == extra["revision_id"] == "50"
    assert "revision_author" not in extra
    if change == "plain":
        _block(data, "resets_")["formatting"]["revision_author"] = "editor"
    elif change == "missing":
        last.pop("revision_date")
    elif change == "number":
        extra["revision_id"] = 50
    else:
        last["revision_" + change] = "other"
    _reject(tmp_path / "snapshot.json", data)
    _reject_import(bundle, data)


@pytest.mark.parametrize("text", ["annual", "Read the service entry."])
def test_plain_paragraph_cannot_claim_a_run_stream_without_revisions(revised, tmp_path, text):
    bundle, path = revised
    data = read(path)
    block = _block(data, text)
    loc = block["locator"]
    paragraph = loc["xml_path"]
    block["formatting"] = {"kind": "run", "paragraph_path": paragraph}
    target = paragraph + "/w:r[1]"
    data["contents"]["library"]["completeness"]["supported_regions"][loc["block_index"]] = target
    data = _update_locator(data, block, xml_path=target)
    _reject(tmp_path / "snapshot.json", data)
    _reject_import(bundle, data)


def test_nested_heading_cannot_invent_a_parent(revised, tmp_path):
    bundle, path = revised
    data = read(path)
    for text in ("Service notes", "Read the service entry."):
        block = _block(data, text)
        trail = block["locator"]["heading_path"]
        assert trail[-1] == "Service notes"
        data = _update_locator(
            data, block, heading_path=[*trail[:-1], "Unreported heading", trail[-1]]
        )
    _reject(tmp_path / "snapshot.json", data)
    _reject_import(bundle, data)
