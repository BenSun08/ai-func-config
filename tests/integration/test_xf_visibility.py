"""Check the saved and inherited style as whole alternatives at the source cell."""

from contextlib import closing
from shutil import copytree

import pytest
from lxml import etree
from openpyxl import load_workbook
from openpyxl.xml.constants import ARC_STYLE

from busconfig.domain.contracts import ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from tests.http_cases import knowledge_files
from tests.integration.test_competing_colors import DARK, LIGHT, _paint
from tests.integration.test_native_format import _append, _mark
from tests.integration.test_native_formulas import _write_cell
from tests.integration.test_native_order_markers import (
    NS,
    PINS,
    _cell,
    _edit,
    _rejected,
    _share,
    _stored,
    _unresolved,
)
from tests.integration.test_native_strings import _link, _text
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs, _native_sheet


def _format(xf, code):
    styles = xf.getroottree().getroot()
    formats = styles.find(NS + "numFmts")
    if formats is None:
        formats = etree.Element(NS + "numFmts")
        styles.insert(0, formats)
    _append(formats, "numFmt", numFmtId="234", formatCode=code)
    xf.set("numFmtId", "234")
    xf.set("applyNumberFormat", "0")


def _saved_style(sheet, parts, address, mode):
    # openpyxl loses the original application flags on save.
    with _paint(sheet, parts, address) as (font, pattern):
        xf = font.getroottree().getroot().find(NS + "cellXfs")[-1]
        if mode in {"font", "dark"}:
            font[0].set("rgb", LIGHT)
            xf.set("applyFont", "0")
        if mode in {"fill", "dark"}:
            pattern[0].set("rgb", DARK)
            xf.set("applyFill", "0")
        if mode in {"text", "suffix"}:
            _format(xf, ";;;" if mode == "text" else '0"1"')


@pytest.mark.parametrize("mode", ["font", "fill", "text", "dark"])
def test_explicit_style_can_be_used_even_when_apply_is_false(tmp_path, mode):
    path = tmp_path / "saved.xlsx"
    with _edit(path) as (sheet, parts):
        _saved_style(sheet, parts, "B6", mode)
    with closing(load_workbook(path)) as book:
        cell = book.active["B6"]
        assert cell.value == "DIAL-A"
        if mode == "text":
            assert cell.number_format == ";;;"
        else:
            assert (cell.font.color.rgb == cell.fill.fgColor.rgb) is (mode != "dark")
    if mode == "dark":
        # Black on white and white on black are each legible.
        assert parse(path, "pins").completeness.complete
        _stored(path)
    else:
        _, block = _unresolved(path)
        assert ("format" if mode == "text" else "color") in block.formatting["format_review"]


@pytest.mark.parametrize("value", ["0", "2"])
@pytest.mark.parametrize("source", ["cell", "row", "column"])
def test_added_digit_is_blocked_at_the_original_number(tmp_path, source, value):
    path = tmp_path / "count.xlsx"
    with _edit(path) as (sheet, parts):
        _write_cell(sheet, "B6", value)
        _saved_style(sheet, parts, "B6", "suffix")
        cell = _cell(sheet)
        if source == "row":
            cell.getparent().set("s", cell.attrib.pop("s"))
            cell.getparent().set("customFormat", "1")
        elif source == "column":
            sheet.find(f".//{NS}col[@min='2']").set("style", cell.attrib.pop("s"))
            cell.getparent().set("s", "0")
            cell.getparent().set("customFormat", "0")
    result = parse(path, "pins")
    assert not result.completeness.complete
    [block] = [b for b in result.source_blocks if b.locator.cells == ("B6",)]
    assert block.raw_text == value and block.effective_status == "UNRESOLVED"
    assert "number format" in block.formatting["format_review"]
    assert assertions_by_cell(result)["B6"].value_state == ValueState.MISSING
    assert assertions_by_cell(result)["C6"].value == "Reed collar"
    _stored(path, require_visible=False)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


