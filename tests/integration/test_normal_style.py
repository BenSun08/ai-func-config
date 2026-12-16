"""Compare explicit zero with a genuinely unstyled cell in a workbook with a built-in style."""

from contextlib import closing
from shutil import copytree

import pytest
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import Rule
from openpyxl.styles import Font, NamedStyle, PatternFill
from openpyxl.styles.differential import DifferentialStyle

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import parse_xlsx
from busconfig.knowledge.snapshots import compile_knowledge
from busconfig.orders.native import mica_layout
from tests.integration.test_dimension_styles import _column
from tests.integration.test_native_order_markers import PINS, _cell, _edit, _stored
from tests.integration.test_native_profiles import LOGIC, workbook
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs, _pin


@pytest.mark.parametrize("position", ["K1", "B1", "B2", "D4"])
@pytest.mark.parametrize("mode", ["normal", "zero", "white", "dark", "readable", "number"])
def test_style_on_blank_title_band_and_mapped_cells(tmp_path, position, mode):
    def change(sheet):
        sheet.merge_cells("A1:K1")
        if position == "D4":
            sheet[position].value = None
        assert sheet[position].value is None
        book = sheet.parent
        black, white = "FF000000", "FFFFFFFF"
        day = NamedStyle(
            name="Day", font=Font(color=black), fill=PatternFill("solid", fgColor=white)
        )
        book.add_named_style(day)
        # Leave the single missing position with no explicit style. This
        # also covers merged followers for which no <c> is written at all.
        for row in sheet:
            for cell in row:
                if cell.coordinate != position:
                    cell.style = day
        if mode == "normal":
            book._named_styles["Normal"].font = Font(strike=True)
        elif mode == "zero":
            book._cell_styles[0].fillId = book._fills.add(PatternFill("solid", fgColor=black))
        elif mode == "number":
            # Added digits affect numbers, including zero. A blank has no section.
            sheet[position].number_format = '0"1";-0"1";0"1";@'
        else:
            if mode == "readable":
                sheet[position].font = Font(color=white)
                sheet[position].fill = PatternFill("solid", fgColor=black)
            dxf = DifferentialStyle(font=Font(color=white))
            if mode == "dark":
                dxf = DifferentialStyle(fill=PatternFill("solid", bgColor=black, fgColor=black))
            sheet.conditional_formatting.add(position, Rule(type="containsBlanks", dxf=dxf))

    doc = workbook(tmp_path, "logic", LOGIC, edit=change)
    path = tmp_path / "logic.xlsx"
    data = path.read_bytes()
    result = parse_xlsx(doc, mica_layout(doc.role, doc.layout_profile))
    if mode in {"readable", "number"}:
        assert result.completeness.complete and not result.issues
        _stored(path)
    else:
        assert not result.completeness.complete
        assert any(position in issue.message for issue in result.issues)
        _stored(path, require_visible=False)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
    if position == "B2" and not result.completeness.complete:
        assert "logic!B2" in result.completeness.unsupported_regions
        assert "logic!B" in result.completeness.unmapped_columns
    if position == "D4":
        [blank] = [b for b in result.source_blocks if b.locator.cells == ("D4",)]
        assert blank.raw_text == "" and blank.document_hash == doc.byte_hash
        assert blank.effective_status == (
            "CURRENT" if result.completeness.complete else "UNRESOLVED"
        )
    assert path.read_bytes() == data


