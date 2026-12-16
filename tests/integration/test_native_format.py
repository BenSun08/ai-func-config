"""Check the original style definitions before a scalar reader can hide them."""

from contextlib import closing
from datetime import date, datetime, time
from shutil import copytree

import pytest
from lxml import etree
from openpyxl import load_workbook

from busconfig.domain.contracts import ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from tests.integration.test_native_order_markers import (
    NS,
    PINS,
    _cell,
    _edit,
    _stored,
    _unresolved,
)
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs, _native_sheet

X14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
XM = "{http://schemas.microsoft.com/office/excel/2006/main}"


def _append(group, name, **attributes):
    index = str(len(group))
    etree.SubElement(group, NS + name, **attributes)
    group.set("count", str(len(group)))
    return index


def _style(parts, kind):
    styles = etree.fromstring(parts["xl/styles.xml"])
    fonts = styles.find(NS + "fonts")
    xfs = styles.find(NS + "cellXfs")
    if kind == "strike":
        font = _append(fonts, "font")
        etree.SubElement(fonts[-1], NS + "strike")
        etree.SubElement(fonts[-1], NS + "strike", val="false")
        index = _append(xfs, "xf", fontId=font)
    else:
        formats = styles.find(NS + "numFmts")
        code = '0;0;0;"DIAL-B"' if kind == "literal" else ";;;"
        _append(formats, "numFmt", numFmtId="221", formatCode=code)
        if kind == "duplicate":
            _append(formats, "numFmt", numFmtId="221", formatCode="@")
        if kind == "base":
            base = _append(styles.find(NS + "cellStyleXfs"), "xf", numFmtId="221")
            index = _append(xfs, "xf", xfId=base, applyNumberFormat="0")
        elif kind == "default":
            xfs[0].set("numFmtId", "221")
            index = "0"
        else:
            index = _append(xfs, "xf", numFmtId="221")
    parts["xl/styles.xml"] = etree.tostring(styles)
    return index


def _condition(sheet, kind, address):
    ext = etree.SubElement(
        etree.SubElement(sheet, NS + "extLst"),
        NS + "ext",
        uri="{78C0D931-6437-407D-A8EE-F0AAD7539E65}",
    )
    group = etree.SubElement(ext, X14 + "conditionalFormattings")
    region = etree.SubElement(group, X14 + "conditionalFormatting")
    rule = etree.SubElement(region, X14 + "cfRule", type="expression", priority="1")
    etree.SubElement(rule, XM + "f").text = "1=0"
    dxf = etree.SubElement(rule, X14 + "dxf")
    if kind == "x14-strike":
        etree.SubElement(etree.SubElement(dxf, NS + "font"), NS + "strike")
    else:
        etree.SubElement(dxf, NS + "numFmt", numFmtId="223", formatCode=";;;")
    for area in ("Z99:Z105", address, "Y8"):
        etree.SubElement(region, XM + "sqref").text = area


def _mark(sheet, parts, kind, address):
    if kind.startswith("x14"):
        _condition(sheet, kind, address)
    elif kind.startswith("dxf"):
        styles = etree.fromstring(parts["xl/styles.xml"])
        dxfs = etree.SubElement(styles, NS + "dxfs")
        index = _append(dxfs, "dxf")
        if kind == "dxf-strike":
            font = etree.SubElement(dxfs[0], NS + "font")
            etree.SubElement(font, NS + "strike", val="1")
            etree.SubElement(font, NS + "strike", val="0")
        else:
            etree.SubElement(dxfs[0], NS + "numFmt", numFmtId="222", formatCode=";;;")
        parts["xl/styles.xml"] = etree.tostring(styles)
        region = etree.SubElement(sheet, NS + "conditionalFormatting", sqref=address)
        rule = etree.SubElement(region, NS + "cfRule", type="expression", priority="1", dxfId=index)
        etree.SubElement(rule, NS + "formula").text = "FALSE()"
    else:
        cell = _cell(sheet, address)
        index = _style(parts, kind)
        if kind in {"default", "row", "column"}:
            del cell.attrib["s"]
            if kind == "row":
                cell.getparent().set("s", index)
            elif kind == "column":
                sheet.find(f".//{NS}col[@min='2']").set("style", index)
        else:
            cell.set("s", index)


