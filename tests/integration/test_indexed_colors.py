"""Exercise effective palette contrast on original orders, choices and knowledge."""

import json
from contextlib import closing
from io import BytesIO
from shutil import copytree

import pytest
from openpyxl import load_workbook
from openpyxl.formatting.rule import Rule
from openpyxl.styles import Color, Font, PatternFill
from openpyxl.styles.colors import COLOR_INDEX
from openpyxl.styles.differential import DifferentialStyle

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from tests.http_cases import create, upload_items
from tests.integration.test_native_order_markers import PINS, _stored, _unresolved
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs
from tests.unit.test_knowledge_visibility import _edit as author

WHITE, BLACK = "FFFFFFFF", "FF000000"


def _pair(sheet, address, prefix, use, *, index=8):
    # Some readers substitute black ink or a white background for
    # a high-bit palette entry. Direct RGB has a different encoding.
    palette = list(COLOR_INDEX)
    rgb, ink, paper = "FFFFFF", WHITE, BLACK
    ref = Color(indexed=index)
    cell = sheet[address]
    if use == "font":
        ink = ref
    elif use == "fill":
        rgb, paper = "000000", ref
    elif use == "condition":
        rule = Rule(type="notContainsBlanks", dxf=DifferentialStyle(font=Font(color=ref)))
        sheet.conditional_formatting.add(address, rule)
    elif use == "conditional-fill":
        rgb = "000000"
        fmt = DifferentialStyle(fill=PatternFill("solid", fgColor=ref, bgColor=ref))
        sheet.conditional_formatting.add(address, Rule(type="notContainsBlanks", dxf=fmt))
    elif use == "dark-ink":
        rgb, ink, paper = "00008A", ref, WHITE
    elif use == "pale-fill":
        rgb, ink, paper = "FFAA00", BLACK, ref
    elif use == "literal":
        ink = prefix + rgb
    elif use != "unused":
        raise AssertionError(use)
    palette[index] = prefix + rgb
    sheet.parent._colors = tuple(palette)
    cell.font = Font(color=ink)
    cell.fill = PatternFill("solid", fgColor=paper)


@pytest.mark.parametrize("prefix", ["00", "7F", "80", "bf", "FF"])
@pytest.mark.parametrize("use", ["font", "fill", "condition", "conditional-fill"])
def test_indexed_color_in_original_order(tmp_path, prefix, use):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        _pair(book["pins"], "B6", prefix, use)
        book.save(path)
    if int(prefix, 16) >= 128:
        _, block = _unresolved(path)
        assert "font color" in block.formatting["format_review"]
    else:
        _stored(path)
        assert assertions_by_cell(parse(path, "pins"))["B6"].value == "DIAL-A"


@pytest.mark.parametrize("use", ["dark-ink", "pale-fill", "literal", "unused"])
@pytest.mark.parametrize("index", [0, 63])
def test_readable_direct_and_indexed_colors_remain_available(tmp_path, use, index):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        _pair(book["pins"], "B6", "FF", use, index=index)
        book.save(path)
    _stored(path)
    assert assertions_by_cell(parse(path, "pins"))["B6"].value == "DIAL-A"


@pytest.mark.parametrize("title,position", [("Rules", "O2"), ("ConfigAttributes", "G6")])
@pytest.mark.parametrize("use", ["font", "condition", "fill", "unused", "dark-ink"])
def test_palette_applies_to_authoring_controls(tmp_path, title, position, use):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with author(bundle, title) as sheet:
        _pair(sheet, position, "80", use)
    if use in {"unused", "dark-ink"}:
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    else:
        _blocked(bundle, title, position, "font color")


@pytest.mark.parametrize(
    "folder,role,sheet",
    [
        ("M38-r1", "submission", "Submission"),
        ("M42-r2", "parent-decision", "Selections"),
    ],
)
def test_palette_cannot_hide_input_selection(
    site, release, native_bundle, folder, role, sheet, tmp_path
):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    form = upload_items(native_bundle, folder)
    form["data"]["metadata"] = json.dumps(
        json.loads(form["data"]["metadata"]) | {"order_revision": folder}
    )
    index = next(i for i, (key, _) in enumerate(form["files"]) if key == role)
    name, original = form["files"][index][1]
    path = tmp_path / "selection.xlsx"
    with closing(load_workbook(BytesIO(original))) as book:
        _pair(book[sheet], "C2", "FF", "font")
        book.save(path)
    form["files"][index] = (role, (name, path.read_bytes()))
    endpoint = "/orders/TRIAL/documents"
    assert site.request("POST", endpoint, 422, key="choice", **form)["code"] == "INVALID_DOCUMENT"
    assert site.get("/orders/TRIAL")["input_generation"] == 0
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)
    form["files"][index] = (role, (name, original))
    assert site.request("POST", endpoint, 201, key="choice", **form)["input_generation"] == 1


@pytest.mark.parametrize("use", ["tinted", "rich", "scale", "bar"])
@pytest.mark.parametrize("prefix", ["00", "80"])
def test_ambiguous_palette_in_tints_runs_and_graphics(tmp_path, use, prefix):
    from openpyxl.cell.rich_text import CellRichText, TextBlock
    from openpyxl.cell.text import InlineFont
    from openpyxl.formatting.rule import DataBarRule

    from tests.integration.test_graphic_visibility import scale

    path = tmp_path / "palette.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book["pins"]
        cell = sheet["B6"]
        palette = list(COLOR_INDEX)
        palette[8] = prefix + "FFFFFF"
        book._colors = tuple(palette)
        index = Color(indexed=8)
        if use in {"rich", "tinted"}:
            cell.fill = PatternFill("solid", fgColor=BLACK)
            if use == "rich":
                cell.font = Font(color=WHITE)
                cell.value = CellRichText("DIAL-", TextBlock(InlineFont(color=index), "A"))
            else:
                cell.font = Font(color=Color(indexed=8, tint=0.25))
        else:
            cell.value = 0
            cell.font = Font(color=BLACK)
            rule = (
                scale(index, WHITE)
                if use == "scale"
                else DataBarRule(start_type="min", end_type="max", color=index, showValue=True)
            )
            sheet.conditional_formatting.add(cell.coordinate, rule)
        book.save(path)

    [block] = [b for b in parse(path, "pins").source_blocks if b.locator.cells == ("B6",)]
    assert block.raw_text == ("0" if use in {"scale", "bar"} else "DIAL-A")
    if prefix == "00":
        _stored(path)
        if use == "rich":
            # The native meaning of multiple text runs still needs review.
            assert block.formatting["format_review"] == "effective text requires formatting review"
        else:
            assert block.effective_status == "CURRENT"
    else:
        assert block.effective_status == "UNRESOLVED"
        assert "font color" in block.formatting["format_review"]
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
