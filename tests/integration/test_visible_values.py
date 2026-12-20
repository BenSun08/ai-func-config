"""Review hidden values at their original coordinates without evaluating rules."""

from contextlib import closing
from datetime import date
from shutil import copytree

import pytest
from lxml import etree
from openpyxl import load_workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.formatting.rule import DataBarRule, FormulaRule, IconSetRule
from openpyxl.styles import Color, Font, PatternFill
from openpyxl.styles.numbers import NumberFormat

from busconfig.domain.contracts import ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from tests.integration.test_native_format import X14, XM
from tests.integration.test_native_order_markers import (
    NS,
    PINS,
    _cell,
    _edit,
    _share,
    _stored,
    _unresolved,
)
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs
from tests.unit.test_knowledge_visibility import _edit as _author


def _graphic(kind, show):
    if kind == "data bar":
        return DataBarRule(start_type="min", end_type="max", color="459621", showValue=show)
    return IconSetRule("3Flags", "num", [0, 1, 2], showValue=show)


@pytest.mark.parametrize("kind", ["data bar", "icon set"])
@pytest.mark.parametrize("show", [False, True, None])
def test_conditional_graphic_on_a_native_effective_date(tmp_path, kind, show):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _author(bundle, "Rules") as sheet:
        sheet["E2"].value = date(2025, 1, 1)
        sheet["E2"].number_format = "yyyy-mm-dd"
        sheet.conditional_formatting.add("E2", _graphic(kind, show))
        sheet.conditional_formatting.add("Z1:Z1048576", _graphic(kind, False))
    if show is False:
        assert _blocked(bundle, "Rules", "E2", kind).rules is None
    else:
        snapshot = compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
        assert len(snapshot.contents.rules.rules) == 7


@pytest.mark.parametrize("kind", ["data bar", "icon set"])
@pytest.mark.parametrize("show", [False, True, None])
def test_conditional_graphic_on_zero_keeps_the_raw_number(tmp_path, kind, show):
    path = tmp_path / "zero.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        sheet["B6"].value = 0
        sheet.conditional_formatting.add("B6:B1048576 Z1:Z100", _graphic(kind, show))
        sheet.conditional_formatting.add("Z1:Z1048576", _graphic(kind, False))
        book.save(path)
    parsed = parse(path, "pins")
    block = next(b for b in parsed.source_blocks if b.locator.cells == ("B6",))
    assert block.locator.sheet == "pins" and block.raw_text == "0"
    assert block.locator.text_span.end == 1
    values = assertions_by_cell(parsed)
    assert values["D6"].value == "DIAL-B"
    if show is False:
        assert not parsed.completeness.complete
        assert block.effective_status == "UNRESOLVED"
        assert kind in block.formatting["format_review"]
        assert values["B6"].value_state == ValueState.MISSING
        assert any(i.code == "PARSE_INCOMPLETE" and i.severity == "BLOCKING" for i in parsed.issues)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
        _stored(path, require_visible=False)
    else:
        assert parsed.completeness.complete
        assert type(values["B6"].value) is int and values["B6"].value == 0
        _stored(path)


@pytest.mark.parametrize("tag", ["dataBar", "iconSet"])
def test_extension_graphic_on_a_later_target_list(tmp_path, tag):
    path = tmp_path / "extension.xlsx"
    with _edit(path) as (sheet, _):
        ext = etree.SubElement(
            etree.SubElement(sheet, NS + "extLst"),
            NS + "ext",
            uri="{78C0D931-6437-407D-A8EE-F0AAD7539E65}",
        )
        group = etree.SubElement(ext, X14 + "conditionalFormattings")
        region = etree.SubElement(group, X14 + "conditionalFormatting")
        rule = etree.SubElement(region, X14 + "cfRule", type=tag, priority="1")
        etree.SubElement(rule, X14 + tag, showValue="false")
        for area in ["Z99", "B6"]:
            etree.SubElement(region, XM + "sqref").text = area
    _, block = _unresolved(path)
    assert "hides the value" in block.formatting["format_review"]


def _paint(cell, ink, paper):
    cell.font = Font(color=ink)
    cell.fill = PatternFill("solid", fgColor=paper) if paper else PatternFill()


@pytest.mark.parametrize(
    "ink,paper",
    [
        ("FFFFFF", None),
        ("FFFFFFFF", "FFFFFF"),
        ("FF000000", "FF000000"),
        ("000000", "000000"),
        ("FF176BAD", "176bad"),
        (Color(indexed=9), None),
        (Color(theme=0), None),
        (Color(theme=4), Color(theme=4)),
    ],
)
def test_hidden_identifier_stays_unresolved_in_the_order(tmp_path, ink, paper):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        _paint(book.active["B6"], ink, paper)
        book.save(path)
    result, block = _unresolved(path)
    assert "font color" in block.formatting["format_review"]
    assert assertions_by_cell(result)["D6"].value == "DIAL-B"