@pytest.mark.parametrize(
    "kind",
    [
        "hide",
        "literal",
        "duplicate",
        "strike",
        "base",
        "default",
        "row",
        "column",
        "x14-strike",
        "x14-format",
        "dxf-strike",
        "dxf-format",
    ],
)
def test_obscured_native_value_stays_in_the_draft_with_its_locator(tmp_path, kind):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (sheet, parts):
        _mark(sheet, parts, kind, "B6")
        # Isolate B6 and, for a column default, B4. Otherwise the title
        # followers inherit the same obscuring format as the data cell.
        if kind in {"default", "column"}:
            for anchor, followers in (
                ("A1", ("E1", "D1", "C1", "B1") if kind == "default" else ("B1",)),
                ("A4", ("C4", "B4") if kind == "default" else ()),
            ):
                first = _cell(sheet, anchor)
                for position in followers:
                    first.addnext(etree.Element(NS + "c", r=position, s=first.get("s")))
    result, target = _unresolved(path)
    assert ("strike" if "strike" in kind else "format") in target.formatting["format_review"]
    # The column style also reaches the unstyled B4 in the merged scope band.
    assert target.formatting["scope_text"] == "CURRENT_ORDER"
    assert target.formatting["statement_scope"] == (None if kind == "column" else "CURRENT_ORDER")
    observed = assertions_by_cell(result)
    assert observed["D6"].statement_scope == "HISTORICAL_REFERENCE"
    assert observed["D6"].value == "DIAL-B"
    assert observed["E6"].value == "spare input"


@pytest.mark.parametrize(
    "kind,affected,unmapped",
    [
        ("column", {"B1", "B4", "B6"}, {"B"}),
        ("default", {"B1", "C1", "D1", "E1", "B4", "C4", "B6"}, {"B", "C"}),
    ],
)
def test_inherited_format_also_reaches_the_merged_revision_title(
    tmp_path, kind, affected, unmapped
):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (sheet, parts):
        _mark(sheet, parts, kind, "B6")
    result, target = _unresolved(path)
    assert set(result.completeness.unsupported_regions) == {f"pins!{a}" for a in affected}
    assert set(result.completeness.unmapped_columns) == {f"pins!{c}" for c in unmapped}
    assert target.formatting["scope_text"] == "CURRENT_ORDER"
    assert target.formatting["statement_scope"] is None
    assert "inherited number format" in target.formatting["format_review"]
    assert not result.assertions
    blocks = {b.locator.cells[0]: b for b in result.source_blocks}
    assert set(blocks) == {"A6", "B6", "C6", "D6", "E6"}
    assert all(b.effective_status == "UNRESOLVED" for b in blocks.values())
    assert blocks["D6"].formatting["statement_scope"] == "HISTORICAL_REFERENCE"
    assert blocks["D6"].raw_text == "DIAL-B"
    assert blocks["E6"].formatting["statement_scope"] == "PLANNED_USE"
    assert blocks["E6"].raw_text == "spare input"


@pytest.mark.parametrize(
    "title,address,kind",
    [
        ("Rules", "O2", "literal"),
        ("Rules", "G1", "hide"),
        ("Rules", "O2", "strike"),
        ("Rules", "G2", "dxf-strike"),
        ("AttributeDefinitions", "G2", "base"),
        ("ConfigAttributes", "H2", "x14-strike"),
        ("ConfigAttributes", "H2", "x14-format"),
        ("ConfigAttributes", "H2", "dxf-format"),
        ("ConfigAttributes", "H2", "hide"),
    ],
)
def test_authoring_review_keeps_the_native_target_and_unaffected_rows(
    tmp_path, title, address, kind
):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(bundle, title) as (sheet, _, parts):
        _mark(sheet, parts, kind, address)
    draft = _blocked(bundle, title, address, "strike" if "strike" in kind else "format")
    if title == "Rules":
        assert draft.rules is None
    elif title == "ConfigAttributes":
        assert {a.sheet_locator.cells[0] for a in draft.attributes.assertions} == {
            "A3",
            "A4",
            "A5",
            "A6",
        }
    else:
        assert all(d.attribute_code != "mechanism" for d in draft.attributes.definitions)


@pytest.mark.parametrize(
    "code", [";;;", '0;0;0;"@"', r"0;0;0;\@", '0;0;0;"DIAL-B"@', '0";";0;0;""']
)
def test_text_placeholders_must_not_be_escaped_or_replaced(tmp_path, code):
    path = tmp_path / "formatted.xlsx"
    with closing(load_workbook(PINS)) as book:
        book.active["B6"].number_format = code
        book.save(path)
    _unresolved(path)