@pytest.mark.parametrize("missing", ["fontId", "fillId", "both"])
def test_missing_indexes_can_be_zero_or_inherited(tmp_path, missing):
    path = tmp_path / "missing.xlsx"
    with _edit(path) as (sheet, parts), _paint(sheet, parts, "B6") as (font, pattern):
        font[0].set("rgb", LIGHT)
        pattern[0].set("rgb", DARK)
        styles = font.getroottree().getroot()
        xf = styles.find(NS + "cellXfs")[-1]
        bases = styles.find(NS + "cellStyleXfs")
        xf.set("xfId", _append(bases, "xf", fontId=xf.get("fontId"), fillId=xf.get("fillId")))
        for field, flag in (("fontId", "applyFont"), ("fillId", "applyFill")):
            if missing in {field, "both"}:
                del xf.attrib[field]
                del xf.attrib[flag]
    if missing == "both":
        assert parse(path, "pins").completeness.complete
        _stored(path)
    else:
        _unresolved(path)


@pytest.mark.parametrize("flag", [None, "0", "false", "", "1", "true"])
def test_inherited_ink_remains_an_alternative_unless_overridden(tmp_path, flag):
    path = tmp_path / "base.xlsx"
    with _edit(path) as (sheet, parts), _paint(sheet, parts, "B6") as (font, _):
        styles = font.getroottree().getroot()
        xf = styles.find(NS + "cellXfs")[-1]
        bases = styles.find(NS + "cellStyleXfs")
        white = styles.find(NS + "cellXfs")[int(_cell(sheet, "B5").get("s"))].get("fontId")
        xf.set("xfId", _append(bases, "xf", fontId=white))
        if flag is None:
            del xf.attrib["applyFont"]
        else:
            xf.set("applyFont", flag)
    if flag in {None, "1", "true"}:
        assert parse(path, "pins").completeness.complete
        _stored(path)
    else:
        _unresolved(path)


@pytest.mark.parametrize("overlay", ["inline", "shared", "link", "format", "font", "fill"])
def test_each_legible_pair_must_also_survive_the_overlay(tmp_path, overlay):
    path = tmp_path / "overlay.xlsx"
    with _edit(path) as (sheet, parts):
        _saved_style(sheet, parts, "B6", "dark")
        if overlay == "link":
            _link(sheet, "B6", "pins!A1")
        elif overlay in {"inline", "shared"}:
            cell = _cell(sheet)
            _text(cell, parts, "inline", "DIAL-", "A")
            run = cell.find(NS + "is")[-1]
            props = etree.Element(NS + "rPr")
            etree.SubElement(props, NS + "color", rgb=DARK)
            run.insert(0, props)
            if overlay == "shared":
                _share(parts, cell)
        else:
            styles = etree.fromstring(parts[ARC_STYLE])
            if overlay == "format":
                _format(styles.find(NS + "cellXfs")[-1], "[Black]@")
            else:
                dxf = etree.SubElement(etree.SubElement(styles, NS + "dxfs", count="1"), NS + "dxf")
                if overlay == "font":
                    etree.SubElement(etree.SubElement(dxf, NS + "font"), NS + "color", rgb=DARK)
                else:
                    fill = etree.SubElement(dxf, NS + "fill")
                    paper = etree.SubElement(fill, NS + "patternFill", patternType="solid")
                    etree.SubElement(paper, NS + "fgColor", rgb=LIGHT)
                area = etree.SubElement(sheet, NS + "conditionalFormatting", sqref="B6")
                rule = etree.SubElement(
                    area, NS + "cfRule", type="expression", priority="1", dxfId="0"
                )
                etree.SubElement(rule, NS + "formula").text = "TRUE()"
            parts[ARC_STYLE] = etree.tostring(styles)
    _, block = _unresolved(path)
    assert "color" in block.formatting["format_review"]


@pytest.mark.parametrize("mode", ["font", "fill", "text"])
@pytest.mark.parametrize("name,index", [("M38-r1/submission", 1), ("M42-r2/parent-decision", 2)])
def test_obscured_submission_or_historical_selection_is_unusable(tmp_path, mode, name, index):
    path = tmp_path / "selection.xlsx"
    with _edit(path, PINS.parents[1] / f"{name}.xlsx", index) as (sheet, parts):
        _saved_style(sheet, parts, "C2", mode)
    _stored(path, require_visible=False)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