@pytest.mark.parametrize("kind", ["solid", "white", "rich", "conditional"])
def test_hidden_review_state_cannot_publish(tmp_path, kind):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _author(bundle, "Rules") as sheet:
        cell = sheet["O2"]
        assert cell.value == "CONFIRMED"
        if kind == "solid":
            _paint(cell, "FF000000", "FF000000")
        elif kind == "white":
            # The original authoring row has a very light solid fill.
            cell.font = Font(color="FFFFFF")
        elif kind == "rich":
            cell.value = CellRichText("CONFIRM", TextBlock(InlineFont(color="FFFFFF"), "ED"))
        else:
            sheet.conditional_formatting.add(
                "O2",
                FormulaRule(
                    formula=["FALSE()"],
                    font=Font(color="382921"),
                    fill=PatternFill("solid", fgColor="382921"),
                ),
            )
    assert _blocked(bundle, "Rules", "O2", "font color").rules is None


def test_hidden_attribute_is_local_to_the_original_row(tmp_path):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _author(bundle, "ConfigAttributes") as sheet:
        _paint(sheet["H2"], "159364", "159364")
    draft = _blocked(bundle, "ConfigAttributes", "H2", "font color")
    assert {a.sheet_locator.cells[0] for a in draft.attributes.assertions} == {
        "A3",
        "A4",
        "A5",
        "A6",
    }


def test_partially_hidden_rich_text_still_counts_as_a_duplicate(tmp_path):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _author(bundle, "ConfigAttributes") as sheet:
        sheet.append([cell.value for cell in sheet[2]])
        address = f"H{sheet.max_row}"
        sheet[address].value = CellRichText("CONFIRM", TextBlock(InlineFont(color="FFFFFF"), "ED"))
    draft = _blocked(bundle, "ConfigAttributes", address, "font color")
    assert any(i.code == "DUPLICATE_ATTRIBUTE" for i in draft.issues)
    assert all("H2" not in a.sheet_locator.cells for a in draft.attributes.assertions)


def test_inherited_style_and_explicit_override(tmp_path):
    path = tmp_path / "row.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        sheet.row_dimensions[6].font = Font(color="FFFFFF")
        sheet["B6"]._style = None
        _paint(sheet["C6"], "FFFFFF", "184855")
        book.save(path)
    result, block = _unresolved(path)
    assert "inherited" in block.formatting["format_review"]
    assert assertions_by_cell(result)["C6"].value == "Reed collar"


@pytest.mark.parametrize("mode", ["default", "base", "base-dark"])
def test_white_text_uses_the_referenced_background(tmp_path, mode):
    path = tmp_path / "inherited.xlsx"
    with _edit(path) as (sheet, parts):
        styles = etree.fromstring(parts["xl/styles.xml"])
        xfs = styles.find(NS + "cellXfs")
        header = xfs[int(_cell(sheet, "B5").get("s"))]
        if mode == "default":
            xfs[0].set("fontId", header.get("fontId"))
            del _cell(sheet).attrib["s"]
        else:
            bases = styles.find(NS + "cellStyleXfs")
            etree.SubElement(
                bases, NS + "xf", fontId=header.get("fontId"), fillId=header.get("fillId")
            )
            bases.set("count", str(len(bases)))
            etree.SubElement(
                xfs,
                NS + "xf",
                xfId=str(len(bases) - 1),
                fontId="0",
                applyFont="0",
                fillId="0",
                applyFill="0" if mode == "base-dark" else "1",
            )
            xfs.set("count", str(len(xfs)))
            _cell(sheet).set("s", str(len(xfs) - 1))
        parts["xl/styles.xml"] = etree.tostring(styles)
    if mode == "base-dark":
        assert parse(path, "pins").completeness.complete
        _stored(path)
    else:
        _, block = _unresolved(path)
        assert "font color" in block.formatting["format_review"]


@pytest.mark.parametrize("paper,visible", [("949494", True), ("959595", False)])
def test_white_text_contrast_boundary(tmp_path, paper, visible):
    # The two nearest gray levels straddle 3:1 contrast with white.
    path = tmp_path / "contrast.xlsx"
    with closing(load_workbook(PINS)) as book:
        _paint(book.active["B6"], "FFFFFF", paper)
        book.save(path)
    if visible:
        assert parse(path, "pins").completeness.complete
        _stored(path)
    else:
        _unresolved(path)


