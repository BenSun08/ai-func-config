"""Resolve native cell, row and column defaults before applying overlays."""

from hashlib import sha256
from pathlib import Path
from shutil import copytree

import pytest
from lxml import etree
from openpyxl.utils import coordinate_to_tuple
from openpyxl.xml.constants import ARC_STYLE

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import parse_xlsx
from busconfig.knowledge.snapshots import compile_knowledge
from busconfig.orders.native import mica_layout, native_document_id
from tests.integration.test_competing_colors import DARK, LIGHT, _paint
from tests.integration.test_native_order_markers import NS, PINS, _cell, _edit, _stored
from tests.integration.test_native_profiles_http import scoped_trial
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs, _native_sheet

# The overlay is readable on black and invisible on white. Calc uses
# the zero style when an enabled row has no index, even over a column.
CASES = [
    ("row-disabled", False),
    ("row-omitted", False),
    ("column-under-row", False),
    ("column-under-zero", False),
    ("row-active", True),
    ("column-active", True),
]


def _column(sheet, address):
    index = str(coordinate_to_tuple(address)[1])
    col = sheet.find(f".//{NS}col[@min='{index}']")
    if col is None:
        cols = etree.Element(NS + "cols")
        sheet.find(NS + "sheetData").addprevious(cols)
        col = etree.SubElement(cols, NS + "col", min=index, max=index)
    return col


def _dimension(sheet, parts, address, source, *, paper=DARK):
    cell = _cell(sheet, address)
    original = cell.get("s")
    with _paint(sheet, parts, address) as (font, pattern):
        font[0].set("rgb", LIGHT)
        pattern[0].set("rgb", paper)
    index = cell.attrib.pop("s")
    if source == "row":
        cell.getparent().attrib.update({"s": index, "customFormat": "1"})
    else:
        _column(sheet, address).set("style", index)
    return original


def _conditional(sheet, parts, address, mode):
    source = mode.split("-")[0]
    _dimension(sheet, parts, address, source)
    row = _cell(sheet, address).getparent()
    if mode == "row-omitted":
        del row.attrib["customFormat"]
    elif mode in {"row-disabled", "column-active"}:
        row.set("customFormat", "0")
    elif source == "column":
        row.set("customFormat", "1")
        if mode == "column-under-zero":
            row.set("s", "0")

    styles = etree.fromstring(parts[ARC_STYLE])
    dxfs = etree.Element(NS + "dxfs", count="1")
    styles.find(NS + "cellStyles").addnext(dxfs)
    font = etree.SubElement(etree.SubElement(dxfs, NS + "dxf"), NS + "font")
    etree.SubElement(font, NS + "color", rgb=LIGHT)
    parts[ARC_STYLE] = etree.tostring(styles)
    rule = etree.Element(NS + "conditionalFormatting", sqref=address)
    sheet.find(NS + "pageMargins").addprevious(rule)
    etree.SubElement(rule, NS + "cfRule", dxfId="0", type="notContainsBlanks", priority="1")


def _logic(folder, mode):
    trim, source = scoped_trial(folder)
    path = Path(source.original_path)
    with _edit(path, path) as (sheet, parts):
        _conditional(sheet, parts, "D4", mode)
    digest = "sha256:" + sha256(path.read_bytes()).hexdigest()
    doc_id = native_document_id(
        source.role, source.business_revision, digest, source.parser_version, source.layout_profile
    )
    return trim, source.model_copy(update={"byte_hash": digest, "document_id": doc_id})


@pytest.mark.parametrize(("mode", "visible"), CASES)
def test_status_of_order_location_depends_on_the_actual_background(tmp_path, mode, visible):
    _, logic = _logic(tmp_path, mode)
    path = Path(logic.original_path)
    result = parse_xlsx(logic, mica_layout("logic", logic.layout_profile))
    [block] = [b for b in result.source_blocks if b.locator.cells == ("D4",)]
    assert block.raw_text == "roof" and block.locator.sheet == "logic"
    assert result.completeness.complete is visible
    _stored(path, require_visible=False)
    if visible:
        _stored(path)
    else:
        assert block.effective_status == "UNRESOLVED"
        assert "conditional font color" in block.formatting["format_review"]
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


@pytest.mark.parametrize(("mode", "visible"), CASES)
def test_review_status_uses_the_same_default_as_an_order(tmp_path, mode, visible):
    folder = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(folder, "Rules") as (sheet, _, parts):
        _conditional(sheet, parts, "O2", mode)
    if visible:
        compile_knowledge(_inputs(folder), directory=folder).validated_snapshot()
    else:
        _blocked(folder, "Rules", "O2", "conditional font color")


