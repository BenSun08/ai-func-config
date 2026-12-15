"""Native text must agree with the reviewer-visible identifier before interpretation."""

from shutil import copytree

import pytest
from lxml import etree
from openpyxl.xml.constants import PKG_REL_NS, REL_NS

from busconfig.domain.contracts import ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from busconfig.orders.native import inspect_order_sources
from tests.integration.test_native_formulas import _write_cell
from tests.integration.test_native_order_markers import NS, PINS, _cell, _edit, _share, _stored
from tests.integration.test_xlsx_parser import assertions_by_cell, parse, source_for
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs, _native_sheet


def _text(cell, parts, kind, *chunks):
    cell[:] = []
    if kind == "str":
        cell.set("t", "str")
        etree.SubElement(cell, NS + "v").text = "".join(chunks)
        return
    cell.set("t", "inlineStr")
    value = etree.SubElement(cell, NS + "is")
    for chunk in chunks:
        parent = value if len(chunks) == 1 else etree.SubElement(value, NS + "r")
        etree.SubElement(parent, NS + "t").text = chunk
    if kind == "shared":
        if "xl/sharedStrings.xml" not in parts:
            _share(parts, cell)
        else:
            table = etree.fromstring(parts["xl/sharedStrings.xml"])
            cell.set("t", "s")
            etree.SubElement(cell, NS + "v").text = str(len(table))
            value.tag = NS + "si"
            table.append(value)
            parts["xl/sharedStrings.xml"] = etree.tostring(table)


def _reject_order(path, release):
    data = path.read_bytes()
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        inspect_order_sources((source_for(path, "pins"),), release)
    for strict in (True, False):
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path, require_visible=strict)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        parse(path, "pins")
    assert path.read_bytes() == data


@pytest.mark.parametrize("kind", ["inline", "shared", "str"])
@pytest.mark.parametrize(
    "tokens",
    [
        ("UNKN_x004F_WN",),
        ("DIAL-_X0042_",),
        ("DIAL-A_x000d_",),
        ("_x0020_",),
        ("_x005F_x0041_",),
        ("DIAL_", "x0", "0", "2", "d", "_A"),
        ("DIAL_A_x0G00_X1234__x042_",),
    ],
)
def test_escaped_identifier_or_whitespace_cannot_become_order_evidence(
    tmp_path, release, kind, tokens
):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (sheet, parts):
        _text(_cell(sheet), parts, kind, *tokens)
    _reject_order(path, release)


@pytest.mark.parametrize("kind", ["inline", "shared", "str"])
def test_plain_underscores_annotations_and_unused_escapes_stay_inert(tmp_path, kind):
    path = tmp_path / "pins.xlsx"
    raw = "DIAL_A_x0G00-X1234__x042_"
    with _edit(path) as (sheet, parts):
        cell = _cell(sheet)
        _text(cell, parts, kind, raw)
        if kind == "shared":
            key = "xl/sharedStrings.xml"
            table = etree.fromstring(parts[key])
            table[0].find(NS + "t").text = "_x0020_"
            parts[key] = etree.tostring(table)
        elif kind == "inline":
            annotation = etree.SubElement(cell.find(NS + "is"), NS + "rPh", sb="0", eb="1")
            etree.SubElement(annotation, NS + "t").text = "_x0000_"
    _stored(path)
    result = parse(path, "pins")
    assert result.completeness.complete
    assertion = assertions_by_cell(result)["B6"]
    assert assertion.raw_text == assertion.value == raw


def test_formula_text_is_inert_but_a_text_cache_must_be_unambiguous(tmp_path, release):
    path = tmp_path / "formula.xlsx"
    with _edit(path) as (sheet, _):
        _write_cell(sheet, "B6", "DIAL_A", kind="str", expression='"_x0041_"')
    assert assertions_by_cell(parse(path, "pins"))["B6"].value_state == ValueState.MISSING
    _stored(path, require_visible=False)
    with _edit(path, path) as (sheet, _):
        _cell(sheet).find(NS + "v").text = "DIAL_x005f_A"
    _reject_order(path, release)


@pytest.mark.parametrize("kind", ["inline", "shared", "str"])
@pytest.mark.parametrize(
    "title, address, tokens",
    [
        ("Rules", "D2", ("mi_x0063_a",)),
        ("Rules", "P2", ("_x0020_",)),
        ("Rules", "N2", ("UNKN_", "x0", "04F_WN")),
        ("ConfigAttributes", "I2", ("A_X", "000a_B")),
    ],
)
def test_authoritative_text_is_blocked_at_its_native_address(
    tmp_path, title, address, tokens, kind
):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(bundle, title) as (sheet, _, parts):
        _text(_cell(sheet, address), parts, kind, *tokens)
    _blocked(bundle, title, address, "text")


def test_plain_reviewer_keeps_the_original_text_across_runs(tmp_path):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(bundle, "Rules") as (sheet, _, parts):
        _text(_cell(sheet, "P2"), parts, "shared", "MICA_", "REVIEW")
    snapshot = compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    rule = next(r for r in snapshot.contents.rules.rules if r.rule_id == "ASSIST")
    assert rule.reviewer == "MICA_REVIEW"


