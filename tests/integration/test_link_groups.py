"""An inert link cannot supply a missing order value or hide an original position."""

from copy import deepcopy
from pathlib import Path

import pytest
from lxml import etree
from openpyxl.worksheet._reader import WorksheetReader

from busconfig.domain.contracts import ArchiveLimits, ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import check_worksheet_work
from busconfig.orders.native import inspect_order_sources
from tests.integration.test_native_formulas import _write_cell
from tests.integration.test_native_grid import _format, _preview
from tests.integration.test_native_order_markers import NS, _cell, _edit, _stored
from tests.integration.test_native_profiles import LOGIC, workbook
from tests.integration.test_native_profiles_http import scoped_trial
from tests.integration.test_native_strings import _link
from tests.integration.test_scope_anchors import _repin
from tests.integration.test_xlsx_parser import assertions_by_cell


def _reject(doc, release):
    path = Path(doc.original_path)
    raw = path.read_bytes()
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _preview(doc)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        inspect_order_sources((doc,), release)
    for strict in (True, False):
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path, require_visible=strict)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX") as error:
        check_worksheet_work(raw, ArchiveLimits(), order=True)
    assert error.value.member == "xl/worksheets/sheet1.xml"
    assert path.read_bytes() == raw


@pytest.mark.parametrize("ref", ["D4", "D4:D4"])
@pytest.mark.parametrize("mode", ["plain", "combined", "split"])
def test_a_link_target_cannot_sign_an_empty_trim_cell(tmp_path, release, ref, mode):
    doc = scoped_trial(tmp_path)[0]
    path = Path(doc.original_path)
    with _edit(path, path) as (sheet, _):
        cell = _cell(sheet, "D4")
        cell.getparent().remove(cell)
        _link(sheet, ref, "trim desk")
        if mode != "plain":
            merges = sheet.find(NS + "mergeCells")
            if mode == "split":
                first = etree.Element(NS + "mergeCells")
                merges.addprevious(first)
                merges = first
            etree.SubElement(merges, NS + "mergeCell", ref="C4:D4")
            merges.set("count", str(len(merges)))
    doc = _repin(doc)
    if mode == "split":
        _reject(doc, release)
        return
    result = _preview(doc)
    blocks = {b.locator.cells[0]: b for b in result.source_blocks}
    assert blocks["D4"].raw_text == ""
    if mode == "combined":
        assert not result.completeness.complete
        assert blocks["D4"].effective_status == "UNRESOLVED"
        assert "D4" not in assertions_by_cell(result)
        assert ("hyperlink" in blocks["C4"].formatting) is (ref == "D4")
    else:
        assert result.completeness.complete
        assert blocks["D4"].formatting["hyperlink"] == "trim desk"
        assert assertions_by_cell(result)["D4"].value_state == ValueState.MISSING
    _stored(path)


@pytest.mark.parametrize("split", [True, False])
@pytest.mark.parametrize("marked", [True, False])
def test_every_linked_row_survives_or_the_package_is_rejected(tmp_path, release, split, marked):
    def edit(sheet):
        if marked:
            _format(sheet, "C8", "conditional")

    row = {"Component": "Lamp", "Fitted": False, "Socket": "/", "Signed by": "Desk"}
    doc = workbook(tmp_path, "trim", row, version="v1", edit=edit)
    path = Path(doc.original_path)
    with _edit(path, path) as (sheet, _):
        _link(sheet, "C8", "trim!A4")
        group = sheet.find(NS + "hyperlinks")
        if split:
            group = etree.SubElement(sheet, NS + "hyperlinks")
        etree.SubElement(group, NS + "hyperlink", ref="A4", location="trim!A5")
    doc = _repin(doc)
    if split:
        _reject(doc, release)
        return
    result = _preview(doc)
    assert result.completeness.complete is not marked
    blocks = {b.locator.cells[0]: b for b in result.source_blocks}
    assert len(blocks) == 8
    assert blocks["A4"].raw_text == "Lamp"
    assert blocks["C8"].raw_text == "" and blocks["C8"].formatting["hyperlink"] == "trim!A4"
    assert assertions_by_cell(result)["C8"].value_state == ValueState.MISSING
    _stored(path, require_visible=False)
    if marked:
        assert any("trim!C8" in i.message for i in result.issues)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
    else:
        _stored(path)


