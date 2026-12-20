"""Bind reviewed evidence to the display of its own native value and location."""

from contextlib import closing
from shutil import copytree

import pytest
from openpyxl import load_workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Color, Font, GradientFill, PatternFill
from openpyxl.styles.numbers import NumberFormat

from busconfig.domain.contracts import ArchiveLimits, ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import check_stored_workbook
from busconfig.knowledge.snapshots import compile_knowledge
from busconfig.orders.native import inspect_order_sources
from tests.integration.test_native_order_markers import PINS, _stored, _unresolved
from tests.integration.test_native_profiles import SWITCH, workbook
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs
from tests.unit.test_knowledge_visibility import _edit as author


def _paint(cell, code, paper, ink):
    cell.number_format = code
    cell.font = Font(color=ink)
    cell.fill = PatternFill("solid", fgColor=paper)


@pytest.fixture(params=["order", "knowledge"])
def text_input(request, tmp_path):
    def check(edit, *, reason=None, rich=False):
        if request.param == "knowledge":
            bundle = copytree(ANCHORS, tmp_path / "knowledge")
            with author(bundle, "Rules") as sheet:
                edit(sheet, "O2")
            if reason:
                assert _blocked(bundle, "Rules", "O2", reason).rules is None
            else:
                compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
            return
        path = tmp_path / "pins.xlsx"
        with closing(load_workbook(PINS)) as book:
            edit(book.active, "B6")
            book.save(path)
        if reason:
            _, block = _unresolved(path)
            assert reason in block.formatting["format_review"]
        else:
            _stored(path)
            parsed = parse(path, "pins")
            if rich:
                # The ordinary order profile still requires review for any rich text.
                block = next(b for b in parsed.source_blocks if b.locator.cells == ("B6",))
                assert (
                    block.formatting["format_review"] == "effective text requires formatting review"
                )
            else:
                assert parsed.completeness.complete
                assert assertions_by_cell(parsed)["B6"].value == "DIAL-A"

    return check


@pytest.mark.parametrize(
    "code,paper,ink,visible",
    [
        ("[Red]@", "FF0000", "000000", False),
        ("0;0;0;[Black]@", "000000", "FFFFFF", False),
        ("0;0;0;[Red]General", "FF0000", "000000", False),
        ("0;0;0;[Blue]@", "0000FF", "FFFFFF", False),
        ("0;0;0;[Yellow]@", "FFFFFF", "000000", False),
        ("[cYaN]@", "FFFFFF", "000000", False),
        ("[Green]@", "00FF00", "000000", False),
        ("[Magenta]@", "FF00FF", "000000", False),
        ("[Red]@", "FFFFFF", "000000", True),
        ("[Yellow]@", "232323", "FFFFFF", True),
        ("[Red]0;0;0;@", "FF0000", "000000", True),
        ('0"1"', "FFFFFF", "000000", True),
    ],
)
def test_format_ink_uses_the_text_section_and_saved_background(
    text_input, code, paper, ink, visible
):
    text_input(
        lambda sheet, address: _paint(sheet[address], code, paper, ink),
        reason=None if visible else "font color",
    )


@pytest.mark.parametrize("code", ["@@", "0;0;0;@@", "0;0;0;*Z@", '0;0;0;@"ED"'])
def test_display_must_not_change_or_repeat_a_text_token(text_input, code):
    text_input(
        lambda sheet, address: setattr(sheet[address], "number_format", code),
        reason="number format",
    )


@pytest.mark.parametrize(
    "mode,visible",
    [
        ("light", False),
        ("dark", False),
        ("pale", False),
        ("accent", False),
        ("rich", False),
        ("overlay", False),
        ("pattern", False),
        ("gradient", False),
        ("dark-on-white", True),
        ("light-on-black", True),
        ("saturated", True),
    ],
)
def test_saved_tint_can_hide_a_value_or_its_last_characters(text_input, mode, visible):
    def edit(sheet, address):
        cell = sheet[address]
        _paint(cell, "General", "FFFFFF", "000000")
        white = Color(theme=1, tint=1)
        if mode == "light":
            cell.font = Font(color=white)
        elif mode == "dark":
            cell.fill = PatternFill("solid", fgColor=Color(theme=0, tint=-1))
        elif mode == "pale":
            cell.font = Font(color=Color(rgb="000000", tint=0.85))
        elif mode == "accent":
            cell.font = Font(color=Color(theme=4, tint=0.8))
        elif mode == "rich":
            value = cell.value
            cell.value = CellRichText(value[:-2], TextBlock(InlineFont(color=white), value[-2:]))
        elif mode == "overlay":
            sheet.conditional_formatting.add(
                address, FormulaRule(formula=["1=1"], font=Font(color=white))
            )
        elif mode == "pattern":
            cell.fill = PatternFill("lightGrid", fgColor="FFFFFF", bgColor="FFFFFF")
            cell.font = Font(color="FFFFFF")
        elif mode == "gradient":
            cell.fill = GradientFill(stop=("000000", "010101"))
        elif mode == "dark-on-white":
            cell.font = Font(color=Color(theme=1, tint=0.2))
        elif mode == "light-on-black":
            cell.font = Font(color=white)
            cell.fill = PatternFill("solid", fgColor="000000")
        else:
            cell.font = Font(color=Color(theme=4, tint=-0.65))

    text_input(edit, reason=None if visible else "font color")


