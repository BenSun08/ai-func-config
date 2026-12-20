"""Color overrides on a saved conditional fill can hide text as well as numbers."""

from contextlib import closing
from shutil import copytree

import pytest
from openpyxl import load_workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.formatting.rule import Rule
from openpyxl.styles import Font, PatternFill
from openpyxl.styles.differential import DifferentialStyle

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from tests.http_cases import knowledge_files
from tests.integration.test_native_order_markers import PINS, _stored
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs
from tests.unit.test_knowledge_visibility import _edit as author


def _fill(sheet, address, front, back, ink="000000", *, override=False, kind="solid"):
    cell = sheet[address]
    base = "000000" if ink == "FFFFFF" else "FFFFFF"
    cell.fill = PatternFill("solid", fgColor=base)
    cell.font = Font(color="FF" + ink)
    paint = PatternFill(kind, fgColor="FF" + front)
    if back:
        paint.bgColor = "FF" + back
    dxf = DifferentialStyle(font=Font(color="FF" + ink) if override else None, fill=paint)
    rule = (
        Rule(type="notContainsBlanks", dxf=dxf)
        if isinstance(cell.value, str)
        else Rule(type="top10", rank=1, dxf=dxf)
    )
    sheet.conditional_formatting.add(address, rule)


@pytest.mark.parametrize(
    ("front", "back", "ink", "visible"),
    [
        ("FFFFFF", "000000", "000000", False),
        ("000000", "FFFFFF", "FFFFFF", False),
        ("FFFFFF", "111111", "282828", False),
        ("333333", "222222", "FFFFFF", True),
        ("FFFFFF", "DDDDDD", "000000", True),
        ("FFFFFF", None, "000000", True),
        ("000000", "000000", "FFFFFF", True),
        ("000000", "FFFFFF", "000000", False),
    ],
)
@pytest.mark.parametrize("override", [True, False])
def test_number_needs_contrast_for_both_saved_conditional_colors(
    tmp_path, front, back, ink, visible, override
):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        sheet["B6"].value = 2
        _fill(sheet, "B6", front, back, ink, override=override)
        _fill(sheet, "Z7", "FFFFFF", "000000")
        book.save(path)
    result = parse(path, "pins")
    assert result.completeness.complete is visible
    [block] = [b for b in result.source_blocks if b.locator.cells == ("B6",)]
    assert block.raw_text == "2"
    _stored(path, require_visible=False)
    if visible:
        assert assertions_by_cell(result)["B6"].value == 2
        _stored(path)
    else:
        assert block.effective_status == "UNRESOLVED"
        assert "color" in block.formatting["format_review"]
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


@pytest.mark.parametrize(("title", "address"), [("Rules", "O2"), ("ConfigAttributes", "G6")])
@pytest.mark.parametrize("visible", [True, False])
def test_publication_checks_conditional_text_and_zero(tmp_path, title, address, visible):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with author(bundle, title) as sheet:
        assert sheet[address].value == (0 if title == "ConfigAttributes" else "CONFIRMED")
        _fill(sheet, address, "FFFFFF", "EEEEEE" if visible else "000000")
    if visible:
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    else:
        _blocked(bundle, title, address, "color")


@pytest.mark.parametrize("visible", [False, True])
def test_conditional_fill_must_leave_every_run_of_the_status_visible(tmp_path, visible):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with author(bundle, "Rules") as sheet:
        # Black cell ink remains visible over either background. Only the
        # grey final run of the review status disappears on the second one.
        _fill(sheet, "O2", "FFFFFF", "EEEEEE" if visible else "777777")
        sheet["O2"].value = CellRichText("CONFIRM", TextBlock(InlineFont(color="FF777777"), "ED"))
    if visible:
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    else:
        _blocked(bundle, "Rules", "O2", "color")


@pytest.mark.parametrize("visible", [False, True])
def test_original_delay_must_be_readable_before_publication(site, tmp_path, visible):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with author(bundle, "ConfigAttributes") as sheet:
        _fill(sheet, "G6", "FFFFFF", "EEEEEE" if visible else "000000")
    draft = site.request(
        "POST", "/knowledge/imports", 201, key="draft", files=knowledge_files(tmp_path)
    )
    assert draft["releasable"] is visible
    command = dict(
        import_id=draft["import_id"],
        knowledge_snapshot_id=draft["snapshot_id"],
        reason="Check original numeric delay",
    )
    site.post("/knowledge/releases", "publish", command, 201 if visible else 409)
    [entry] = site.get("/knowledge/imports")["imports"]
    assert (entry["released_import_id"] == draft["import_id"]) is visible
