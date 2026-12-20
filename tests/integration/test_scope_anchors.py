"""Keep merged captions local and bound work after a single link redirects."""

from hashlib import sha256
from pathlib import Path

import pytest
from lxml import etree
from openpyxl.styles import Font
from openpyxl.worksheet._read_only import ReadOnlyWorksheet

from busconfig.domain.contracts import ArchiveLimits
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import check_worksheet_work, parse_xlsx
from busconfig.orders.native import mica_layout, native_document_id
from tests.integration.test_native_formulas import _write_cell
from tests.integration.test_native_grid import _blocked, _format, _preview
from tests.integration.test_native_order_markers import NS, _cell, _edit, _stored
from tests.integration.test_native_profiles import LOGIC, PINS, workbook
from tests.integration.test_native_strings import _link


def _repin(doc):
    digest = "sha256:" + sha256(Path(doc.original_path).read_bytes()).hexdigest()
    identity = native_document_id(
        doc.role, doc.business_revision, digest, doc.parser_version, doc.layout_profile
    )
    return doc.model_copy(update={"byte_hash": digest, "document_id": identity})


def _leading_caption(sheet):
    sheet.unmerge_cells("A2:G2")
    sheet.move_range("A3:G4", cols=1)
    sheet.merge_cells("A2:H2")


@pytest.mark.parametrize(
    "address,kind",
    [
        ("A4", "plain"),
        ("A4", "conditional"),
        ("A4", "table"),
        ("A3", "explicit"),
        ("A2", "conditional"),
        ("B4", "conditional"),
    ],
)
def test_leading_scope_anchor_does_not_add_an_empty_field(tmp_path, address, kind):
    def edit(sheet):
        _leading_caption(sheet)
        _format(sheet, address, kind)

    doc = workbook(tmp_path, "logic", LOGIC, edit=edit)
    result = _preview(doc)
    path = Path(doc.original_path)
    assert {b.locator.cells[0] for b in result.source_blocks} == {c + "4" for c in "BCDEFGH"}
    for block in result.source_blocks:
        assert block.formatting["scope_cell"] == "A2"
        assert block.formatting["scope_range"] == "A2:H2"
    if address in {"A2", "B4"}:
        _blocked(result, path, address)
        assert address == "B4" or not result.assertions
    else:
        assert result.completeness.complete and len(result.assertions) == 7
        _stored(path)


@pytest.mark.parametrize("kind", ["hidden", "inherited", "conditional", "table"])
def test_leading_anchor_affects_only_its_own_group(tmp_path, kind):
    def edit(sheet):
        sheet.unmerge_cells("A2:G2")
        sheet.move_range("D3:G4", cols=1)
        sheet.merge_cells("A2:C2")
        sheet["D2"] = "CURRENT_ORDER"
        sheet.merge_cells("D2:J2")
        _format(sheet, "D2", kind)

    doc = workbook(tmp_path, "logic", LOGIC, edit=edit)
    result = _preview(doc)
    _blocked(result, Path(doc.original_path), "D2")
    assert set(result.completeness.mapped_columns) == {"logic!" + c for c in "ABC"}
    assert set(result.completeness.unmapped_columns) == {"logic!" + c for c in "EFGH"}
    for block in result.source_blocks:
        first = block.locator.cells[0][0] in "ABC"
        assert block.effective_status == ("CURRENT" if first else "UNRESOLVED")
        assert block.formatting["scope_cell"] == ("A2" if first else "D2")
        if not first and kind == "hidden":
            assert block.formatting["scope_hidden"]


@pytest.mark.parametrize(
    "address,value",
    [("A3", "Extra"), ("A4", 0), ("A4", False), ("A4", "/"), ("A4", "=1+2"), ("A4", None)],
)
def test_leading_caption_cannot_discard_a_real_unmapped_field(tmp_path, address, value):
    def edit(sheet):
        _leading_caption(sheet)
        sheet[address] = value

    doc = workbook(tmp_path, "logic", LOGIC, edit=edit)
    if value is None:
        path = Path(doc.original_path)
        with _edit(path, path) as (xml, _):
            _link(xml, address, "logic!H4")
        doc = _repin(doc)
    result = _preview(doc)
    assert not result.completeness.complete and result.completeness.unmapped_columns == ("logic!A",)
    [extra] = [b for b in result.source_blocks if b.locator.cells == ("A4",)]
    assert extra.effective_status == "UNRESOLVED"
    assert extra.raw_text == ("" if address == "A3" or value is None else str(value))
    if value is None:
        assert extra.formatting["hyperlink"] == "logic!H4"
    if value == "=1+2":
        assert extra.formatting["formula_cell"] == "A4"


