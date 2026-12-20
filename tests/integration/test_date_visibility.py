"""Review a native date at its effective display, before signing or releasing it."""

from contextlib import closing
from datetime import date, datetime, time, timedelta
from shutil import copytree

import pytest
from openpyxl import load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles.numbers import NumberFormat

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from tests.integration.test_native_order_markers import PINS, _stored
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _edit, _inputs

DAY = date(2025, 7, 8)


def _condition(sheet, address, code):
    rule = FormulaRule(formula=["FALSE()"])
    rule.dxf.numFmt = NumberFormat(numFmtId=225, formatCode=code)
    sheet.conditional_formatting.add(address, rule)


@pytest.mark.parametrize(
    "code,visible",
    [
        ("YYYY", False),
        ("dd", False),
        ("hh:mm", False),
        ("mm/yyyy", False),
        ("dddd-mm-yyyy", False),  # weekday, no day of the month
        ("mmmmm/d/yyyy", False),  # month initial only
        ("yyyy-mm-dd@", False),
        ("yy/mm/dd@", False),
        ("yyyy/mm/dd@", False),
        ("yyyy-mm-dd", True),
        ("yyyy/mm/dd;@", True),
        ("yy/mm/dd;@", True),
        ("mm-dd-yy", True),
        ("d-mmm-yy", True),
        ("mmm d, yyyy", True),
        ("dddd, d mmmm yyyy", True),
        ("yyyymmdd", True),
        ("yyyy-mm-dd hh:mm:ss", True),
    ],
)
@pytest.mark.parametrize("iso", [False, True], ids=["serial", "iso"])
def test_rule_effective_date_requires_month_day_and_year(tmp_path, code, visible, iso):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _edit(bundle, "Rules") as sheet:
        sheet.parent.iso_dates = iso
        sheet["E2"].value = DAY
        sheet["E2"].number_format = code
    if not visible:
        assert _blocked(bundle, "Rules", "E2", "number format").rules is None
    else:
        snapshot = compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
        assert snapshot.contents.rules.rules[0].effective_from == DAY


@pytest.mark.parametrize("source", ["row", "column", "condition"])
@pytest.mark.parametrize("code,visible", [("yyyy-mm", False), ("yyyy-mm-dd", True)])
def test_effective_date_needs_a_complete_inherited_or_conditional_format(
    tmp_path, source, code, visible
):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _edit(bundle, "Rules") as sheet:
        sheet.parent.iso_dates = True
        cell = sheet["E2"]
        cell.value = DAY
        if source == "condition":
            cell.number_format = "yyyy-mm-dd"
            _condition(sheet, "E2", code)
        else:
            cell._style = None
            style = sheet.row_dimensions[2] if source == "row" else sheet.column_dimensions["E"]
            style.number_format = code
    if visible:
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    else:
        assert _blocked(bundle, "Rules", "E2", "number format").rules is None


@pytest.mark.parametrize(
    "value,code,visible",
    [
        (DAY, "yyyy-mm-dd", True),
        (DAY, "dd", False),
        (DAY, "hh:mm", False),
        (time(9, 15), "h:mm", True),
        (time(9, 15, 30), "h:mm", False),
        (time(9, 15, 30), "h:mm:ss AM/PM", True),
        (time(9, 15, 30, 123000), "hh:mm:ss.00", False),
        (time(9, 15, 30, 123000), "hh:mm:ss.000", True),
        (datetime(2025, 7, 8, 9, 15), "yyyy-mm-dd", False),
        (datetime(2025, 7, 8, 9, 15), "hh:mm:ss", False),
        (datetime(2025, 7, 8, 9, 15), "m/d/yy h:mm", True),
        (datetime(2025, 7, 8, 9, 15, 30), "yyyy-mm-dd hh:mm", False),
        (datetime(2025, 7, 8, 9, 15, 30), "yyyy-mm-dd hh:mm:ss;@", True),
        (timedelta(hours=36, minutes=19, seconds=27), "[h]:mm:ss", True),
        (timedelta(hours=36, minutes=19, seconds=27), "[h]:mm", False),
    ],
)
@pytest.mark.parametrize("iso", [False, True], ids=["serial", "iso"])
def test_display_preserves_the_actual_native_value(tmp_path, value, code, visible, iso):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        book.iso_dates = iso
        cell = book.active["B6"]
        cell.value = value
        cell.number_format = code
        book.save(path)
    parsed = parse(path, "pins")
    block = next(b for b in parsed.source_blocks if b.locator.cells == ("B6",))
    assert block.locator.sheet == "pins" and block.raw_text.startswith(str(value))
    assert block.locator.text_span.end == len(block.raw_text)
    assert assertions_by_cell(parsed)["D6"].value == "DIAL-B"
    if visible:
        assert "format_review" not in block.formatting
        _stored(path)
    else:
        assert block.effective_status == "UNRESOLVED"
        assert "number format" in block.formatting["format_review"]
        assert not parsed.completeness.complete
        _stored(path, require_visible=False)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


