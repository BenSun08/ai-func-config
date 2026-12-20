"""Match the title, scope and data positions in preview and approval."""

from contextlib import closing
from hashlib import sha256
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import Rule
from openpyxl.styles import Font, PatternFill
from openpyxl.styles.differential import DifferentialStyle

from busconfig.domain.contracts import ArchiveLimits
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import check_stored_workbook, parse_xlsx
from busconfig.orders.native import mica_layout, native_document_id
from tests.integration.test_export_api import approve_request
from tests.integration.test_native_order_markers import _edit, _stored
from tests.integration.test_native_profiles import LOGIC, workbook
from tests.integration.test_native_profiles_http import run_sources, scoped_trial
from tests.integration.test_native_strings import _link
from tests.integration.test_native_tables import _table


def _format(sheet, address, kind):
    if kind == "conditional":
        change = DifferentialStyle(font=Font(color="FFFFFFFF"))
        sheet.conditional_formatting.add(address, Rule(type="containsBlanks", dxf=change))
    elif kind == "hidden":
        sheet.column_dimensions[address[0]].hidden = True
    elif kind == "table":
        _table(sheet, address + ":" + address)
    elif kind == "explicit":
        sheet[address].fill = PatternFill("solid", fgColor="FF000000")
    elif kind == "inherited":
        sheet.column_dimensions[address[0]].font = Font(strike=True)
    else:
        assert kind == "plain"


def _offset(sheet):
    sheet.unmerge_cells("A2:G2")
    sheet.move_range("A2:G4", rows=0, cols=1)
    sheet.merge_cells("B2:H2")


def _preview(document):
    return parse_xlsx(document, mica_layout(document.role, document.layout_profile))


def _blocked(result, path, address):
    assert not result.completeness.complete
    assert any("logic!" + address in i.message for i in result.issues)
    _stored(path, require_visible=False)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


@pytest.mark.parametrize("where", ["A4", "B4", "K4"])
@pytest.mark.parametrize("kind", ["explicit", "conditional", "table"])
def test_only_body_columns_create_data_fields(tmp_path, where, kind):
    def edit(sheet):
        _offset(sheet)
        sheet.merge_cells("A1:K1")
        _format(sheet, where, kind)

    doc = workbook(tmp_path, "logic", LOGIC, edit=edit)
    result = _preview(doc)
    path = Path(doc.original_path)
    assert {b.locator.cells[0] for b in result.source_blocks} == {c + "4" for c in "BCDEFGH"}
    if where == "B4":
        _blocked(result, path, where)
    else:
        assert result.completeness.complete and not result.issues
        _stored(path)


@pytest.mark.parametrize(
    "kind", ["plain", "hidden", "explicit", "conditional", "table", "inherited"]
)
def test_scope_extension_is_checked_only_on_its_own_row(tmp_path, kind):
    def edit(sheet):
        sheet.unmerge_cells("A2:G2")
        sheet.merge_cells("A2:K2")
        _format(sheet, "K2", kind)
        _format(sheet, "J4", "conditional")

    doc = workbook(tmp_path, "logic", LOGIC, edit=edit)
    result = _preview(doc)
    path = Path(doc.original_path)
    assert len(result.source_blocks) == 7
    assert {b.formatting["scope_range"] for b in result.source_blocks} == {"A2:K2"}
    if kind == "plain":
        assert result.completeness.complete and not result.issues
        _stored(path)
    else:
        _blocked(result, path, "K2")
        assert all(b.effective_status == "UNRESOLVED" for b in result.source_blocks)


@pytest.mark.parametrize("kind", ["plain", "explicit", "conditional", "table"])
@pytest.mark.parametrize("position", ["D5", "G5"])
def test_link_only_row_has_missing_fields_and_keeps_the_link_inert(tmp_path, kind, position):
    doc = workbook(tmp_path, "logic", LOGIC, edit=lambda s: _format(s, position, kind))
    path = Path(doc.original_path)
    with _edit(path, path) as (xml, _):
        _link(xml, "D5", "logic!B4")
    digest = "sha256:" + sha256(path.read_bytes()).hexdigest()
    identity = native_document_id(
        doc.role, doc.business_revision, digest, doc.parser_version, doc.layout_profile
    )
    result = _preview(doc.model_copy(update={"byte_hash": digest, "document_id": identity}))
    blanks = {
        b.locator.cells[0]: b for b in result.source_blocks if b.locator.cells[0].endswith("5")
    }
    assert len(blanks) == 7 and all(b.raw_text == "" for b in blanks.values())
    assert blanks["D5"].formatting["hyperlink"] == "logic!B4"
    if kind == "plain":
        assert result.completeness.complete and not result.issues
        _stored(path)
    else:
        _blocked(result, path, position)
        assert blanks[position].effective_status == "UNRESOLVED"