@pytest.mark.parametrize("merge", [True, False])
def test_unattached_scope_still_requires_mapping(tmp_path, merge):
    def edit(sheet):
        sheet.unmerge_cells("A2:G2")
        sheet.move_range("A3:G4", cols=2)
        if merge:
            sheet.merge_cells("A2:B2")
        sheet["C2"] = "CURRENT_ORDER"
        sheet.merge_cells("C2:I2")

    result = _preview(workbook(tmp_path, "logic", LOGIC, edit=edit))
    assert not result.completeness.complete
    assert result.completeness.unmapped_columns == ("logic!A",)


def test_offset_scope_captions_preserve_history_and_plans(tmp_path):
    def edit(sheet):
        sheet.move_range("K3:K4", cols=3)
        sheet.move_range("J3:J4", cols=2)
        sheet.move_range("A3:I4", cols=1)
        sheet["K2"] = "HISTORICAL_REFERENCE"
        sheet["M2"] = "PLANNED_USE"
        for group in ("A2:J2", "K2:L2", "M2:O2"):
            sheet.merge_cells(group)
        _format(sheet, "K4", "conditional")

    doc = workbook(tmp_path, "pins", PINS, edit=edit)
    result = _preview(doc)
    assert result.completeness.complete
    _stored(Path(doc.original_path))
    blocks = {b.locator.cells[0]: b for b in result.source_blocks}
    assert set(blocks) == {c + "4" for c in "BCDEFGHIJLN"}
    scopes = {a.source_block_ids[0]: a.statement_scope for a in result.assertions}
    assert {scopes[blocks[c + "4"].block_id] for c in "BCDEFGHIJ"} == {"CURRENT_ORDER"}
    for cell, anchor, scope in [("L4", "K2", "HISTORICAL_REFERENCE"), ("N4", "M2", "PLANNED_USE")]:
        assert blocks[cell].formatting["scope_cell"] == anchor
        assert scopes[blocks[cell].block_id] == scope


def test_explicit_empty_text_under_caption_still_owns_a_field(tmp_path):
    def edit(sheet):
        _leading_caption(sheet)
        sheet["A4"] = "placeholder"

    doc = workbook(tmp_path, "logic", LOGIC, edit=edit)
    path = Path(doc.original_path)
    with _edit(path, path) as (xml, _):
        _cell(xml, "A4").find(NS + "is/" + NS + "t").text = ""
    result = _preview(_repin(doc))
    assert not result.completeness.complete and result.completeness.unmapped_columns == ("logic!A",)
    [extra] = [b for b in result.source_blocks if b.locator.cells == ("A4",)]
    assert extra.effective_status == "UNRESOLVED" and extra.raw_text == ""


@pytest.mark.parametrize("shift", [0, 22])
@pytest.mark.parametrize("ref", ["A1", "Z1", "Z1:Z1"])
def test_link_redirect_does_not_expand_the_blank_restore_rectangle(
    tmp_path, monkeypatch, ref, shift
):
    def edit(sheet):
        if shift:
            sheet.unmerge_cells("A2:D2")
            sheet.move_range("A2:D4", cols=shift)
            sheet.merge_cells("W2:Z2")
        sheet.merge_cells("A1:Z1")
        sheet.cell(20, 1 + shift).font = Font(name="Arial")

    fields = {"Component": "Lamp", "Fitted": False, "Socket": "/", "Signed by": "Desk"}
    doc = workbook(tmp_path, "trim", fields, version="v1", edit=edit)
    path = Path(doc.original_path)
    with _edit(path, path) as (xml, _):
        _link(xml, ref, "trim!A4")
        _link(xml, "Z20", "trim!A4")
    limits = ArchiveLimits(max_worksheet_cells=320)
    original = ReadOnlyWorksheet.iter_rows
    visited = 0

    def counted(sheet, *args, **kwargs):
        nonlocal visited
        for row in original(sheet, *args, **kwargs):
            visited += len(row)
            yield row

    monkeypatch.setattr(ReadOnlyWorksheet, "iter_rows", counted)
    if ref == "A1":
        # Preflight still charges the original A1:Z20 bounds, before decoding.
        with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
            parse_xlsx(_repin(doc), mica_layout("trim"), limits=limits)
    else:
        result = parse_xlsx(_repin(doc), mica_layout("trim"), limits=limits)
        assert result.completeness.complete is bool(shift)
        [missing] = [b for b in result.source_blocks if b.locator.cells == ("Z20",)]
        assert missing.raw_text == "" and missing.formatting["hyperlink"] == "trim!A4"
    assert visited <= limits.max_worksheet_cells