@pytest.mark.parametrize("code", ["General", "@", "0"])
def test_serial_number_is_not_a_visible_iso_date(tmp_path, code):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _edit(bundle, "Rules") as sheet:
        sheet.parent.iso_dates = True
        sheet["E2"].value = DAY
        sheet["E2"].number_format = code
    assert _blocked(bundle, "Rules", "E2", "number format").rules is None


@pytest.mark.parametrize(
    "value,code,visible",
    [
        (DAY, r"yyyy\-mm\-dd", True),
        (DAY, 'yyyy"/"mm"/"dd', True),
        (DAY, 'yyyy"年"mm"月"dd"日"', True),
        (DAY, 'yyyy"-02-"dd', False),
        (DAY, 'yyyy-mm-"dd"', False),
        (timedelta(hours=36), "[h].00", False),
        (timedelta(hours=36), "[h]:mm.00", False),
        (timedelta(hours=36), "[h]:mm", True),
        (timedelta(hours=36, milliseconds=125), "[h]:mm:ss.000", True),
    ],
)
def test_a_separator_may_be_literal_but_a_date_component_cannot(tmp_path, value, code, visible):
    path = tmp_path / "display.xlsx"
    with closing(load_workbook(PINS)) as book:
        cell = book.active["B6"]
        cell.value = value
        cell.number_format = code
        book.save(path)
    if visible:
        _stored(path)
    else:
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


@pytest.mark.parametrize("code,visible", [("yy/mm/dd@", False), ("yy/mm/dd;@", True)])
def test_conditional_format_does_not_replace_a_native_calendar_with_a_serial(
    tmp_path, code, visible
):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _edit(bundle, "Rules") as sheet:
        sheet["E2"].value = DAY
        sheet["E2"].number_format = "yyyy-mm-dd"
        _condition(sheet, "E2", code)
    if visible:
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    else:
        assert _blocked(bundle, "Rules", "E2", "conditional number format").rules is None


@pytest.mark.parametrize(
    "value,code,iso,visible",
    [
        (datetime(2025, 7, 8, 9, 15, 30, 123000), "yyyy-mm-dd hh:mm:ss.000", True, False),
        (datetime(2025, 7, 8, 9, 15, 30, 123000), "yyyy-mm-dd hh:mm:ss.000", False, True),
        (time(9, 15, 30), 'hh:mm:ss;0;0;""', True, False),
        (time(9, 15, 30), 'hh:mm:ss;0;0;""', False, True),
        (time(9, 15, 30), "hh:mm:ss;0;0;@", True, True),
        (time(9, 15, 30), "hh:mm:ss@", True, False),
        (time(9, 15, 30), "@", True, True),
    ],
)
def test_iso_display_may_differ_from_a_time_serial(tmp_path, value, code, iso, visible):
    path = tmp_path / "times.xlsx"
    with closing(load_workbook(PINS)) as book:
        book.iso_dates = iso
        cell = book.active["B6"]
        cell.value = value
        cell.number_format = code
        book.save(path)
    if visible:
        _stored(path)
    else:
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
        block = next(b for b in parse(path, "pins").source_blocks if b.locator.cells == ("B6",))
        assert block.raw_text == str(value)
        assert block.effective_status == "UNRESOLVED"
