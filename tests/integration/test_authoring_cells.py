"""The released knowledge must agree with the visible native authoring table."""

from copy import deepcopy
from shutil import copytree

import pytest
from lxml import etree
from openpyxl import load_workbook

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from tests.http_cases import knowledge_files
from tests.integration.test_native_order_markers import NS, _cell, _edit, _stored
from tests.integration.test_xlsx_parser import parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs, _native_sheet, _role


def _merge(bundle, table, address):
    with _native_sheet(bundle, table) as (sheet, ns, _):
        regions = etree.SubElement(sheet, ns + "mergeCells", count="1")
        etree.SubElement(regions, ns + "mergeCell", ref=address)


@pytest.mark.parametrize(
    ("table", "address", "hidden"),
    [
        ("Rules", "F2:G2", "G2"),
        ("Rules", "N2:O2", "O2"),
        ("Rules", "G1:H1", "H1"),
        ("ConfigAttributes", "G2:H2", "H2"),
        ("AttributeDefinitions", "F2:G2", "G2"),
        ("ConfigAttributes", "C2:C4", "C3"),
    ],
)
def test_authority_does_not_cross_merged_cells(tmp_path, table, address, hidden):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    _merge(bundle, table, address)
    path = bundle / getattr(_inputs(bundle), _role(table)).original_path
    book = load_workbook(path)
    try:
        assert book[table][hidden].value is None
    finally:
        book.close()
    draft = _blocked(bundle, table, address, "merge")
    if address == "C2:C4":
        assert draft.attributes.assertions
        assert not {"A2", "A3", "A4"} & {
            a.sheet_locator.cells[0] for a in draft.attributes.assertions
        }


@pytest.mark.parametrize("address", ["F500:G501", "ZZ2:ZZ3"])
def test_unused_decoration_does_not_reject_the_active_table(tmp_path, address):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    _merge(bundle, "Rules", address)
    result = compile_knowledge(_inputs(bundle), directory=bundle)
    assert not result.issues
    result.validated_snapshot()


def _date(bundle, text, *, text_format=False):
    with _native_sheet(bundle, "Rules") as (sheet, ns, parts):
        field = _cell(sheet, "E2")
        field.set("t", "d")
        field.find(ns + "v").text = text
        if not text_format:
            # Keep the original @ style for the text fields. ISO dates need a calendar display.
            styles = etree.fromstring(parts["xl/styles.xml"])
            xfs = styles.find(ns + "cellXfs")
            style = deepcopy(xfs[int(field.get("s"))])
            style.set("numFmtId", "14")
            field.set("s", str(len(xfs)))
            xfs.append(style)
            xfs.set("count", str(len(xfs)))
            parts["xl/styles.xml"] = etree.tostring(styles)


@pytest.mark.parametrize("suffix", ["NOT-CONFIRMED", "T", "  invalid", "ſ"])
def test_authority_date_requires_the_entire_native_value(tmp_path, suffix):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    _date(bundle, "2025-01-01" + suffix)
    _blocked(bundle, "Rules", "E2", "date")


def _second_table(sheet):
    data = sheet.find(NS + "sheetData")
    other = etree.Element(NS + "sheetData")
    other.append(data[-1])
    data.addnext(other)


def test_exactly_one_grid_per_worksheet_for_both_imports(tmp_path):
    path = tmp_path / "two.xlsx"
    with _edit(path) as (sheet, _):
        _second_table(sheet)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        parse(path, "pins")
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(bundle, "Rules") as (sheet, _, _):
        _second_table(sheet)
    result = compile_knowledge(_inputs(bundle), directory=bundle)
    assert result.issues
    with pytest.raises(ValueError, match="KNOWLEDGE_PUBLICATION_BLOCKED"):
        result.validated_snapshot()


@pytest.mark.parametrize("change", ["review", "rule", "date", "serial", "valid"])
def test_native_authority_rechecked_on_web_release(tmp_path, site, change):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    if change in {"review", "rule"}:
        _merge(bundle, "Rules", "N2:O2" if change == "review" else "F2:G2")
    else:
        _date(
            bundle,
            "2025-01-01" + ("INVALID" if change == "date" else ""),
            text_format=change == "serial",
        )
    draft = site.request(
        "POST", "/knowledge/imports", 201, key="draft", files=knowledge_files(tmp_path)
    )
    valid = change == "valid"
    assert draft["releasable"] is valid
    if change == "date":
        [issue] = [i for i in draft["issues"] if i["resolution_target"] == "Rules!E2"]
        assert "日期" in issue["message"]
    command = dict(
        import_id=draft["import_id"],
        knowledge_snapshot_id=draft["snapshot_id"],
        reason="Verify the visible synthetic records",
    )
    result = site.post("/knowledge/releases", "publish", command, 201 if valid else 409)
    if not valid:
        assert result["code"] == "KNOWLEDGE_PUBLICATION_BLOCKED"
    [item] = site.get("/knowledge/imports")["imports"]
    assert (item["released_import_id"] == draft["import_id"]) is valid


@pytest.mark.parametrize(
    ("section", "visible"),
    [
        ("[$DIAL-B]@", False),
        ("@[$USD-409]", False),
        ("[White]@", False),
        ("[WHITE]General", False),
        ("[Color2]@", False),
        ("[Blue]@", True),
        ("[Red]@", True),
        ("@", True),
    ],
)
def test_text_format_preserves_visible_identifiers_and_review_marks(tmp_path, section, visible):
    from tests.integration.test_native_order_markers import PINS, _unresolved
    from tests.unit.test_knowledge_visibility import _edit as author

    code = "0;0;0;" + section
    path = tmp_path / "pins.xlsx"
    book = load_workbook(PINS)
    try:
        book.active["B6"].number_format = code
        book.save(path)
    finally:
        book.close()
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with author(bundle, "Rules") as sheet:
        sheet["O2"].number_format = code
    if visible:
        _stored(path)
        assert parse(path, "pins").completeness.complete
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    else:
        _, block = _unresolved(path)
        assert block.raw_text == "DIAL-A"
        _blocked(bundle, "Rules", "O2", "format")