@pytest.mark.parametrize(
    "code",
    [
        '0;[Red]-0;"";@',
        "0;0;#;@",
        "0;0;?;@",
        "0;0;@;@",
        "0;0;[Blue]@;@",
        "#",
        "?",
        "##;0",
        "0;0;##.##;@",
        "[=0]#;0;0;@",
        r"0;0;\0#;@",
        '0;0;"1"#;@',
        "[Red]#;0",
        "0;[<=0]?;0;@",
    ],
)
def test_zero_hidden_by_a_numeric_section_remains_unknown(tmp_path, code):
    path = tmp_path / "zero.xlsx"
    with closing(load_workbook(PINS)) as book:
        cell = book.active["B6"]
        cell.value = 0
        cell.number_format = code
        book.save(path)
    result = parse(path, "pins")
    assert not result.completeness.complete
    target = next(b for b in result.source_blocks if b.locator.cells == ("B6",))
    assert target.raw_text == "0" and target.effective_status == "UNRESOLVED"
    assert assertions_by_cell(result)["B6"].value_state == ValueState.MISSING
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


@pytest.mark.parametrize(
    "code",
    [
        "0;0;0;@",
        "#;#;0;@",
        "0;0;General;@",
        "0;0;#0;@",
        "#,##0.000",
        "@",
        "0;@",
        "# ?/?",
        "[Red]#;0;0;@",
        "0;[Red]#",
    ],
)
def test_normal_numbers_text_and_unreferenced_styles_are_inert(tmp_path, code):
    source, path = tmp_path / "visible.xlsx", tmp_path / "unchanged.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        sheet["B6"].number_format = '0";kg";[Red]-0;0;@'
        sheet["C6"].value = 0
        sheet["C6"].number_format = code
        sheet["D6"].number_format = "@"
        sheet["E6"].value = False
        book.save(source)
    with _edit(path, source) as (sheet, parts):
        _style(parts, "strike")
        _style(parts, "hide")
        _condition(sheet, "x14-format", "Z1:Z1048576")
    _stored(path)
    result = parse(path, "pins")
    assert result.completeness.complete
    values = assertions_by_cell(result)
    assert values["B6"].value == "DIAL-A"
    assert type(values["C6"].value) is int and values["C6"].value == 0
    assert values["E6"].value is False


@pytest.mark.parametrize(
    "value,code,raw,visible",
    [
        (date(2026, 1, 6), "yyyy-mm-dd", "2026-01-06", True),
        (date(2026, 1, 6), "yy/mm/dd@", "2026-01-06", False),
        (date(2026, 1, 6), "yy/mm/dd;@", "2026-01-06", True),
        (time(9, 15, 30), "h:mm:ss@", "09:15:30", False),
        (time(9, 15, 30), "h:mm:ss;@", "09:15:30", True),
        (datetime(2026, 1, 6, 9, 15), "yyyy-mm-dd hh:mm;@", "2026-01-06 09:15", True),
    ],
)
def test_a_date_keeps_the_existing_native_type_policy(tmp_path, value, code, raw, visible):
    path = tmp_path / "dated.xlsx"
    with closing(load_workbook(PINS)) as book:
        book.active["B6"].value = value
        book.active["B6"].number_format = code
        book.save(path)
    block = next(b for b in parse(path, "pins").source_blocks if b.locator.cells == ("B6",))
    assert block.raw_text.startswith(raw)
    if visible:
        _stored(path)
        assert "format_review" not in block.formatting
    else:
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
        assert "number format" in block.formatting["format_review"]


def test_authoring_style_without_a_reference_does_not_block_publication(tmp_path):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(bundle, "Rules") as (sheet, _, parts):
        _style(parts, "strike")
        _style(parts, "hide")
        _condition(sheet, "x14-strike", "Y2")
    snapshot = compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    assert len(snapshot.contents.rules.rules) == 7


@pytest.mark.parametrize("value,hidden", [(0, True), (False, False), ("0", False), (1, False)])
def test_sheet_view_may_hide_numeric_zero_only(tmp_path, value, hidden):
    path = tmp_path / "zero-view.xlsx"
    with closing(load_workbook(PINS)) as book:
        book.active.sheet_view.showZeros = False
        book.active["B6"].value = value
        book.save(path)
    result = parse(path, "pins")
    assertion = assertions_by_cell(result)["B6"]
    if hidden:
        assert not result.completeness.complete
        block = next(b for b in result.source_blocks if b.locator.cells == ("B6",))
        assert "zero" in block.formatting["format_review"]
        assert block.raw_text == "0" and block.effective_status == "UNRESOLVED"
        assert assertion.value_state == ValueState.MISSING
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
    else:
        _stored(path)
        assert type(assertion.value) is type(value) and assertion.value == value
        assert result.completeness.complete


def test_authoring_view_may_hide_numeric_zero(tmp_path):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(bundle, "Rules") as (sheet, _, _):
        sheet.find(f".//{NS}sheetView").set("showZeros", "0")
        cell = _cell(sheet, "G2")
        cell[:] = []
        cell.set("t", "n")
        etree.SubElement(cell, NS + "v").text = "0"
    _blocked(bundle, "Rules", "G2", "zero")
