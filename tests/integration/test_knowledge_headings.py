"""Complete libraries must admit the reported heading tree and unit boundaries."""

import re
import shutil

import pytest
from docx import Document
from openpyxl import load_workbook

from busconfig.domain.contracts import DocxLayoutProfile, DocxLocator, ParseResult, SourceDocument
from busconfig.domain.invariants import source_block_id
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.knowledge.command import compile_command
from busconfig.knowledge.compiler import import_attributes
from busconfig.knowledge.snapshots import load_published_snapshot
from tests.integration.test_knowledge_locators import _block, _reject, _reject_import
from tests.integration.test_knowledge_release import (
    ANCHORS,
    _repin,
    _save_library,
    _track,
    digest,
    read,
    save,
)


def _headings(data):
    return [
        b
        for b in data["contents"]["library"]["source_blocks"]
        if b["formatting"]["kind"] == "heading"
    ]


def _change_trail(data, blocks, change):
    source = SourceDocument.model_validate(data["contents"]["inputs"]["library"])
    ids = {}
    trails = {}
    for b in blocks:
        loc = b["locator"]
        loc["heading_path"] = trails[b["block_id"]] = change(loc["heading_path"])
        ids[b["block_id"]] = source_block_id(
            source, DocxLocator.model_validate_json(canonical_json(loc))
        )

    def replace(value):
        if isinstance(value, dict):
            if value.get("block_id") in ids:
                value["locator"]["heading_path"] = trails[value["block_id"]]
            return {k: replace(v) for k, v in value.items()}
        if isinstance(value, list):
            return [replace(v) for v in value]
        return ids.get(value, value) if isinstance(value, str) else value

    return replace(data)


def _profile_import(bundle, data):
    contents = data["contents"]
    report = ParseResult.model_validate_json(canonical_json(contents["library"]))
    source = SourceDocument.model_validate(contents["inputs"]["attributes"])
    actual = source.model_copy(update={"original_path": str(bundle / source.original_path)})
    profile = DocxLayoutProfile.model_validate_json(canonical_json(contents["profile"]))
    return import_attributes(actual, report, profile=profile)


@pytest.fixture(scope="module")
def repeated(tmp_path_factory):
    root = tmp_path_factory.mktemp("headings")
    bundle = shutil.copytree(ANCHORS, root / "input")
    manifest = read(bundle / "knowledge-inputs.json")
    doc = Document(bundle / manifest["library"]["original_path"])
    owner = next(p for p in doc.paragraphs if p.style.name == "Heading 1")
    owner._p.addprevious(doc.add_heading(owner.text, 1)._p)
    owner._p.addprevious(doc.add_paragraph("Earlier introduction")._p)
    _save_library(bundle, manifest, doc)
    assert compile_command(bundle, root / "release", publish=True) == 0
    return bundle, root / "release/snapshot.json"


@pytest.mark.parametrize("change", ["closed", "nested", "too few", "too many"])
def test_function_occurrence_and_count_must_fit_the_heading_tree(repeated, tmp_path, change):
    bundle, path = repeated
    data = read(path)
    library = data["contents"]["library"]
    heads = _headings(data)
    counts = library["completeness"]["docx_structure"]
    assert counts["source_function_headings"] == 6
    assert heads[0]["raw_text"] == heads[1]["raw_text"]
    if change == "closed":
        unit = library["configurations"][0]
        assert unit["function_heading_id"] == heads[1]["block_id"]
        unit["function_heading_id"] = heads[0]["block_id"]
    elif change == "nested":
        names = [h for h in heads if len(h["locator"]["heading_path"]) == 1]
        start = names[-1]["locator"]["block_index"]
        data = _change_trail(
            data, library["source_blocks"][start:], lambda trail: [names[-2]["raw_text"], *trail]
        )
    else:
        counts["source_function_headings"] = 0 if change == "too few" else 7
    _reject(tmp_path / "snapshot.json", data)
    _reject_import(bundle, data)
    assert {i.code for i in _profile_import(bundle, data).issues} == {"LIBRARY_UNRESOLVED"}


