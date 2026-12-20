"""A saved conditional graphic cannot substitute a colored patch for a reviewed value."""

from contextlib import closing
from datetime import date
from shutil import copytree

import pytest
from lxml import etree
from openpyxl import load_workbook
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Color, Font, PatternFill

from busconfig.domain.contracts import ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from busconfig.orders.native import inspect_order_sources
from tests.http_cases import knowledge_files
from tests.integration.test_native_format import X14, XM
from tests.integration.test_native_order_markers import NS, PINS, _edit, _stored
from tests.integration.test_native_profiles import SWITCH, workbook
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs
from tests.unit.test_knowledge_visibility import _edit as author


@pytest.mark.parametrize("black", [False, True])
def test_publication_checks_saved_ink_even_when_the_bar_shows_the_zero(tmp_path, site, black):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with author(bundle, "ConfigAttributes") as sheet:
        cell = sheet["G6"]
        assert type(cell.value) is int and cell.value == 0
        assert cell.font.color.rgb == "FF185B78"
        if black:
            cell.font = Font(color="FF000000")
        # Saved contrast against the green bar is 2.01 with the original ink,
        # 5.64 with black. Do not infer overlap from one viewer's bar length.
        bar = DataBarRule(start_type="min", end_type="max", color="FF459621", showValue=True)
        sheet.conditional_formatting.add("G6", bar)
    draft = site.request(
        "POST", "/knowledge/imports", 201, key="draft", files=knowledge_files(tmp_path)
    )
    assert draft["releasable"] is black
    if not black:
        assert [i["resolution_target"] for i in draft["issues"]] == ["ConfigAttributes!G6"]
    command = dict(
        import_id=draft["import_id"],
        knowledge_snapshot_id=draft["snapshot_id"],
        reason="Synthetic delay in milliseconds",
    )
    site.post("/knowledge/releases", "publish", command, 201 if black else 409)
    [item] = site.get("/knowledge/imports")["imports"]
    assert (item["released_import_id"] == draft["import_id"]) is black


def scale(first, last, middle=None):
    return ColorScaleRule(
        start_type="num",
        start_value=0,
        start_color=first,
        end_type="num",
        end_value=2,
        end_color=last,
        mid_type="num" if middle else None,
        mid_value=1 if middle else None,
        mid_color=middle,
    )


def graphic(mode):
    if mode == "ink":
        return scale("000000", "000000")
    if mode == "light":
        return scale("FFFFFF", "FFFFCC")
    if mode == "mid":
        return scale("FFFFFF", "FFFFCC", "000000")
    if mode == "gradient":
        return scale("000000", "FFFFFF")
    if mode == "tint":
        return scale(Color(theme=0, tint=-1), Color(indexed=8))
    if mode == "red":
        return scale("FF0000", "FF0000")
    return DataBarRule(
        start_type="num",
        start_value=0,
        end_type="num",
        end_value=2,
        color="000000" if mode == "bar" else "81CAFF",
        showValue=True,
    )


@pytest.mark.parametrize(
    "mode,visible",
    [
        ("ink", False),
        ("light", True),
        ("mid", False),
        ("gradient", False),
        ("tint", False),
        ("red", False),
        ("bar", False),
        ("clear-bar", True),
    ],
)
def test_effective_number_ink_over_every_graphic(tmp_path, release, mode, visible):
    def edit(sheet):
        if mode == "red":
            sheet["F4"].number_format = "[Red]0"
        if mode == "gradient":
            sheet["F4"].font = Font(color="767676")
        sheet.conditional_formatting.add("F4:F1048576 Z1:Z999", graphic(mode))
        sheet.conditional_formatting.add("Y4:Y7", graphic("ink"))

    docs = [workbook(tmp_path, "switches", SWITCH, edit=edit)]
    order, (receipt,) = inspect_order_sources(docs, release)
    block = next(b for b in receipt.source_blocks if b.locator.cells == ("F4",))
    assert block.raw_text == "2" and block.locator.sheet == "switches"
    assert receipt.completeness.complete is visible
    path = tmp_path / "switches.xlsx"
    if visible:
        assert [f.value for f in order.facts if f.property == "positions"] == [2]
        _stored(path)
    else:
        assert block.effective_status == "UNRESOLVED"
        assert "color" in block.formatting["format_review"]
        assert not any(f.property == "positions" and f.value == 2 for f in order.facts)
        _stored(path, require_visible=False)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


@pytest.mark.parametrize("title, address", [("Rules", "E2"), ("ConfigAttributes", "G6")])
@pytest.mark.parametrize("mode", ["light", "ink", "mid", "tint", "clear-bar", "bar"])
def test_publication_needs_visible_date_and_zero(tmp_path, title, address, mode):
    bundle = copytree(ANCHORS, tmp_path / "bundle")
    with author(bundle, title) as sheet:
        if title == "Rules":
            sheet[address].value = date(2025, 1, 1)
            sheet[address].number_format = "yyyy-mm-dd"
        else:
            assert sheet[address].value == 0
        sheet.conditional_formatting.add(address, graphic(mode))
    if mode in {"light", "clear-bar"}:
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    else:
        _blocked(bundle, title, address, "color")


def test_scale_does_not_erase_an_ordinary_text_identifier(tmp_path):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        sheet.conditional_formatting.add("B6", graphic("ink"))
        book.save(path)
    parsed = parse(path, "pins")
    assert parsed.completeness.complete
    assert assertions_by_cell(parsed)["B6"].value == "DIAL-A"
    _stored(path)


@pytest.mark.parametrize("tag", ["dataBar", "colorScale"])
@pytest.mark.parametrize("visible", [True, False])
def test_extension_ink_and_paper_use_the_last_target_range(tmp_path, tag, visible):
    target = tmp_path / "pins.xlsx"
    source = tmp_path / "source.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        sheet["B6"].value = 0
        sheet["B6"].font = Font(color="FFFFFF")
        sheet["B6"].fill = PatternFill("solid", fgColor="000000")
        book.save(source)
    with _edit(target, source) as (sheet, _):
        ext = etree.SubElement(
            etree.SubElement(sheet, NS + "extLst"),
            NS + "ext",
            uri="{78C0D931-6437-407D-A8EE-F0AAD7539E65}",
        )
        group = etree.SubElement(ext, X14 + "conditionalFormattings")
        region = etree.SubElement(group, X14 + "conditionalFormatting")
        rule = etree.SubElement(region, X14 + "cfRule", type=tag, priority="1")
        graphic_node = etree.SubElement(rule, X14 + tag)
        for token in ("min", "max"):
            etree.SubElement(graphic_node, X14 + "cfvo", type=token)
        if tag == "dataBar":
            etree.SubElement(graphic_node, X14 + "fillColor", rgb="FF000000")
            etree.SubElement(
                graphic_node, X14 + "negativeFillColor", rgb="FF000000" if visible else "FFFFFFFF"
            )
        else:
            for color in ("FF000000", "FF000000" if visible else "FFFFFFFF"):
                etree.SubElement(graphic_node, X14 + "color", rgb=color)
        for area in ("Z99", "B6"):
            etree.SubElement(region, XM + "sqref").text = area
    parsed = parse(target, "pins")
    assert parsed.completeness.complete is visible
    cell = assertions_by_cell(parsed)["B6"]
    if visible:
        assert type(cell.value) is int and cell.value == 0
    else:
        assert cell.value_state == ValueState.MISSING
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(target)
