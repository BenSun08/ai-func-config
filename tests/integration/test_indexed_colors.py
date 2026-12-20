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


@pytest.mark.parametrize("style", ["dark", "palette", "strike", "row", "row-palette", "literal"])
def test_unoccupied_preamble_decoration_survives_the_stored_check(tmp_path, style):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book["pins"]
        sheet.unmerge_cells("A1:E1")
        dark = PatternFill("solid", fgColor=BLACK)
        if style in ("palette", "literal"):
            _pair(sheet, "B1", "80", "font" if style == "palette" else "literal", index=13)
        elif style == "dark":
            sheet["B1"].fill = dark
        elif style == "strike":
            fmt = DifferentialStyle(font=Font(strike=True))
            sheet.conditional_formatting.add("B1", Rule(type="notContainsBlanks", dxf=fmt))
        else:
            sheet.row_dimensions[1].fill = dark
            if style == "row-palette":
                palette = list(COLOR_INDEX)
                palette[13] = "80FFFFFF"
                book._colors = tuple(palette)
                sheet.row_dimensions[1].font = Font(color=Color(indexed=13))
            sheet["A1"].font = Font(color=WHITE)
            sheet["A1"].fill = dark
        book.save(path)
    preview = parse(path, "pins")
    assert preview.completeness.complete and not preview.issues
    assert assertions_by_cell(preview)["B6"].value == "DIAL-A"
    _stored(path)


@pytest.mark.parametrize(
    "target", ["title", "merged-title", "content", "link", "scope", "data", "mapped-blank"]
)
def test_preamble_decoration_exception_cannot_mask_native_content(tmp_path, target):
    from busconfig.ingest.xlsx_parser import parse_xlsx
    from busconfig.orders.native import mica_layout
    from tests.integration.test_native_profiles import LOGIC, workbook

    def change(sheet):
        if target == "content":
            sheet["B1"] = "Second title"
        elif target == "link":
            sheet["B1"].hyperlink = "#logic!A4"
        elif target == "merged-title":
            sheet.merge_cells("A1:G1")
        elif target == "mapped-blank":
            sheet["D4"].value = None
        cell = {"title": "A1", "scope": "B2", "data": "D4", "mapped-blank": "D4"}.get(target, "B1")
        _pair(sheet, cell, "80", "font", index=13)

    doc = workbook(tmp_path, "logic", LOGIC, edit=change)
    preview = parse_xlsx(doc, mica_layout(doc.role, doc.layout_profile))
    assert not preview.completeness.complete
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(tmp_path / "logic.xlsx")


@pytest.mark.parametrize("active", ["merge", "linked", "unused"])
@pytest.mark.parametrize(
    "marker", ["hidden", "zero-width", "column", "strike", "indexed", "row", "override", "clean"]
)
def test_title_grid_can_extend_beyond_data_columns(tmp_path, active, marker):
    from busconfig.ingest.xlsx_parser import parse_xlsx
    from busconfig.orders.native import mica_layout
    from tests.integration.test_native_profiles import LOGIC, workbook

    def change(sheet):
        if active == "merge":
            sheet.merge_cells("A1:K1")
        if active == "linked":
            sheet["K1"].hyperlink = "#logic!A4"
            # openpyxl omits a style-free None cell and its link on save.
            sheet["K1"].value = ""
        dark = PatternFill("solid", fgColor=BLACK)
        if marker == "hidden":
            sheet.column_dimensions["K"].hidden = True
        elif marker == "zero-width":
            sheet.sheet_format.defaultColWidth = 0
            for col in "ABCDEFGHIJ":
                sheet.column_dimensions[col].width = 16
        elif marker in {"column", "override"}:
            sheet.column_dimensions["K"].fill = dark
            if marker == "override":
                sheet["K1"].fill = PatternFill("solid", fgColor=WHITE)
        elif marker == "clean":
            return
        elif marker == "indexed":
            _pair(sheet, "K1", "80", "font", index=13)
        elif marker == "row":
            sheet.row_dimensions[1].fill = dark
            # Only the extra title positions can inherit the row style.
            for col in "ABCDEFG":
                sheet[col + "1"].font = Font(color=WHITE)
                sheet[col + "1"].fill = dark
        else:
            fmt = DifferentialStyle(font=Font(strike=True))
            sheet.conditional_formatting.add("K1", Rule(type="notContainsBlanks", dxf=fmt))

    doc = workbook(tmp_path, "logic", LOGIC, edit=change)
    preview = parse_xlsx(doc, mica_layout(doc.role, doc.layout_profile))
    path = tmp_path / "logic.xlsx"
    if active == "linked":
        with closing(load_workbook(path)) as book:
            assert book["logic"]["K1"].hyperlink.target == "#logic!A4"
    if active == "unused" or marker in {"override", "clean"}:
        assert preview.completeness.complete and not preview.issues
        _stored(path)
    else:
        assert not preview.completeness.complete
        assert any("logic!K1" in i.message for i in preview.issues)
        _stored(path, require_visible=False)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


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