def test_empty_function_occurrence_and_legacy_absent_count_are_supported(repeated, tmp_path):
    bundle, path = repeated
    data = read(path)
    data["contents"]["library"]["completeness"].pop("docx_structure")
    assert not _profile_import(bundle, data).blocked
    out = tmp_path / "snapshot.json"
    pin = _repin(out, data)
    assert load_published_snapshot(out, expected_snapshot_id=pin).snapshot_id == pin


@pytest.mark.parametrize(
    "mutation", ["sibling", "mapping", "role", "skip", "wrong owner", "wrong revision"]
)
def test_an_empty_heading_after_a_function_cannot_be_a_deeper_sibling(tmp_path, mutation):
    bundle = shutil.copytree(ANCHORS, tmp_path / "input")
    manifest = read(bundle / "knowledge-inputs.json")
    doc = Document(bundle / manifest["library"]["original_path"])
    if mutation == "skip":
        layout = bundle / "library-layout.json"
        profile = read(layout)
        profile["configuration_level"] = 3
        for p in doc.paragraphs:
            if p.style.name == "Heading 2":
                p.style = "Heading 3"
        save(layout, profile)
        manifest["layout_profile_hash"] = digest(layout)
    doc.add_heading(next(p.text for p in doc.paragraphs if p.style.name == "Heading 1"), 1)
    _save_library(bundle, manifest, doc)
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 0
    data = read(out / "snapshot.json")
    library = data["contents"]["library"]
    assert library["completeness"]["docx_structure"]["source_function_headings"] == 6
    last = _headings(data)[-1]
    assert library["source_blocks"][-1] is last
    if mutation == "sibling":
        library["completeness"]["docx_structure"]["source_function_headings"] = 5
    elif mutation == "mapping":
        last["raw_text"] = "Not a mapped function"
        last["locator"]["text_span"]["end"] = len(last["raw_text"])
        data = _change_trail(data, [last], lambda _: [last["raw_text"]])
    elif mutation == "role":
        data["contents"]["profile"]["role"] = "other"
    elif mutation in {"wrong owner", "wrong revision"}:
        mapped = data["contents"]["profile"]["functions"][last["raw_text"]]
        if mutation == "wrong owner":
            mapped["function_id"] = "F-DIFFERENT"
        else:
            mapped["configurations"]["LEVEL-A.1"]["revision"] = "different"
        assert {i.code for i in _profile_import(bundle, data).issues} == {"LIBRARY_UNRESOLVED"}
    else:
        # Every root is at level 1. The heading tree may skip level 2.
        path = out / "snapshot.json"
        pin = data["snapshot_id"]
        assert load_published_snapshot(path, expected_snapshot_id=pin).snapshot_id == pin
        assert not _profile_import(bundle, data).blocked
        return
    _reject(tmp_path / "snapshot.json", data)
    assert {i.code for i in _profile_import(bundle, data).issues} == {"LIBRARY_UNRESOLVED"}


@pytest.mark.parametrize("conflict", ["owner", "pair", "active", "repeated", "valid"])
def test_whole_catalog_identity_precedes_attribute_lookup(repeated, tmp_path, conflict):
    bundle, path = repeated
    data = read(path)
    contents = data["contents"]
    units = contents["library"]["configurations"]
    profile = contents["profile"]
    targets = [u for u in units if u["config_revision_id"] in ("PULSE.1", "DC.1")]
    assert [u["config_revision_id"] for u in targets] == ["PULSE.1", "DC.1"]
    lamp = next(f for f in profile["functions"].values() if f["function_id"] == "F-LAMP")
    pulse, dc = targets
    dc.update(configuration_id="PULSE", revision="2")
    if conflict == "owner":
        dc["configuration_id"] = "GLINT"
    elif conflict == "pair":
        dc["revision"] = "1"
    elif conflict == "active":
        pulse["lifecycle"] = "active"
        dc["lifecycle"] = " Active "
    elif conflict == "repeated":
        dc["config_revision_id"] = "PULSE.1"
    for key, u in zip(("PULSE.1", "DC.1"), targets, strict=True):
        record = lamp["configurations"][key]
        for col in ("configuration_id", "config_revision_id", "revision", "lifecycle"):
            record[col] = u[col]
    if conflict == "valid":
        assert not _profile_import(bundle, data).blocked
        return
    _reject_import(bundle, data)
    assert {i.code for i in _profile_import(bundle, data).issues} == {"LIBRARY_UNRESOLVED"}
    _reject(tmp_path / "snapshot.json", data)