@pytest.mark.parametrize("visible", [True, False])
def test_a_complete_conditional_pair_can_erase_just_the_last_run(text_input, visible):
    def edit(sheet, address):
        cell = sheet[address]
        text = cell.value
        _paint(cell, "General", "FFFFFF", "000000")
        run = TextBlock(InlineFont(color="245B8E"), text[-2:])
        cell.value = CellRichText(text[:-2], run)
        rule = FormulaRule(
            formula=["1=1"],
            font=Font(color="000000" if visible else "FFFFFF"),
            fill=PatternFill("solid", fgColor="FFFFFF" if visible else "245B8E"),
        )
        sheet.conditional_formatting.add(address, rule)

    text_input(edit, rich=True, reason=None if visible else "font color")


@pytest.mark.parametrize(
    "code,visible",
    [
        ("0,", False),
        ('0"1"', False),
        ('"- "0" ms"', False),
        (r"0\1", False),
        ("0%", False),
        ("0;0;0;@", True),
        ("[Red]@", True),
        ("#,##0.00", True),
    ],
)
def test_physical_count_must_still_display_the_original_two(tmp_path, release, code, visible):
    def edit(sheet):
        sheet["F4"].number_format = code

    source = workbook(tmp_path, "switches", SWITCH, edit=edit)
    order, (parsed,) = inspect_order_sources([source], release)
    block = next(b for b in parsed.source_blocks if b.locator.cells == ("F4",))
    assert block.raw_text == "2" and block.locator.sheet == "switches"
    assert parsed.completeness.complete is visible
    values = [f.value for f in order.facts if f.property == "positions"]
    path = tmp_path / "switches.xlsx"
    if visible:
        assert values == [2]
        _stored(path)
    else:
        assert 2 not in values
        assert block.effective_status == "UNRESOLVED"
        assert "number format" in block.formatting["format_review"]
        _stored(path, require_visible=False)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


@pytest.mark.parametrize(
    "code,visible",
    [('0"1"', False), ('0;-0;"1"0;@', False), ("0;-0;0;@", True), ("#,##0.000", True)],
)
def test_zero_time_has_to_survive_the_selected_numeric_section(tmp_path, code, visible):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with author(bundle, "ConfigAttributes") as sheet:
        assert sheet["G6"].value == 0
        sheet["G6"].number_format = code
    if visible:
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    else:
        draft = _blocked(bundle, "ConfigAttributes", "G6", "number format")
        assert all("G6" not in a.sheet_locator.cells for a in draft.attributes.assertions)


@pytest.mark.parametrize(
    "value,code,visible",
    [
        (2, '0;-0;"1"0;@', True),
        (2, "-0;-0;0;@", False),
        (2, "#,##0,", False),
        (2, "0.0,", False),
        (2, "0*1", False),
        (2, "0+0", False),
        (2, "0;[Red]-0;0;@", True),
        (2, "0;0;0;[Red]@", True),
        (2, "[Red]0;0;0;@", False),
        (-2, "0;[Red]-0;0;@", False),
        (-2, "0;0;0;@", False),
        (-2, "0;#;0;@", False),
        (-2, "0;@;0;@", False),
        (-2, "0;-0;0;@", True),
        (-2, "#,##0", True),
        (0, "[Red]0;-0;0;@", True),
        (0, "0;-0;[Red]0;@", False),
        (0, "0;-0;0;[Red]@", True),
        (0, "0;-0;0%;@", False),
        (2.15, "0", False),
        (2.15, "0.0", False),
        (2.15, "0.00", True),
        (1142.25, "#,##0.##", True),
        (0.125, "0.000", True),
        (2.15, "# ?/?", False),
        (2, '[>1]0"1";0;0;@', False),
    ],
)
def test_selected_numeric_section_keeps_sign_precision_and_color(tmp_path, value, code, visible):
    path = tmp_path / "number.xlsx"
    with closing(load_workbook(PINS)) as book:
        cell = book.active["B6"]
        cell.value = value
        _paint(cell, code, "FF0000", "000000")
        book.save(path)
    parsed = parse(path, "pins")
    assert parsed.completeness.complete is visible
    assert assertions_by_cell(parsed)["D6"].value == "DIAL-B"
    target = assertions_by_cell(parsed)["B6"]
    if visible:
        _stored(path)
        assert type(target.value) is type(value) and target.value == value
    else:
        block = next(b for b in parsed.source_blocks if b.locator.cells == ("B6",))
        assert block.effective_status == "UNRESOLVED" and block.raw_text == str(value)
        assert target.value_state == ValueState.MISSING
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