@pytest.mark.parametrize("name", ["mergeCells", "hyperlinks"])
@pytest.mark.parametrize(
    "case", ["nested", "orphan", "foreign", "duplicate", "missing", "override", "other-sheet"]
)
def test_order_ranges_need_a_single_local_owner(tmp_path, release, name, case):
    doc = workbook(tmp_path, "logic", LOGIC)
    path = Path(doc.original_path)
    with _edit(path, path) as (sheet, _):
        _link(sheet, "A4", "logic!G4")
        group = sheet.find(NS + name)
        member = group[0]
        if case == "nested":
            etree.SubElement(sheet, NS + "extLst").append(group)
        elif case == "orphan":
            sheet.append(member)
        elif case == "foreign":
            member.tag = "{urn:other}" + name[:-1]
        elif case == "duplicate":
            group.append(deepcopy(member))
            if name == "mergeCells":
                group.set("count", "2")
        elif case == "missing":
            del member.attrib["ref"]
        elif case == "override":
            etree.SubElement(member, NS + "ref").text = "D5"
        else:
            member.set("ref", "other!" + member.get("ref"))
    _reject(_repin(doc), release)


def test_a_declared_merge_cannot_disappear_from_the_collection(tmp_path, release):
    doc = workbook(tmp_path, "logic", LOGIC)
    path = Path(doc.original_path)
    with _edit(path, path) as (sheet, _):
        sheet.find(NS + "mergeCells").set("count", "2")
        _link(sheet, "D8", "logic!A4")
    _reject(_repin(doc), release)


@pytest.mark.parametrize("data_only", [False, True])
def test_reader_must_bind_the_expected_link_positions_in_both_views(
    tmp_path, monkeypatch, data_only
):
    doc = workbook(tmp_path, "logic", LOGIC)
    path = Path(doc.original_path)
    with _edit(path, path) as (sheet, _):
        _write_cell(sheet, "A4", None, expression="1-1")
        _link(sheet, "D8", "logic!A4")
    doc = _repin(doc)
    assert assertions_by_cell(_preview(doc))["D8"].value_state == ValueState.MISSING
    bind = WorksheetReader.bind_hyperlinks

    def moved(reader):
        bind(reader)
        if reader.parser.data_only is data_only:
            reader.ws["C8"].hyperlink = reader.ws["D8"].hyperlink
            reader.ws["D8"].hyperlink = None

    monkeypatch.setattr(WorksheetReader, "bind_hyperlinks", moved)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _preview(doc)


@pytest.mark.parametrize("linked", [True, False])
@pytest.mark.parametrize("mode", ["empty", "absent", "shared", "array", "dataTable"])
def test_a_link_does_not_change_the_declared_type_of_an_absent_cache(tmp_path, linked, mode):
    doc = workbook(tmp_path, "logic", LOGIC)
    path = Path(doc.original_path)
    types = {"A4": "n", "B4": "b", "C4": "str", "D4": "d"}
    if mode in {"array", "dataTable"}:
        types.update(E4="inlineStr", F4="e")
    ref = "A4:" + next(reversed(types))
    with _edit(path, path) as (sheet, _):
        for address, kind in types.items():
            attrs = {}
            if mode in {"empty", "absent"}:
                attrs = {"expression": "1-1"}
            elif address == "A4":
                attrs = {"t": mode, "ref": ref}
                if mode != "dataTable":
                    attrs["expression"] = "1-1"
            if mode == "shared":
                attrs.update(t="shared", si="2")
            _write_cell(sheet, address, "" if mode == "empty" else None, kind=kind, **attrs)
        if linked:
            _link(sheet, ref, "=1+1")
    raw = path.read_bytes()
    result = _preview(_repin(doc))
    assert not result.completeness.complete
    assert [i.code for i in result.issues] == ["FORMULA_CACHE_MISSING"] * len(types)
    claims = assertions_by_cell(result)
    blocks = {b.locator.cells[0]: b for b in result.source_blocks}
    for address, kind in types.items():
        block = blocks[address]
        assert block.effective_status == "UNRESOLVED" and block.raw_text != "=1+1"
        assert block.formatting.get("hyperlink") == ("=1+1" if linked else None)
        assert block.formatting["cached_value"] is None
        assert block.formatting["cached_data_type"] == kind
        assert claims[address].value_state == ValueState.MISSING and claims[address].value is None
    if "e" in types.values():
        _stored(path, require_visible=False)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
    else:
        _stored(path)
    assert path.read_bytes() == raw