def _source(path, title, position, mode, value=None):
    # Keep every other cell on an explicit readable style. The default
    # format changes text to ZZtext, numeric 2 to 21 and zero to 01.
    with closing(load_workbook(path)) as source, closing(Workbook()) as out:
        normal = out._named_styles["Normal"]
        normal.number_format = '0"1";-0"1";0"1";"ZZ"@'
        if mode.startswith("unused-"):
            normal.number_format = "General"
            out._cell_styles[0].fontId = out._fonts.add(Font(color="FF000000"))
            out._cell_styles[0].fillId = out._fills.add(PatternFill("solid", fgColor="FF000000"))
        if mode == "renamed":
            normal.name = "Other"
        if mode in {"strike", "ink", "fill"}:
            normal.number_format = "General"
            normal.font = Font(
                strike=mode == "strike", color="FFFFFFFF" if mode == "ink" else "FF000000"
            )
            if mode == "fill":
                normal.fill = PatternFill("solid", fgColor="FF000000")
        out.add_named_style(
            NamedStyle(
                name="Day",
                font=Font(color="FF000000"),
                fill=PatternFill("solid", fgColor="FFFFFFFF"),
            )
        )
        out.remove(out.active)
        for original in source:
            sheet = out.create_sheet(original.title)
            for row in original.values:
                sheet.append(row)
            for band in original.merged_cells.ranges:
                sheet.merge_cells(str(band))
            for row in sheet:
                for cell in row:
                    if (sheet.title, cell.coordinate) != (title, position) or mode == "day":
                        cell.style = "Day"
        if value is not None:
            out[title][position].value = value
        number = out.sheetnames.index(title) + 1
        out.save(path)
    with _edit(path, path, number) as (sheet, _):
        cell = _cell(sheet, position)
        if mode != "day":
            assert "s" not in cell.attrib
        if mode == "unused-row":
            cell.getparent().set("customFormat", "1")
            cell.getparent().set("s", _cell(sheet, "A1").get("s"))
        elif mode == "unused-column":
            _column(sheet, position).set("style", _cell(sheet, "A1").get("s"))
        elif mode == "zero":
            cell.set("s", "0")
        elif mode == "column":
            _column(sheet, position).set("style", "0")
        elif mode.startswith("row"):
            row = cell.getparent()
            if mode != "row-no-index":
                row.set("s", "0")
            if mode != "row-absent":
                row.set("customFormat", {"row-disabled": "0", "row-unknown": "?"}.get(mode, "1"))


@pytest.mark.parametrize("value", [2, 0, "北侧点位"])
@pytest.mark.parametrize(
    "mode",
    [
        "default",
        "renamed",
        "strike",
        "ink",
        "fill",
        "row-disabled",
        "row-absent",
        "row-unknown",
        "unused-row",
        "unused-column",
        "row-active",
        "row-no-index",
        "column",
        "zero",
        "day",
    ],
)
def test_normal_is_separate_from_explicit_zero(tmp_path, mode, value):
    path = tmp_path / "pins.xlsx"
    path.write_bytes(PINS.read_bytes())
    _source(path, "pins", "B6", mode, value)
    data = path.read_bytes()
    result = parse(path, "pins")
    [block] = [x for x in result.source_blocks if x.locator.cells == ("B6",)]
    assert block.raw_text == str(value)
    _stored(path, require_visible=False)
    if mode in {
        "zero",
        "column",
        "row-active",
        "row-no-index",
        "day",
        "unused-column",
        "unused-row",
    }:
        assert result.completeness.complete
        assert assertions_by_cell(result)["B6"].value == value
        _stored(path)
    else:
        assert block.effective_status == "UNRESOLVED" and not result.completeness.complete
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
    assert path.read_bytes() == data


@pytest.mark.parametrize("title,position", [("ConfigAttributes", "G6"), ("Rules", "O2")])
@pytest.mark.parametrize("mode", ["default", "zero", "day", "unused-column", "unused-row"])
def test_authoring_does_not_trust_a_changed_display(tmp_path, title, position, mode):
    folder = copytree(ANCHORS, tmp_path / "knowledge")
    inputs = _inputs(folder)
    doc = inputs.attributes if title == "ConfigAttributes" else inputs.experience
    _source(folder / doc.original_path, title, position, mode)
    _pin(folder, title)
    if mode == "default":
        _blocked(folder, title, position, "format")
    else:
        compile_knowledge(_inputs(folder), directory=folder).validated_snapshot()