@pytest.mark.parametrize("conflict", ["same-title", "second-title", "same-function"])
def test_a_single_function_label_and_id_must_agree_throughout_the_library(repeated, conflict):
    bundle, path = repeated
    data = read(path)
    contents = data["contents"]
    if conflict == "same-function":
        contents["profile"]["functions"]["extra"] = {"function_id": "F-LAMP", "configurations": {}}
        assert {i.code for i in _profile_import(bundle, data).issues} == {"LIBRARY_UNRESOLVED"}
    else:
        tail = contents["library"]["configurations"][-1]
        tail["function_id"] = "F-CALL" if conflict == "second-title" else "F-DIFFERENT"
        _reject_import(bundle, data)


@pytest.mark.parametrize("title", ["PULSE.1", " ", "blank function"])
def test_standalone_import_requires_possible_profile_keys(repeated, title):
    bundle, path = repeated
    data = read(path)
    library = data["contents"]["library"]
    function = title == "blank function"
    depth = 0 if function else 1
    header = _headings(data)[-3 if function else -1]
    assert header["raw_text"].startswith("F-LAMP" if function else "DC.1")
    title = " " if function else title
    header["raw_text"] = title
    header["locator"]["text_span"]["end"] = len(title)
    group = library["source_blocks"][header["locator"]["block_index"] :]
    data = _change_trail(data, group, lambda t: [*t[:depth], title, *t[depth + 1 :]])
    _reject_import(bundle, data)


def test_catalog_has_no_duplicate_version_in_native_and_standalone_use(tmp_path):
    # Two distinct headings refer to the same physical configuration revision.
    bundle = shutil.copytree(ANCHORS, tmp_path / "input")
    manifest = read(bundle / "knowledge-inputs.json")
    layout = bundle / "library-layout.json"
    profile = read(layout)
    lamp = next(f for f in profile["functions"].values() if f["function_id"] == "F-LAMP")
    lamp["configurations"]["DC.1"]["configuration_id"] = "PULSE"
    save(layout, profile)
    manifest["layout_profile_hash"] = digest(layout)
    save(bundle / "knowledge-inputs.json", manifest)
    out = tmp_path / "negative"
    assert compile_command(bundle, out, publish=True) != 0
    assert not (out / "snapshot.json").exists()
    assert sum(i["code"] == "DUPLICATE_CONFIG_ID" for i in read(out / "issues.json")) == 2


def _short_last_body(tmp_path, mode):
    from docx.oxml.ns import qn

    bundle = shutil.copytree(ANCHORS, tmp_path / "input")
    manifest = read(bundle / "knowledge-inputs.json")
    doc = Document(bundle / manifest["library"]["original_path"])
    current = next(p for p in doc.paragraphs if p.text == "DC.1")
    for child in list(current._p.itersiblings()):
        if child.tag != qn("w:sectPr"):
            doc.element.body.remove(child)
    if mode == "heading":
        doc.add_heading("Annex", 3)
    if mode == "deleted":
        _track(doc.add_paragraph(), "del", "Previous instruction")
    if mode == "inserted":
        _track(doc.add_paragraph(), "ins", "X")
    else:
        doc.add_paragraph("X")
    _save_library(bundle, manifest, doc)
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 0
    admitted = read(out / "snapshot.json")
    assert not _profile_import(bundle, admitted).blocked
    assert load_published_snapshot(
        out / "snapshot.json", expected_snapshot_id=admitted["snapshot_id"]
    )
    last = doc.paragraphs[-1]
    if mode == "space":
        last.text = " "
    else:
        doc.element.body.remove(last._p)
    empty = shutil.copytree(bundle, tmp_path / "empty")
    _save_library(empty, manifest, doc)
    assert compile_command(empty, tmp_path / "must-block", publish=True) != 0
    assert any(
        "no nonblank body paragraph" in issue["message"]
        for issue in read(tmp_path / "must-block/issues.json")
    )
    return bundle, admitted