def test_shared_rich_text_color_is_checked_at_the_cell(tmp_path):
    path = tmp_path / "shared.xlsx"
    with _edit(path) as (sheet, parts):
        cell = _cell(sheet)
        inline = cell.find(NS + "is")
        inline.remove(inline.find(NS + "t"))
        for content, rgb in (("DIAL-", "FFC92828"), ("A", "FFFFFFFF")):
            run = etree.SubElement(inline, NS + "r")
            etree.SubElement(etree.SubElement(run, NS + "rPr"), NS + "color", rgb=rgb)
            etree.SubElement(run, NS + "t").text = content
        _share(parts, cell)
    _, block = _unresolved(path)
    assert "font color" in block.formatting["format_review"]


def test_legible_color_does_not_imply_deletion(tmp_path):
    path = tmp_path / "visible.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        _paint(sheet["B6"], "FFFFFF", "184855")
        _paint(sheet["C6"], "FF0000", None)
        _paint(sheet["D6"], "216FA0", "FFFFFF")
        sheet.conditional_formatting.add(
            "B6",
            FormulaRule(
                formula=["1=1"],
                font=Font(color="FFFFFF"),
                fill=PatternFill("solid", fgColor="132134"),
            ),
        )
        book.save(path)
    result = parse(path, "pins")
    assert result.completeness.complete
    assert assertions_by_cell(result)["B6"].value == "DIAL-A"
    _stored(path)
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _author(bundle, "Rules") as sheet:
        _paint(sheet["O2"], "FFFFFF", "184855")
        sheet["O2"].value = CellRichText("CONFIRM", TextBlock(InlineFont(color="FFFFFF"), "ED"))
        sheet["O3"].font = Font(color="FF0000")
    compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()


@pytest.mark.parametrize("code", ["yy/mm/dd@", "yyyy/mm/dd@"])
def test_date_and_text_in_one_section_can_change_a_current_identifier(tmp_path, code):
    path = tmp_path / "copied-format.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        sheet["B6"].number_format = code
        sheet["C6"].value = date(2026, 1, 6)
        sheet["C6"].number_format = code
        book.save(path)
    parsed, block = _unresolved(path)
    assert "date format" in block.formatting["format_review"]
    native_date = next(b for b in parsed.source_blocks if b.locator.cells == ("C6",))
    assert native_date.raw_text.startswith("2026-01-06")
    assert native_date.effective_status == "UNRESOLVED"
    assert "number format" in native_date.formatting["format_review"]


@pytest.mark.parametrize("code", ["yy/mm/dd@", "yyyy/mm/dd@"])
def test_copied_date_format_cannot_change_a_review_state(tmp_path, code):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _author(bundle, "Rules") as sheet:
        sheet["O2"].number_format = code
    assert _blocked(bundle, "Rules", "O2", "date format").rules is None


@pytest.mark.parametrize("code", ["yyyy-mm-dd;@", "yyyy-mm-dd", "General", "@"])
def test_separate_date_and_text_sections_preserve_identifiers(tmp_path, code):
    path = tmp_path / "text.xlsx"
    with closing(load_workbook(PINS)) as book:
        book.active["B6"].number_format = code
        book.save(path)
    parsed = parse(path, "pins")
    assert parsed.completeness.complete and assertions_by_cell(parsed)["B6"].value == "DIAL-A"
    _stored(path)
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _author(bundle, "Rules") as sheet:
        sheet["O2"].number_format = code
        sheet["E2"].value = date(2025, 1, 1)
        sheet["E2"].number_format = "yy/mm/dd;@"
    compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()


@pytest.mark.parametrize("kind", ["s", "str", "inlineStr"])
def test_mixed_time_format_checks_native_text_representations(tmp_path, kind):
    source, path = tmp_path / "source.xlsx", tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        book.active["B6"].number_format = "h:mm:ss@"
        book.save(source)
    with _edit(path, source) as (sheet, parts):
        cell = _cell(sheet)
        if kind == "s":
            _share(parts, cell)
        elif kind == "str":
            cell.remove(cell.find(NS + "is"))
            cell.set("t", kind)
            etree.SubElement(cell, NS + "v").text = "DIAL-A"
    _, block = _unresolved(path)
    assert "date format" in block.formatting["format_review"]


def _mixed_date_rule():
    rule = FormulaRule(formula=["FALSE()"])
    rule.dxf.numFmt = NumberFormat(numFmtId=225, formatCode="yy/mm/dd@")
    return rule


@pytest.mark.parametrize("source", ["column", "row", "condition"])
def test_mixed_date_style_applies_to_inherited_and_conditional_text(tmp_path, source):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        sheet["B6"]._style = sheet["C6"]._style = None
        sheet["C6"].value = 0
        if source == "condition":
            sheet.conditional_formatting.add("B6:C1048576", _mixed_date_rule())
        elif source == "column":
            for column in ("B", "C"):
                sheet.column_dimensions[column].number_format = "yy/mm/dd@"
        else:
            sheet.row_dimensions[6].number_format = "yy/mm/dd@"
        book.save(path)
    parsed, block = _unresolved(path)
    assert "date format" in block.formatting["format_review"]
    numeric = next(b for b in parsed.source_blocks if b.locator.cells == ("C6",))
    assert "format_review" not in numeric.formatting