def _condition(sheet, address, code, paper=None):
    fill = PatternFill("solid", fgColor=paper) if paper else None
    rule = FormulaRule(formula=["FALSE()"], fill=fill)
    if code:
        rule.dxf.numFmt = NumberFormat(numFmtId=225, formatCode=code)
    sheet.conditional_formatting.add(address, rule)


@pytest.mark.parametrize("mode", ["row", "column", "fill", "format", "both"])
def test_effective_text_ink_includes_inherited_and_conditional_styles(text_input, mode):
    def edit(sheet, address):
        cell = sheet[address]
        if mode in {"row", "column"}:
            cell._style = None
            if mode == "row":
                style = sheet.row_dimensions[cell.row]
            else:
                style = sheet.column_dimensions[cell.column_letter]
            _paint(style, "[Red]@", "FF0000", "000000")
        elif mode == "fill":
            _paint(cell, "[Red]@", "FFFFFF", "000000")
            _condition(sheet, address, None, "FF0000")
        elif mode == "format":
            _paint(cell, "General", "FF0000", "000000")
            _condition(sheet, address, "[Red]@")
        else:
            _condition(sheet, address, "[Red]@", "FF0000")

    text_input(edit, reason="font color")


@pytest.mark.parametrize("mode", ["row", "column", "condition"])
@pytest.mark.parametrize("code", ['0"1"', "yyyy-mm-dd"])
def test_number_overlays_must_preserve_the_reviewed_zero_on_its_own_row(tmp_path, mode, code):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with author(bundle, "ConfigAttributes") as sheet:
        sheet["G6"]._style = None
        if mode == "row":
            sheet.row_dimensions[6].number_format = code
        elif mode == "column":
            sheet.column_dimensions["G"].number_format = code
        else:
            _condition(sheet, "G6", code)
    draft = _blocked(bundle, "ConfigAttributes", "G6", "number format")
    assert {a.sheet_locator.cells[0] for a in draft.attributes.assertions} == {
        "A2",
        "A3",
        "A4",
        "A5",
    }


@pytest.mark.parametrize("mode", ["column", "condition"])
@pytest.mark.parametrize("code", ["0,", "yyyy-mm-dd"])
def test_numeric_overlays_cannot_turn_the_position_count_into_zero_or_a_date(tmp_path, mode, code):
    path = tmp_path / "number.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        sheet["B6"]._style = None
        sheet["B6"].value = 2
        if mode == "condition":
            _condition(sheet, "B6", code)
        else:
            sheet.column_dimensions["B"].number_format = code
        book.save(path)
    parsed = parse(path, "pins")
    assert not parsed.completeness.complete
    assert assertions_by_cell(parsed)["B6"].value_state == ValueState.MISSING
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


@pytest.mark.parametrize("overlay", ["format", "complete"])
def test_complete_color_and_format_overlays_consume_the_combined_budget(tmp_path, overlay):
    path = tmp_path / "overlays.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        for last in range(24, 36):
            address = f"B1:B{last}"
            if overlay == "format":
                _condition(sheet, address, "[Red]@")
            else:
                rule = FormulaRule(
                    formula=["FALSE()"],
                    font=Font(color="FFFFFF"),
                    fill=PatternFill("solid", fgColor="245B8E"),
                )
                sheet.conditional_formatting.add(address, rule)
        book.save(path)
    _stored(path, require_visible=False)
    with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
        check_stored_workbook(
            path.read_bytes(), ArchiveLimits(max_worksheet_cells=120), require_visible=False
        )