@pytest.mark.parametrize("mode", ["none", "space", "heading", "deleted", "inserted"])
def test_effective_body_needs_a_nonblank_current_paragraph_or_run(tmp_path, mode):
    bundle, data = _short_last_body(tmp_path, mode)
    library = data["contents"]["library"]
    unit = library["configurations"][-1]
    config = next(c for c in data["config_revisions"] if c["config_revision_id"] == "DC.1")
    tail = library["source_blocks"][-1]
    assert tail["raw_text"] == "X" and tail["effective_status"] == "CURRENT"
    if mode == "space":
        tail["raw_text"] = config["behavior"] = " "
    else:
        assert library["source_blocks"].pop() is tail
        assert library["completeness"]["supported_regions"].pop() == tail["locator"]["xml_path"]
        assert unit["body_block_ids"].pop() == config["source_block_ids"].pop() == tail["block_id"]
        config["behavior"] = "Annex" if mode == "heading" else ""
    _reject(tmp_path / "snapshot.json", data)
    _reject_import(bundle, data)
    assert {i.code for i in _profile_import(bundle, data).issues} == {"LIBRARY_UNRESOLVED"}


def _final_section(tmp_path, title, level):
    bundle = shutil.copytree(ANCHORS, tmp_path / "input")
    manifest = read(bundle / "knowledge-inputs.json")
    layout = bundle / "library-layout.json"
    profile = read(layout)
    profile["configuration_level"] = 3
    save(layout, profile)
    manifest["layout_profile_hash"] = digest(layout)
    doc = Document(bundle / manifest["library"]["original_path"])
    for p in doc.paragraphs:
        if p.style.name == "Heading 2":
            p.style = "Heading 3"
    doc.add_heading(title, level)
    doc.add_paragraph("A separate service note")
    _save_library(bundle, manifest, doc)
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 0
    data = read(out / "snapshot.json")
    unit = data["contents"]["library"]["configurations"][-1]
    assert unit["config_revision_id"] == "DC.1"
    config = next(c for c in data["config_revisions"] if c["config_revision_id"] == "DC.1")
    return bundle, out, data, unit, config


@pytest.mark.parametrize("level", [2, 4])
@pytest.mark.parametrize("title", ["DC.1", "AAAA"])
def test_native_sibling_ends_a_unit_even_with_the_same_title(tmp_path, level, title):
    bundle, out, data, unit, config = _final_section(tmp_path, title, level)
    last = data["contents"]["library"]["source_blocks"][-2:]
    assert [b["raw_text"] for b in last] == [title, "A separate service note"]
    included = level == 4
    for block in last:
        assert (block["block_id"] in unit["body_block_ids"]) is included
        assert (block["block_id"] in config["source_block_ids"]) is included
    assert ("A separate service note" in config["behavior"]) is included
    assert not _profile_import(bundle, data).blocked
    assert load_published_snapshot(out / "snapshot.json", expected_snapshot_id=data["snapshot_id"])


@pytest.mark.parametrize("counts", [True, False])
def test_repeated_sibling_cannot_extend_the_previous_configuration(tmp_path, counts):
    bundle, _, data, unit, config = _final_section(tmp_path, "AAAA", 2)
    library = data["contents"]["library"]
    if not counts:
        library["completeness"].pop("docx_structure")
    last = library["source_blocks"][-2:]
    last[0]["raw_text"] = "DC.1"
    for entries in (unit["body_block_ids"], config["source_block_ids"]):
        entries.extend(b["block_id"] for b in last)
    config["behavior"] += "\nDC.1\nA separate service note"
    data = _change_trail(data, last, lambda t: [*t[:-1], "DC.1"])
    original = data.pop("snapshot_id")
    pin = data["snapshot_id"] = canonical_hash(data)
    assert pin != original
    path = tmp_path / "snapshot.json"
    path.write_bytes(canonical_json(data) + b"\n")
    path.with_suffix(".sha256").write_text(f"{digest(path)[7:]}  snapshot.json\n")
    # The malformed body is rejected while decoding the library itself.
    with pytest.raises(ValueError, match="entire native body"):
        load_published_snapshot(path, expected_snapshot_id=pin)
    with pytest.raises(ValueError, match="entire native body"):
        _profile_import(bundle, data)
    with pytest.raises(ValueError, match="entire native body"):
        ParseResult.model_validate_json(canonical_json(data["contents"]["library"]))