def test_link_only_columns_cannot_multiply_the_body_budget(tmp_path):
    path = tmp_path / "logic.xlsx"
    with closing(Workbook()) as book:
        sheet = book.active
        sheet.title = "logic"
        sheet["A1"] = "Mica  ·  logic"
        for row in range(2, 21):
            sheet.cell(row, 1, "x")
        book.save(path)
    with _edit(path, path) as (xml, _):
        _link(xml, "B21:U21", "logic!A1")
    # A single thin row and a thin column produce a 20 x 21 body.
    for strict in (True, False):
        with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
            check_stored_workbook(
                path.read_bytes(), ArchiveLimits(max_worksheet_cells=150), require_visible=strict
            )


def test_shifted_columns_do_not_break_validation_and_approval(site, release, tmp_path):
    docs = scoped_trial(tmp_path)
    path = Path(docs[1].original_path)
    with closing(load_workbook(path)) as book:
        sheet = book["logic"]
        _offset(sheet)
        _format(sheet, "A4", "conditional")
        book.save(path)
    preview, run, decision = run_sources(site, release, docs)
    assert not preview["issues"] and run["status"] == "SUCCEEDED"
    assert decision["selections"] == {"F-LEVEL": "LEVEL-A.1"} and decision["can_approve"]
    assert (
        approve_request(site, decision)["decision_revision_id"] == decision["decision_revision_id"]
    )


def test_scope_extension_blocks_only_its_group(tmp_path):
    def edit(sheet):
        sheet.unmerge_cells("A2:G2")
        sheet.merge_cells("A2:C2")
        sheet["D2"] = "CURRENT_ORDER"
        sheet.merge_cells("D2:K2")
        _format(sheet, "K2", "conditional")

    doc = workbook(tmp_path, "logic", LOGIC, edit=edit)
    result = _preview(doc)
    _blocked(result, Path(doc.original_path), "K2")
    assert set(result.completeness.mapped_columns) == {"logic!" + c for c in "ABC"}
    assert set(result.completeness.unmapped_columns) == {"logic!" + c for c in "DEFG"}
    for block in result.source_blocks:
        first = block.locator.cells[0][0] in "ABC"
        assert block.effective_status == ("CURRENT" if first else "UNRESOLVED")
        assert block.formatting["scope_range"] == ("A2:C2" if first else "D2:K2")


@pytest.mark.parametrize("kind", ["plain", "conditional"])
def test_signed_trim_cannot_hide_a_link_only_row(site, tmp_path, release, kind):
    from tests.http_cases import create
    from tests.integration.test_native_order_policy import _deny_unreadable_source
    from tests.integration.test_visibility_upgrade import _run, _upload

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    docs = scoped_trial(tmp_path)
    path = Path(docs[0].original_path)
    with closing(load_workbook(path)) as book:
        _format(book["trim"], "C8", kind)
        book.save(path)
    with _edit(path, path) as (xml, _):
        _link(xml, "C8", "trim!A4")
    receipt = _upload(site, docs, "trim")
    preview = site.get("/orders/TRIAL/imports/" + receipt["import_id"])
    decision = _run(site, release, 1)
    order = site.runner.repo.evidence(decision["decision_revision_id"]).order
    [blank] = [
        b for b in order.source_blocks if b.locator.sheet == "trim" and b.locator.cells == ("C8",)
    ]
    assert blank.raw_text == "" and blank.formatting["hyperlink"] == "trim!A4"
    if kind == "plain":
        assert preview["complete"] and not preview["issues"]
        assert blank.effective_status == "CURRENT"
        states = [a.value_state for a in order.assertions if blank.block_id in a.source_block_ids]
        assert states == ["MISSING"]
        assert decision["can_approve"]
        approve_request(site, decision)
    else:
        assert not preview["complete"] and any("trim!C8" in i["message"] for i in preview["issues"])
        assert blank.effective_status == "UNRESOLVED"
        _deny_unreadable_source(site, decision)


def test_hidden_marked_follower_keeps_both_native_addresses(tmp_path):
    def edit(sheet):
        sheet.column_dimensions["B"].hidden = True
        _format(sheet, "B2", "inherited")

    doc = workbook(tmp_path, "logic", LOGIC, edit=edit)
    result = _preview(doc)
    _blocked(result, Path(doc.original_path), "B2")
    assert {"logic!B2", "logic!B3"} <= set(result.completeness.unsupported_regions)
    [block] = [b for b in result.source_blocks if b.locator.cells == ("B4",)]
    assert block.formatting["scope_cell"] == "A2" and block.formatting["column_hidden"]
    assert block.effective_status == "UNRESOLVED"