@pytest.mark.parametrize("source", ["column", "row", "condition", "condition-both"])
def test_mixed_date_rule_checks_authoritative_text_and_dates(tmp_path, source):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _author(bundle, "Rules") as sheet:
        sheet["E2"].value = date(2025, 1, 1)
        sheet["O2"]._style = None
        if source in {"condition", "condition-both"}:
            target = "O2" if source == "condition" else "E2 O2"
            sheet.conditional_formatting.add(target, _mixed_date_rule())
        elif source == "column":
            sheet.column_dimensions["O"].number_format = "yy/mm/dd@"
        else:
            sheet.row_dimensions[2].number_format = "yy/mm/dd@"
    if source == "condition-both":
        assert _blocked(bundle, "Rules", "E2", "conditional number format").rules is None
    else:
        assert _blocked(bundle, "Rules", "O2", "date format").rules is None


def _paint_conditional(sheet, address, field, visible):
    cell = sheet[address]
    blue = "213456"
    ink = "FF0000" if visible else blue
    if field == "fill":
        cell.font = Font(color=ink)
        rule = FormulaRule(formula=["1=1"], fill=PatternFill("solid", fgColor=blue))
    else:
        # The unconditional style is also legible if the formula does not apply.
        cell.font = Font(color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=blue)
        rule = FormulaRule(formula=["1=1"], font=Font(color=ink))
    sheet.conditional_formatting.add(address, rule)


@pytest.mark.parametrize("field", ["font", "fill"])
@pytest.mark.parametrize("visible", [False, True])
def test_conditional_color_compares_the_actual_cell_pair(tmp_path, field, visible):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        _paint_conditional(sheet, "B6", field, visible)
        _paint_conditional(sheet, "Z3", field, False)
        book.save(path)
    if visible:
        assert parse(path, "pins").completeness.complete
        _stored(path)
    else:
        _, block = _unresolved(path)
        assert "font color" in block.formatting["format_review"]


@pytest.mark.parametrize("field", ["font", "fill"])
@pytest.mark.parametrize("visible", [False, True])
def test_conditional_color_on_review_state_only(tmp_path, field, visible):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _author(bundle, "Rules") as sheet:
        _paint_conditional(sheet, "O2", field, visible)
    if visible:
        assert compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    else:
        assert _blocked(bundle, "Rules", "O2", "font color").rules is None


@pytest.mark.parametrize("ink,fill", [(None, "000000"), ("FFFFFE", "FFFFFF"), ("030303", "040404")])
def test_barely_distinguishable_text_requires_review(tmp_path, ink, fill):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        cell = book.active["B6"]
        cell.font = Font(bold=True, color=ink)
        cell.fill = PatternFill("solid", fgColor=fill)
        book.save(path)
    _unresolved(path)


@pytest.mark.parametrize("kind", ["static", "conditional", "override"])
def test_part_of_a_word_can_be_hidden_by_an_inherited_or_conditional_fill(tmp_path, kind):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        fill = PatternFill("solid", fgColor="B71922")
        if kind == "conditional":
            # Black is legible against a middle gray, as is the gray run on white.
            fill = PatternFill("solid", fgColor="808080")
            sheet.conditional_formatting.add("B6", FormulaRule(formula=["1=1"], fill=fill))
        else:
            sheet.row_dimensions[6].font = Font(color="FFFFFF")
            sheet.row_dimensions[6].fill = fill
            if kind == "static":
                sheet["B6"]._style = None
        sheet["B6"].value = CellRichText("DIAL-", TextBlock(InlineFont(color=fill.fgColor), "A"))
        book.save(path)
    if kind == "override":
        # An explicit cell style suppresses the inherited row background.
        _stored(path)
        return
    _, block = _unresolved(path)
    assert "font color" in block.formatting["format_review"]


def test_color_overlays_charge_real_positions_with_a_combined_work_limit(tmp_path):
    from busconfig.domain.contracts import ArchiveLimits
    from busconfig.ingest.xlsx_parser import check_stored_workbook

    path = tmp_path / "overlay.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        for last in range(24, 36):
            sheet.conditional_formatting.add(
                f"B1:B{last}", FormulaRule(formula=["1=1"], font=Font(color="E60000"))
            )
        book.save(path)
    check_stored_workbook(path.read_bytes(), ArchiveLimits(), require_visible=False)
    with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
        check_stored_workbook(
            path.read_bytes(), ArchiveLimits(max_worksheet_cells=120), require_visible=False
        )