@pytest.mark.parametrize(
    "folder, role, revision, index",
    [("M38-r1", "submission", "TRIM-D4", 1), ("M42-r2", "parent-decision", "CALL-D1", 2)],
)
@pytest.mark.parametrize("escaped", [True, False])
def test_external_selection_identifier_is_literal(
    tmp_path, release, folder, role, revision, index, escaped
):
    path = tmp_path / "choices.xlsx"
    raw = "A_x002D_B" if escaped else "A_B"
    with _edit(path, PINS.parent.parent / folder / f"{role}.xlsx", index) as (sheet, parts):
        _text(_cell(sheet, "C2"), parts, "shared", raw)
    sources = (source_for(PINS, "pins"), source_for(path, role, revision))
    if escaped:
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            inspect_order_sources(sources, release)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
    else:
        _stored(path)
        order, _ = inspect_order_sources(sources, release)
        [selection] = order.context.selection_sources
        assert selection.rows[0].config_revision_id == raw


def _link(sheet, ref, location):
    links = sheet.find(NS + "hyperlinks")
    if links is None:
        links = etree.SubElement(sheet, NS + "hyperlinks")
    etree.SubElement(links, NS + "hyperlink", ref=ref, location=location)


@pytest.mark.parametrize("case", ["absent", "empty-cell", "empty-value", "merged", "range"])
def test_hyperlink_cannot_create_the_revision_title(tmp_path, release, case):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (sheet, _):
        title = _cell(sheet, "A1")
        original = title.findtext(NS + "is/" + NS + "t")
        if case == "empty-cell":
            title[:] = []
        elif case == "empty-value":
            _write_cell(sheet, "A1", "", kind="str")
        else:
            title.getparent().remove(title)
        if case == "merged":
            assert sheet.find(f".//{NS}mergeCell[@ref='A1:E1']") is not None
        _link(sheet, {"merged": "B1", "range": "A1:A1"}.get(case, "A1"), original)
    _reject_order(path, release)


@pytest.mark.parametrize("kind", ["inline", "shared", "str"])
@pytest.mark.parametrize("match", [True, False])
def test_only_the_literal_title_can_bind_the_revision(tmp_path, release, kind, match):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (sheet, parts):
        title = _cell(sheet, "A1")
        original = title.findtext(NS + "is/" + NS + "t")
        _text(title, parts, kind, original if match else "DIFFERENT  ·  pins")
        _link(sheet, "A1", original)
    source = source_for(path, "pins")
    if match:
        _stored(path)
        _, [receipt] = inspect_order_sources((source,), release)
        assert receipt.completeness.complete
    else:
        with pytest.raises(ValueError, match="Unexpected native title"):
            inspect_order_sources((source,), release)


@pytest.mark.parametrize("second", [None, "B6", "B6:C6"])
def test_link_metadata_cannot_introduce_a_value_into_a_blank_cell(tmp_path, release, second):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (sheet, _):
        cell = _cell(sheet)
        cell.getparent().remove(cell)
        _link(sheet, "B6", "DIAL-B")
        if second:
            _link(sheet, second, "pins!A1")
    if second:
        _reject_order(path, release)
    else:
        _stored(path)
        result = parse(path, "pins")
        target = assertions_by_cell(result)["B6"]
        assert target.raw_text == "" and target.value_state == ValueState.MISSING
        block = next(b for b in result.source_blocks if b.locator.cells == ("B6",))
        assert block.formatting["hyperlink"] == "DIAL-B"


@pytest.mark.parametrize("external", [True, False])
@pytest.mark.parametrize("size", [32767, 32768])
def test_link_target_cannot_become_a_truncated_order_value(tmp_path, release, external, size):
    path = tmp_path / "pins.xlsx"
    location = "https://example.invalid/".ljust(size, "a")
    with _edit(path) as (sheet, parts):
        cell = _cell(sheet)
        cell.getparent().remove(cell)
        _link(sheet, "B6", location)
        if external:
            link = sheet.find(f".//{NS}hyperlink")
            del link.attrib["location"]
            link.set(f"{{{REL_NS}}}id", "rId1")
            rels = etree.Element(f"{{{PKG_REL_NS}}}Relationships")
            etree.SubElement(
                rels,
                f"{{{PKG_REL_NS}}}Relationship",
                Id="rId1",
                Type=f"{REL_NS}/hyperlink",
                Target=location,
                TargetMode="External",
            )
            parts["xl/worksheets/_rels/sheet1.xml.rels"] = etree.tostring(rels)
    if size > 32767:
        _reject_order(path, release)
    else:
        _stored(path)
        result = parse(path, "pins")
        assert assertions_by_cell(result)["B6"].value_state == ValueState.MISSING
        block = next(b for b in result.source_blocks if b.locator.cells == ("B6",))
        assert block.raw_text == "" and block.formatting["hyperlink"] == location