def test_extended_title_rechecked_before_first_signature(site, tmp_path, release, monkeypatch):
    from pathlib import Path

    from busconfig.ingest import xlsx_parser
    from tests.integration.test_export_api import approve_request, export_request
    from tests.integration.test_native_profiles_http import run_sources, scoped_trial

    docs = scoped_trial(tmp_path)
    path = Path(docs[1].original_path)
    with closing(load_workbook(path)) as book:
        book["logic"].merge_cells("A1:K1")
        book["logic"].column_dimensions["K"].hidden = True
        book.save(path)

    inspect = xlsx_parser.OrderMarkers.inspect

    def original(self, sheet, *, require_visible):
        # The v15 reader missed a hidden title follower past the last data column.
        if sheet.title != "logic":
            return inspect(self, sheet, require_visible=require_visible)
        markers = inspect(self, sheet, require_visible=False)
        markers.hidden_columns.remove(11)
        return markers

    with monkeypatch.context() as old:
        old.setattr(xlsx_parser, "PACKAGE_VERSION", "xlsx-package-v15")
        old.setattr(xlsx_parser.OrderMarkers, "inspect", original)
        _, _, decision = run_sources(site, release, docs)
        assert decision["can_approve"]
    url = "/decisions/" + decision["decision_revision_id"]
    checked = site.get(url)
    assert not checked["can_approve"] and checked["source_problem"] == "WORKBOOK_POLICY_CHANGED"
    command = export_request(decision)
    del command["kind"], command["scope"]
    cmd = dict(**command, reason="Recheck the title")
    assert site.post(url + "/approvals", "first", cmd, 409)["code"] == "WORKBOOK_POLICY_CHANGED"
    assert not site.get("/orders/TRIAL")["current_approval"]

    with monkeypatch.context() as old:
        old.setattr(xlsx_parser, "PACKAGE_VERSION", "xlsx-package-v15")
        old.setattr(xlsx_parser.OrderMarkers, "inspect", original)
        signed = approve_request(site, decision)
    assert approve_request(site, decision) == signed
    assert (
        site.get("/orders/TRIAL")["current_approval"]["validation_hash"]
        == signed["validation_hash"]
    )


def test_flat_title_decorations_keep_approval_after_package_upgrade(
    site, release, tmp_path, monkeypatch
):
    from pathlib import Path

    from busconfig.ingest import xlsx_parser
    from tests.integration.test_export_api import approve_request
    from tests.integration.test_native_profiles_http import scoped_trial
    from tests.integration.test_visibility_upgrade import _run, _upload

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    docs = scoped_trial(tmp_path)
    path = Path(docs[1].original_path)
    with closing(load_workbook(path)) as book:
        _pair(book["logic"], "B1", "80", "font", index=13)
        book.save(path)
    receipt = _upload(site, docs, "new")
    preview = site.get("/orders/TRIAL/imports/" + receipt["import_id"])
    assert preview["complete"] and not preview["issues"]
    command = dict(
        expected_generation=1,
        expected_decision_revision_id=None,
        knowledge_snapshot_id=release.snapshot_id,
    )
    with monkeypatch.context() as old:
        old.setattr(xlsx_parser, "PACKAGE_VERSION", "xlsx-package-v15")
        prior = site.post("/orders/TRIAL/runs", "v15", command, 202)
        assert site.runner.run_once()
        assert site.get("/runs/" + prior["run_id"])["stage"] == "ASSESS"
    assert not site.runner.run_once()
    assert site.get("/runs/" + prior["run_id"])["error_code"] == "VERSION_MISMATCH"
    current = _run(site, release, 1)
    assert current["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    approval = approve_request(site, current)
    assert site.get("/orders/TRIAL")["current_approval"]
    assert approve_request(site, current) == approval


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