@pytest.mark.parametrize(
    ("relative", "number", "original"),
    [("M38-r1/submission.xlsx", 1, "INK.1"), ("M42-r2/parent-decision.xlsx", 2, "SEND.1")],
)
@pytest.mark.parametrize(("mode", "visible"), CASES)
def test_signed_selection_read_checks_the_rendered_revision(
    tmp_path, relative, number, original, mode, visible
):
    path = tmp_path / "decision.xlsx"
    with _edit(path, PINS.parents[1] / relative, number) as (sheet, parts):
        assert _cell(sheet, "C2").findtext(f"{NS}is/{NS}t") == original
        _conditional(sheet, parts, "C2", mode)
    _stored(path, require_visible=False)
    if visible:
        _stored(path)
    else:
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


@pytest.mark.parametrize("source", ["row", "column"])
@pytest.mark.parametrize("override", ["original", "zero", "absent"])
def test_unused_default_color_cannot_block_an_explicit_authoring_cell(tmp_path, source, override):
    folder = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(folder, "Rules") as (sheet, _, parts):
        original = _dimension(sheet, parts, "O2", source, paper=LIGHT)
        if override != "absent":
            _cell(sheet, "O2").set("s", "0" if override == "zero" else original)
    if override == "absent":
        _blocked(folder, "Rules", "O2", "font color")
    else:
        snapshot = compile_knowledge(_inputs(folder), directory=folder).validated_snapshot()
        assert len(snapshot.contents.rules.rules) == 7


@pytest.mark.parametrize(
    ("mode", "visible"),
    [
        ("row-disabled", False),
        ("row-omitted", False),
        ("column-under-row", False),
        ("column-active", True),
    ],
)
def test_service_rechecks_location_before_signature(site, release, tmp_path, mode, visible):
    from tests.http_cases import create
    from tests.integration.test_export_api import approve_request
    from tests.integration.test_link_policy_intake import _post
    from tests.integration.test_native_order_policy import _deny_unreadable_source

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    _post(site, _logic(tmp_path, mode), "source", generation=0)
    preview = site.get("/orders/TRIAL/imports/IN-1")
    assert preview["complete"] is visible
    command = dict(
        expected_generation=1,
        expected_decision_revision_id=None,
        knowledge_snapshot_id=release.snapshot_id,
    )
    run = site.post("/orders/TRIAL/runs", "check", command, 202)
    result = site.drain(run["run_id"])
    revision = result["result_revision_id"]
    info = site.get("/decisions/" + revision)
    evidence = site.runner.repo.evidence(revision).order
    [location] = [
        b
        for b in evidence.source_blocks
        if b.locator.sheet == "logic" and b.locator.cells == ("D4",)
    ]
    assert location.raw_text == "roof"
    if visible:
        assert result["status"] == "SUCCEEDED"
        assert approve_request(site, info)["validation_hash"] == info["validation_hash"]
    else:
        assert result["status"] == "WAITING_REVIEW"
        assert location.effective_status == "UNRESOLVED"
        assert "PARSE_INCOMPLETE" in {i["code"] for i in preview["issues"]}
        _deny_unreadable_source(site, info)


@pytest.mark.parametrize(
    "mode", ["row-disabled", "row-omitted", "column-under-row", "safe-row", "safe-column"]
)
def test_service_rechecks_review_status_before_release(site, tmp_path, mode):
    from tests.http_cases import knowledge_files

    visible = mode.startswith("safe-")
    folder = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(folder, "Rules") as (sheet, _, parts):
        if visible:
            source = mode.removeprefix("safe-")
            original = _dimension(sheet, parts, "O2", source, paper=LIGHT)
            _cell(sheet, "O2").set("s", "0" if source == "row" else original)
        else:
            _conditional(sheet, parts, "O2", mode)
    draft = site.request(
        "POST", "/knowledge/imports", 201, key="draft", files=knowledge_files(tmp_path)
    )
    assert draft["releasable"] is visible
    if not visible:
        assert any(i["resolution_target"] == "Rules!O2" for i in draft["issues"])
    command = dict(
        import_id=draft["import_id"],
        knowledge_snapshot_id=draft["snapshot_id"],
        reason="Check the review status on its original background",
    )
    site.post("/knowledge/releases", "release", command, 201 if visible else 409)
    [entry] = site.get("/knowledge/imports")["imports"]
    assert (entry["released_import_id"] == draft["import_id"]) is visible


@pytest.mark.parametrize(
    ("flag", "row_style", "column_style", "cell_style", "visible"),
    [
        ("true", "dark", "0", None, True),
        ("false", "0", "dark", None, True),
        (None, "0", "dark", None, True),
        ("1", "0", "dark", None, False),
        ("0", "dark", "0", None, False),
        ("true", "dark", "dark", "0", False),
        ("false", "0", "0", "dark", True),
        ("unknown", "0", "dark", None, False),
        ("unknown", "dark", "0", None, False),
        ("unknown", "0", "0", "dark", True),
    ],
)
def test_zero_and_nonzero_overrides_select_the_entire_style(
    tmp_path, flag, row_style, column_style, cell_style, visible
):
    path = tmp_path / "precedence.xlsx"
    with _edit(path) as (sheet, parts):
        _conditional(sheet, parts, "B6", "row-active")
        cell = _cell(sheet)
        row = cell.getparent()
        styles = {"dark": row.get("s"), "0": "0"}
        row.set("s", styles[row_style])
        if flag is None:
            del row.attrib["customFormat"]
        else:
            row.set("customFormat", flag)
        _column(sheet, "B6").set("style", styles[column_style])
        if cell_style is not None:
            cell.set("s", styles[cell_style])
    if visible:
        _stored(path)
    else:
        _stored(path, require_visible=False)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