@pytest.mark.parametrize("field", ["reference", "numFmtId", "formatCode"])
def test_number_format_cannot_be_replaced_by_a_child(tmp_path, field):
    path = tmp_path / "index.xlsx"
    with _edit(path) as (sheet, parts):
        _saved_style(sheet, parts, "B6", "text")
        styles = etree.fromstring(parts[ARC_STYLE])
        xf = styles.find(NS + "cellXfs")[-1]
        xf.set("applyNumberFormat", "1")
        fmt = styles.find(NS + "numFmts")[-1]
        if field == "reference":
            xf.set("numFmtId", "0")
            etree.SubElement(xf, NS + "numFmtId").text = "234"
        elif field == "numFmtId":
            xf.set("numFmtId", "0")
            etree.SubElement(fmt, NS + "numFmtId").text = "0"
        else:
            fmt.set("formatCode", "General")
            etree.SubElement(fmt, NS + "formatCode").text = ";;;"
        parts[ARC_STYLE] = etree.tostring(styles)
    with closing(load_workbook(path)) as book:
        assert book.active["B6"].number_format == ";;;"
    _rejected(path)


def test_conditional_format_code_must_also_be_unique(tmp_path):
    path = tmp_path / "conditional.xlsx"
    with _edit(path) as (sheet, parts):
        _mark(sheet, parts, "dxf-format", "B6")
        styles = etree.fromstring(parts[ARC_STYLE])
        fmt = styles.find(f"{NS}dxfs/{NS}dxf/{NS}numFmt")
        fmt.set("formatCode", "General")
        etree.SubElement(fmt, NS + "formatCode").text = ";;;"
        parts[ARC_STYLE] = etree.tostring(styles)
    with closing(load_workbook(path)) as book:
        assert book._differential_styles[0].numFmt.formatCode == ";;;"
    _, block = _unresolved(path)
    assert "conditional number format" in block.formatting["format_review"]


def _knowledge(tmp_path, mode):
    folder = copytree(ANCHORS, tmp_path / "knowledge")
    title, address = ("ConfigAttributes", "G6") if mode == "suffix" else ("Rules", "O2")
    with _native_sheet(folder, title) as (sheet, _, parts):
        _saved_style(sheet, parts, address, mode)
    return folder, title, address


@pytest.mark.parametrize("mode", ["font", "fill", "text", "suffix", "dark"])
def test_authority_requires_legibility_in_both_readers(tmp_path, mode):
    folder, title, address = _knowledge(tmp_path, mode)
    if mode == "dark":
        compile_knowledge(_inputs(folder), directory=folder).validated_snapshot()
    else:
        reason = "format" if mode in {"text", "suffix"} else "color"
        _blocked(folder, title, address, reason)


@pytest.mark.parametrize("mode", ["font", "suffix", "dark"])
def test_service_rechecks_saved_style_before_release(tmp_path, site, mode):
    _, title, address = _knowledge(tmp_path, mode)
    draft = site.request(
        "POST", "/knowledge/imports", 201, key="draft", files=knowledge_files(tmp_path)
    )
    visible = mode == "dark"
    assert draft["releasable"] is visible
    if not visible:
        assert any(i["resolution_target"] == f"{title}!{address}" for i in draft["issues"])
    command = dict(
        import_id=draft["import_id"],
        knowledge_snapshot_id=draft["snapshot_id"],
        reason="Check original saved style",
    )
    site.post("/knowledge/releases", "release", command, 201 if visible else 409)
    [entry] = site.get("/knowledge/imports")["imports"]
    assert (entry["released_import_id"] == draft["import_id"]) is visible


@pytest.mark.parametrize("source", ["row", "column", "row-first"])
@pytest.mark.parametrize("override", [False, True])
def test_active_row_or_column_style_stops_at_an_explicit_override(tmp_path, source, override):
    path = tmp_path / "precedence.xlsx"
    with _edit(path) as (sheet, parts):
        _saved_style(sheet, parts, "A6", "font")
        cell = _cell(sheet, "A6")
        row = cell.getparent()
        style = cell.attrib.pop("s")
        if source == "row":
            row.set("s", style)
            row.set("customFormat", "1")
        else:
            sheet.find(f".//{NS}col[@min='1']").set("style", style)
            if source == "row-first":
                row.set("s", "2")
                row.set("customFormat", "1" if override else "0")
        if override and source != "row-first":
            cell.set("s", "0")
    result = parse(path, "pins")
    assert result.completeness.complete is override
    if override:
        assert assertions_by_cell(result)["A6"].value == "Shelf dial"
        _stored(path)
    else:
        assert assertions_by_cell(result)["A6"].value_state == ValueState.MISSING
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