def test_link_restore_respects_native_values_and_missing_formula_caches(tmp_path):
    doc = workbook(tmp_path, "logic", LOGIC)
    path = Path(doc.original_path)
    with _edit(path, path) as (xml, _):
        for col, raw, kind in [("A", "0", "n"), ("B", "0", "b"), ("C", None, "n")]:
            _write_cell(xml, col + "4", raw, kind=kind, expression="1-1")
        _write_cell(xml, "D4", "0")
        _write_cell(xml, "E4", "0", kind="b")
        _link(xml, "A4:E4", "logic!G4")
    result = _preview(_repin(doc))
    blocks = {b.locator.cells[0]: b for b in result.source_blocks}
    for col, cache in [("A", 0), ("B", False), ("C", None)]:
        block = blocks[col + "4"]
        assert block.raw_text == "=1-1" and block.effective_status == "UNRESOLVED"
        actual = block.formatting["cached_value"]
        assert type(actual) is type(cache) and actual == cache
    assert blocks["D4"].raw_text == "0"
    assert blocks["E4"].raw_text == "False"
    assert all(blocks[c + "4"].formatting["hyperlink"] == "logic!G4" for c in "ABCDE")


def test_linked_array_preserves_blank_outputs_and_text_equal_to_target(tmp_path):
    doc = workbook(tmp_path, "logic", LOGIC)
    path = Path(doc.original_path)
    with _edit(path, path) as (xml, _):
        _write_cell(xml, "A4", "", kind="b", expression="1-1", t="array", ref="A4:C4")
        _write_cell(xml, "B4", None)
        _write_cell(xml, "C4", "logic!G4", kind="str")
        _link(xml, "A4:C4", "logic!G4")
    result = _preview(_repin(doc))
    blocks = {b.locator.cells[0]: b for b in result.source_blocks}
    for cell, text, cache in [
        ("A4", "=1-1", None),
        ("B4", "", None),
        ("C4", "logic!G4", "logic!G4"),
    ]:
        block = blocks[cell]
        assert block.raw_text == text and block.effective_status == "UNRESOLVED"
        assert block.formatting["formula_cell"] == "A4"
        assert block.formatting["cached_value"] == cache
        assert block.formatting["hyperlink"] == "logic!G4"


@pytest.mark.parametrize("kind", ["merge", "link", "range"])
@pytest.mark.parametrize("column", ["XFD", "XFE"])
def test_order_merge_and_link_references_end_at_last_worksheet_column(tmp_path, kind, column):
    doc = workbook(tmp_path, "logic", LOGIC)
    path = Path(doc.original_path)
    with _edit(path, path) as (xml, _):
        ref = f"XFC1:{column}1"
        if kind == "merge":
            merges = xml.find(NS + "mergeCells")
            etree.SubElement(merges, NS + "mergeCell", ref=ref)
            merges.set("count", str(len(merges)))
        else:
            _link(xml, column + "1" if kind == "link" else ref, "logic!G4")
    original = path.read_bytes()
    if column == "XFD":
        check_worksheet_work(original, ArchiveLimits(), order=True)
        result = _preview(_repin(doc))
        assert result.completeness.complete and len(result.source_blocks) == 7
        _stored(path)
    else:
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX") as error:
            check_worksheet_work(original, ArchiveLimits(), order=True)
        assert error.value.member == "xl/worksheets/sheet1.xml"
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _preview(_repin(doc))
        for strict in (True, False):
            with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
                _stored(path, require_visible=strict)
    assert path.read_bytes() == original