def _boolean_follower(tmp_path, mode, linked, raw, *, owned=True):
    docs = scoped_trial(tmp_path)
    path = Path(docs[1].original_path)
    with _edit(path, path) as (sheet, _):
        ref = "C4:D4" if owned else "C4"
        expression = "1-1" if mode == "array" else None
        _write_cell(sheet, "C4", "0", expression=expression, t=mode, ref=ref)
        _write_cell(sheet, "D4", raw, kind="b")
        if linked:
            _link(sheet, "D4", "logic!A4")
    docs[1] = _repin(docs[1])
    return docs


@pytest.mark.parametrize("mode", ["array", "dataTable"])
@pytest.mark.parametrize("linked", [False, True])
def test_owned_empty_boolean_cache_keeps_the_anchor_and_missing_value(tmp_path, mode, linked):
    _, doc = _boolean_follower(tmp_path, mode, linked, "")
    path = Path(doc.original_path)
    before = path.read_bytes()
    result = _preview(doc)
    for strict in (False, True):
        _stored(path, require_visible=strict)
    assert not result.completeness.complete
    [block] = [b for b in result.source_blocks if b.locator.cells == ("D4",)]
    assert block.effective_status == "UNRESOLVED"
    assert block.formatting["formula_cell"] == "C4"
    assert block.formatting["cached_data_type"] == "b"
    assert block.formatting["cached_value"] is None
    assert block.formatting.get("hyperlink") == ("logic!A4" if linked else None)
    assert any(
        i.code == "FORMULA_CACHE_MISSING"
        and i.severity == "BLOCKING"
        and i.evidence_ids == (block.block_id,)
        for i in result.issues
    )
    assertion = assertions_by_cell(result)["D4"]
    assert assertion.value_state == ValueState.MISSING and assertion.value is None
    assert path.read_bytes() == before


@pytest.mark.parametrize("mode", ["array", "dataTable"])
@pytest.mark.parametrize("raw", ["", "2", " "])
def test_boolean_with_no_owner_or_invalid_cache_remains_invalid(tmp_path, mode, raw):
    _, doc = _boolean_follower(tmp_path, mode, True, raw, owned=bool(raw))
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _preview(doc)
    for strict in (False, True):
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(Path(doc.original_path), require_visible=strict)


def test_boolean_cache_reaches_review_but_cannot_support_approval(site, release, tmp_path):
    from tests.http_cases import create
    from tests.integration.test_native_profiles_http import deny_signature
    from tests.integration.test_visibility_upgrade import _run, _upload

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    docs = _boolean_follower(tmp_path, "array", True, "")
    _upload(site, docs, "empty-cache")
    preview = site.get("/orders/TRIAL/imports/IN-1")
    assert not preview["complete"]
    decision = _run(site, release, 1)
    evidence = site.runner.repo.evidence(decision["decision_revision_id"])
    [block] = [
        b
        for b in evidence.order.source_blocks
        if b.locator.sheet == "logic" and b.locator.cells == ("D4",)
    ]
    assert block.formatting["formula_cell"] == "C4"
    assert block.formatting["cached_data_type"] == "b"
    assert block.formatting["cached_value"] is None
    deny_signature(site, decision)


@pytest.mark.parametrize("mode", ["array", "dataTable"])
@pytest.mark.parametrize("linked", [False, True])
@pytest.mark.parametrize("raw", [None, ""])
def test_a_missing_shared_string_index_is_not_a_boolean_cache(tmp_path, mode, linked, raw):
    _, doc = _boolean_follower(tmp_path, mode, linked, raw)
    path = Path(doc.original_path)
    with _edit(path, path) as (sheet, _):
        _cell(sheet, "D4").set("t", "s")
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _preview(_repin(doc))
    for strict in (True, False):
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path, require_visible=strict)