def _insert_table(bundle, manifest, doc, *, deep):
    # A nested heading after GLINT and another table. Later XLSX citations
    # still refer to the same physical cells after insertion of this table.
    current = doc.tables[4]._tbl
    if deep:
        for level in range(3, 10):
            following = doc.add_heading(f"Detail {level}", level)._p
            current.addnext(following)
            current = following
    appendix = doc.add_heading("Addendum", 3)._p
    current.addnext(appendix)
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "resets_on_other"
    table.cell(0, 1).text = "True"
    appendix.addnext(table._tbl)
    path = bundle / manifest["attributes"]["original_path"]
    wb = load_workbook(path)
    sheet = wb["ConfigAttributes"]
    col = next(c.column for c in sheet[1] if c.value == "source_path")
    for i in range(2, sheet.max_row + 1):
        cell = sheet.cell(i, col)
        cell.value = re.sub(
            r"w:tbl\[(\d+)\]",
            lambda m: f"w:tbl[{int(m[1]) + 1}]" if int(m[1]) > 5 else m[0],
            cell.value,
            count=1,
        )
    wb.save(path)
    wb.close()
    _save_library(bundle, manifest, doc)


@pytest.mark.parametrize("levels,deep", [((1, 2), True), ((1, 2), False), ((2, 4), False)])
def test_native_addendum_has_a_boundary_only_at_a_compatible_level(tmp_path, levels, deep):
    bundle = shutil.copytree(ANCHORS, tmp_path / "input")
    manifest = read(bundle / "knowledge-inputs.json")
    path = bundle / "library-layout.json"
    profile = read(path)
    doc = Document(bundle / manifest["library"]["original_path"])
    if levels == (2, 4):
        for p in doc.paragraphs:
            if p.style.name == "Heading 2":
                p.style = "Heading 4"
            elif p.style.name == "Heading 1":
                p.style = "Heading 2"
        doc.paragraphs[0]._p.addprevious(doc.add_heading("Category", 1)._p)
        profile.update(function_level=2, configuration_level=4)
        save(path, profile)
        manifest["layout_profile_hash"] = digest(path)
    _insert_table(bundle, manifest, doc, deep=deep)
    out = tmp_path / "release"
    assert compile_command(bundle, out, publish=True) == 0
    data = read(out / "snapshot.json")
    # Keep a real native negative control beside the separately pinned replay.
    doc.tables[5].cell(0, 0).text = "resets_on_clear"
    duplicate = shutil.copytree(bundle, tmp_path / "duplicate-source")
    _save_library(duplicate, manifest, doc)
    status = compile_command(duplicate, tmp_path / "duplicate", publish=True)
    if levels == (2, 4):
        assert status == 0
        assert not _profile_import(bundle, data).blocked
        return
    assert status != 0
    assert any(
        i["code"] == "BODY_SOURCE_UNRESOLVED" for i in read(tmp_path / "duplicate/issues.json")
    )
    blocks = data["contents"]["library"]["source_blocks"]
    unit = next(
        u
        for u in data["contents"]["library"]["configurations"]
        if u["config_revision_id"] == "GLINT.1"
    )
    config = next(c for c in data["config_revisions"] if c["config_revision_id"] == "GLINT.1")
    start = _block(data, "Addendum")["locator"]["block_index"]
    changed = blocks[start : start + 4]
    assert [b["raw_text"] for b in changed] == ["Addendum", "", "resets_on_other", "True"]
    for entries in (unit["body_block_ids"], config["source_block_ids"]):
        assert entries[-4:] == [b["block_id"] for b in changed]
        del entries[-4:]
    changed[2]["raw_text"] = "resets_on_clear"
    assert len("resets_on_other") == len("resets_on_clear")
    config["behavior"] = config["behavior"].split("\nAddendum")[0]
    data = _change_trail(data, changed, lambda trail: [trail[0], trail[-1]])
    _reject(tmp_path / "snapshot.json", data)
    if deep:
        _reject_import(bundle, data)
    assert {i.code for i in _profile_import(bundle, data).issues} == {"LIBRARY_UNRESOLVED"}