@pytest.mark.parametrize("source", ["row", "column"])
@pytest.mark.parametrize("kind", ["conditional", "inline", "shared", "link", "number", "clear"])
def test_ambiguous_default_retains_the_other_complete_reading(tmp_path, source, kind):
    from tests.integration.test_native_formulas import _write_cell
    from tests.integration.test_native_order_markers import _share
    from tests.integration.test_native_strings import _link, _text
    from tests.integration.test_xf_visibility import _saved_style

    path = tmp_path / "alternatives.xlsx"
    with _edit(path) as (sheet, parts):
        cell = _cell(sheet)
        row = cell.getparent()
        # The dark reading is individually legible. The link and black ink
        # need that reading checked in addition to the normal white paper.
        if kind == "conditional":
            _conditional(
                sheet, parts, "B6", "row-disabled" if source == "row" else "column-under-row"
            )
            styles = etree.fromstring(parts[ARC_STYLE])
            styles.find(f"{NS}dxfs/{NS}dxf/{NS}font/{NS}color").set("rgb", DARK)
            parts[ARC_STYLE] = etree.tostring(styles)
        else:
            if kind == "number":
                _write_cell(sheet, "B6", "0")
            _saved_style(sheet, parts, "B6", "suffix" if kind == "number" else "dark")
            ref = cell.attrib.pop("s")
            if source == "row":
                row.set("s", ref)
                row.set("customFormat", "0")
            else:
                _column(sheet, "B6").set("style", ref)
                row.set("customFormat", "1")
            if kind == "link":
                _link(sheet, "B6", "pins!A1")
            elif kind in {"inline", "shared"}:
                _text(cell, parts, "inline", "DIAL-", "A")
                props = etree.Element(NS + "rPr")
                etree.SubElement(props, NS + "color", rgb=DARK)
                cell.find(NS + "is")[-1].insert(0, props)
                if kind == "shared":
                    _share(parts, cell)
    _stored(path, require_visible=False)
    if kind == "clear":
        _stored(path)
    else:
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


@pytest.mark.parametrize("source", ["row", "column"])
@pytest.mark.parametrize("kind", ["strike", "invalid"])
def test_explicit_cells_cannot_excuse_invalid_or_struck_dimensions(tmp_path, source, kind):
    from tests.integration.test_native_format import _style

    folder = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(folder, "Rules") as (sheet, _, parts):
        ref = _style(parts, "strike") if kind == "strike" else "-1"
        if source == "row":
            row = _cell(sheet, "O2").getparent()
            row.set("s", ref)
            row.set("customFormat", "1")
        else:
            _column(sheet, "O2").set("style", ref)
    _blocked(folder, "Rules", "2:2" if source == "row" else "O:O", kind)


@pytest.mark.parametrize("mode", ["late", "overlap"])
def test_competing_column_defaults_cannot_change_after_a_value_was_checked(tmp_path, mode):
    from copy import deepcopy

    from tests.integration.test_native_order_markers import _rejected

    path = tmp_path / "columns.xlsx"
    with _edit(path) as (sheet, parts):
        _conditional(sheet, parts, "B6", "column-active")
        column = _column(sheet, "B6")
        if mode == "late":
            sheet.append(column.getparent())
        else:
            competing = deepcopy(column)
            competing.set("style", "0")
            column.addprevious(competing)
    _rejected(path)


def test_each_default_reading_charges_rich_text_against_the_same_budget(tmp_path):
    from busconfig.domain.contracts import ArchiveLimits
    from busconfig.ingest.xlsx_parser import check_stored_workbook

    for active in (True, False):
        path = tmp_path / "budget.xlsx"
        with _edit(path) as (sheet, parts):
            _dimension(sheet, parts, "B6", "row")
            cell = _cell(sheet)
            cell.getparent().set("customFormat", "1" if active else "0")
            inline = cell.find(NS + "is")
            inline[:] = []
            for i in range(80):
                run = etree.SubElement(inline, NS + "r")
                props = etree.SubElement(run, NS + "rPr")
                etree.SubElement(props, NS + "color", rgb=f"FF7474{i:02X}")
                etree.SubElement(run, NS + "t").text = "a"
        _stored(path, require_visible=False)
        limits = ArchiveLimits(max_worksheet_cells=120)
        if active:
            check_stored_workbook(path.read_bytes(), limits, require_visible=False)
        else:
            with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
                check_stored_workbook(path.read_bytes(), limits, require_visible=False)
