"""Compare named, unbound and directly applied workbook styles at the cell."""

from contextlib import closing
from shutil import copytree

import pytest
from lxml import etree
from openpyxl import load_workbook
from openpyxl.styles import Font, NamedStyle, PatternFill

from busconfig.domain.contracts import ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from tests.integration.test_competing_colors import DARK, LIGHT, _paint
from tests.integration.test_native_format import _append
from tests.integration.test_native_order_markers import (
    NS,
    PINS,
    _edit,
    _stored,
    _unresolved,
)
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs, _native_sheet


@pytest.mark.parametrize("value", ["DIAL-A", 0, 2])
@pytest.mark.parametrize("solid", [False, True])
def test_resetting_a_named_fill_need_not_remove_its_background(tmp_path, value, solid):
    path = tmp_path / "named.xlsx"
    with closing(load_workbook(PINS)) as book:
        book.add_named_style(
            NamedStyle(
                name="Night", font=Font(color=LIGHT), fill=PatternFill("solid", fgColor=DARK)
            )
        )
        cell = book["pins"]["B6"]
        cell.value = value
        cell.style = "Night"
        cell.font = Font(color=DARK)
        cell.fill = PatternFill("solid", fgColor=LIGHT) if solid else PatternFill()
        book.save(path)
    result = parse(path, "pins")
    assert result.completeness.complete is solid
    [source] = [b for b in result.source_blocks if b.locator.cells == ("B6",)]
    assert source.raw_text == str(value)
    if solid:
        assert source.effective_status == "CURRENT"
        _stored(path)
    else:
        assert source.effective_status == "UNRESOLVED"
        assert "color" in source.formatting["format_review"]
        assert assertions_by_cell(result)["B6"].value_state == ValueState.MISSING
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


def _night(sheet, parts, address, mode):
    with _paint(sheet, parts, address) as (font, pattern):
        styles = font.getroottree().getroot()
        xf = styles.find(NS + "cellXfs")[-1]
        fonts = styles.find(NS + "fonts")
        fills = styles.find(NS + "fills")
        white = _append(fonts, "font")
        etree.SubElement(fonts[-1], NS + "color", rgb=LIGHT)
        dark = _append(fills, "fill")
        solid = etree.SubElement(fills[-1], NS + "patternFill", patternType="solid")
        etree.SubElement(solid, NS + "fgColor", rgb=DARK)
        base = _append(
            styles.find(NS + "cellStyleXfs"),
            "xf",
            fontId=white,
            fillId=dark,
            numFmtId="0",
            borderId="0",
            applyFill="1",
            applyFont="1",
        )
        xf.set("xfId", base)
        if not mode.startswith("orphan"):
            names = styles.find(NS + "cellStyles")
            _append(names, "cellStyle", xfId=base)
            names[-1].set("name", "Night")
        if mode in {"missing-paper", "missing-ink", "both-direct", "both-missing"}:
            xf.set("applyFont", "0")
            xf.set("applyFill", "0")
            if mode in {"missing-paper", "both-missing"}:
                del xf.attrib["fillId"]
                del xf.attrib["applyFill"]
            if mode in {"missing-ink", "both-missing"}:
                del xf.attrib["fontId"]
                del xf.attrib["applyFont"]
        elif mode == "transparent":
            del pattern.attrib["patternType"]
        elif mode == "zero":
            xf.set("fillId", "0")
            xf.set("fontId", "0")
        else:
            xf.set("fontId", white)
            xf.set("fillId", dark)
            xf.set("applyFont" if mode == "orphan-ink" else "applyFill", "0")


CASES = [
    ("missing-paper", False),
    ("missing-ink", False),
    ("orphan-ink", False),
    ("orphan-paper", False),
    ("transparent", False),
    ("zero", False),
    ("named", True),
    ("both-direct", True),
    ("both-missing", True),
]


@pytest.mark.parametrize("mode,visible", CASES)
def test_resolve_ink_and_paper_under_the_same_parent(tmp_path, mode, visible):
    path = tmp_path / "reading.xlsx"
    with _edit(path) as (sheet, parts):
        _night(sheet, parts, "B6", mode)
    if visible:
        assert parse(path, "pins").completeness.complete
        _stored(path)
    else:
        _, block = _unresolved(path)
        assert "color" in block.formatting["format_review"]


@pytest.mark.parametrize("mode,visible", CASES)
def test_rule_confirmation_keeps_its_original_cell_and_base(tmp_path, mode, visible):
    folder = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(folder, "Rules") as (sheet, _, parts):
        _night(sheet, parts, "O2", mode)
    if visible:
        compile_knowledge(_inputs(folder), directory=folder).validated_snapshot()
    else:
        _blocked(folder, "Rules", "O2", "color")
