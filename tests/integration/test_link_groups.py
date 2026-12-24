"""An inert link cannot supply a missing order value or hide an original position."""

from copy import deepcopy
from pathlib import Path

import pytest
from lxml import etree
from openpyxl.worksheet._reader import WorksheetReader

from busconfig.domain.contracts import ArchiveLimits, ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import check_stored_workbook, check_worksheet_work, parse_xlsx
from busconfig.orders.native import inspect_order_sources, mica_layout
from tests.integration.test_native_formulas import _write_cell
from tests.integration.test_native_grid import _format, _preview
from tests.integration.test_native_order_markers import NS, _cell, _edit, _stored
from tests.integration.test_native_profiles import LOGIC, workbook
from tests.integration.test_native_profiles_http import scoped_trial
from tests.integration.test_native_strings import _link
from tests.integration.test_scope_anchors import _repin
from tests.integration.test_xlsx_parser import assertions_by_cell, parse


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


@pytest.mark.parametrize("mode,linked", [("array", False), ("dataTable", True)])
@pytest.mark.parametrize("raw", ["", None, "0"])
def test_merge_cannot_replace_formula_output_with_an_empty_follower(
    tmp_path, release, mode, linked, raw
):
    _, doc = _boolean_follower(tmp_path, mode, linked, raw)
    path = Path(doc.original_path)
    with _edit(path, path) as (sheet, _):
        group = sheet.find(NS + "mergeCells")
        etree.SubElement(group, NS + "mergeCell", ref="C4:D4")
        group.set("count", str(len(group)))
    original = path.read_bytes()
    updated = _repin(doc)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _preview(updated)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        inspect_order_sources((updated,), release)
    for strict in (True, False):
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path, require_visible=strict)
    assert path.read_bytes() == original


def _vertical(tmp_path, mode="array", raw="", *, end=5, explicit=True, hidden=False):
    docs = scoped_trial(tmp_path)
    path = Path(docs[1].original_path)
    with _edit(path, path) as (sheet, _):
        expression = "1-1" if mode == "array" else None
        _write_cell(sheet, "D4", "0", expression=expression, t=mode, ref=f"D4:D{end}", kind="b")
        if explicit or hidden:
            row = etree.SubElement(sheet.find(NS + "sheetData"), NS + "row", r=str(end))
            if hidden:
                row.set("hidden", "1")
            if explicit:
                etree.SubElement(row, NS + "c", r=f"D{end}")
                _write_cell(sheet, f"D{end}", raw, kind="b")
    docs[1] = _repin(docs[1])
    return docs


@pytest.mark.parametrize("mode", ["array", "dataTable"])
@pytest.mark.parametrize("raw,explicit", [("", True), (None, True), ("0", True), (None, False)])
def test_owned_output_defines_a_row_even_without_a_cached_value(tmp_path, mode, raw, explicit):
    _, doc = _vertical(tmp_path, mode, raw, explicit=explicit)
    path = Path(doc.original_path)
    before = path.read_bytes()
    result = _preview(doc)
    for strict in (False, True):
        _stored(path, require_visible=strict)
    assert path.read_bytes() == before
    assert not result.completeness.complete
    [block] = [b for b in result.source_blocks if b.locator.cells == ("D5",)]
    assert block.effective_status == "UNRESOLVED"
    assert block.formatting["formula_cell"] == "D4"
    assert block.formatting["cached_data_type"] == ("b" if explicit else "n")
    assert block.formatting["cached_value"] is (False if raw == "0" else None)
    code = "FORMULA_CACHE_UNVERIFIED" if raw == "0" else "FORMULA_CACHE_MISSING"
    assert any(
        i.code == code and i.evidence_ids == (block.block_id,) and i.severity == "BLOCKING"
        for i in result.issues
    )
    assertion = assertions_by_cell(result)["D5"]
    assert assertion.value_state == ValueState.MISSING and assertion.value is None
    assert assertion.source_block_ids == (block.block_id,)


def test_hidden_output_without_a_cache_still_requires_visibility_review(tmp_path):
    _, doc = _vertical(tmp_path, explicit=False, hidden=True)
    path = Path(doc.original_path)
    _stored(path, require_visible=False)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)
    result = _preview(doc)
    [block] = [b for b in result.source_blocks if b.locator.cells == ("D5",)]
    assert block.formatting["row_hidden"] and block.effective_status == "UNRESOLVED"
    assert "D5" not in assertions_by_cell(result)


def test_formula_output_grid_is_charged_before_expanding_blank_rows(tmp_path):
    _, doc = _vertical(tmp_path, explicit=False, end=100)
    data = Path(doc.original_path).read_bytes()
    limits = ArchiveLimits(max_worksheet_cells=350)
    # The physical XML and thin formula range fit before expanding the table.
    check_worksheet_work(data, limits, order=True)
    with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
        parse_xlsx(doc, mica_layout(doc.role, doc.layout_profile), limits=limits)
    for strict in (True, False):
        with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
            check_stored_workbook(data, limits, require_visible=strict)


@pytest.mark.parametrize(
    "interruption", ["array", "dataTable", "link", "linked-caption", "empty", "slash", "spaces"]
)
def test_empty_output_cannot_attach_a_historical_table_to_the_current_scope(tmp_path, interruption):
    path = tmp_path / "next.xlsx"
    with _edit(path) as (sheet, _):
        rows = sheet.find(NS + "sheetData")
        for r, text in [(8, "HISTORICAL_REFERENCE"), (9, "Older title"), (10, "prior endpoint")]:
            row = etree.SubElement(rows, NS + "row", r=str(r))
            cell = etree.SubElement(row, NS + "c", r=f"B{r}", t="inlineStr")
            etree.SubElement(etree.SubElement(cell, NS + "is"), NS + "t").text = text
        if interruption in ("slash", "spaces"):
            row = etree.Element(NS + "row", r="7")
            rows.find(f"{NS}row[@r='8']").addprevious(row)
            cell = etree.SubElement(row, NS + "c", r="D7", t="inlineStr")
            etree.SubElement(etree.SubElement(cell, NS + "is"), NS + "t").text = (
                " / " if interruption == "slash" else "  "
            )
        elif interruption in ("array", "dataTable"):
            expression = "1-1" if interruption == "array" else None
            _write_cell(sheet, "D6", "0", expression=expression, t=interruption, ref="D6:D8")
        elif interruption in ("link", "linked-caption"):
            _link(sheet, "D7" if interruption == "link" else "D8", "pins!B6")

    result = parse(path, "pins")
    assert not result.completeness.complete
    [prior] = [b for b in result.source_blocks if b.locator.cells == ("B10",)]
    assert prior.effective_status == "UNRESOLVED"
    assert prior.formatting["statement_scope"] is None
    assert "B10" not in assertions_by_cell(result)
    assert assertions_by_cell(result)["B6"].value == "DIAL-A"
    profile = mica_layout("pins")
    check_stored_workbook(
        path.read_bytes(), ArchiveLimits(), require_visible=False, profile=profile
    )
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        check_stored_workbook(path.read_bytes(), ArchiveLimits(), profile=profile)


@pytest.mark.parametrize("value,kind", [("0", "b"), ("0", "n")])
@pytest.mark.parametrize("note", ["HISTORICAL_REFERENCE", "PLANNED_USE: note"])
def test_false_and_zero_can_separate_ordinary_scope_words_from_a_new_band(
    tmp_path, value, kind, note
):
    path = tmp_path / "ordinary.xlsx"
    with _edit(path) as (sheet, _):
        rows = sheet.find(NS + "sheetData")
        row = etree.SubElement(rows, NS + "row", r="7")
        etree.SubElement(row, NS + "c", r="D7")
        _write_cell(sheet, "D7", value, kind=kind)
        row = etree.SubElement(rows, NS + "row", r="8")
        cell = etree.SubElement(row, NS + "c", r="B8", t="inlineStr")
        etree.SubElement(etree.SubElement(cell, NS + "is"), NS + "t").text = note
    result = parse(path, "pins")
    assert result.completeness.complete
    actual = assertions_by_cell(result)["D7"].value
    assert (actual is False) if kind == "b" else (type(actual) is int and actual == 0)
    assert assertions_by_cell(result)["B8"].statement_scope == "CURRENT_ORDER"
    check_stored_workbook(path.read_bytes(), ArchiveLimits(), profile=mica_layout("pins"))


@pytest.mark.parametrize(
    ("caption", "header"),
    [
        (" HISTORICAL_REFERENCE", "Other"),
        ("HISTORICAL_REFERENCE\n", "Other"),
        ("\u3000PLANNED_USE\u3000", "Future"),
        ("historical_reference", "Earlier"),
        ("HISTORICAL_REFERENCE: old order", "Earlier"),
        ("PLANNED_USE（2025）", "Future"),
        ("CURRENT_ORDER wrapped note", "Second sheet"),
        ("HISTORICAL_\nREFERENCE", "Other"),
        ("HISTORICAL\n_ REFERENCE", "Archive"),
        (" PLaN\u3000NED_\tUSE ", "Future"),
        ("CU\nRRENT_ORD\nER", "Second sheet"),
        ("Prior table", "Prior ord\ner connection"),
        ("Prior table", "PriOr OrDeRCoNNECTion"),
        ("Prior table", " Prior order connection "),
        ("Prior table", "Prior order\nconnection"),
    ],
)
def test_presentation_whitespace_cannot_hide_a_second_table(tmp_path, caption, header):
    path = tmp_path / "next.xlsx"
    with _edit(path) as (sheet, _):
        rows = sheet.find(NS + "sheetData")
        for number, value in [(8, caption), (9, header), (10, "past")]:
            row = etree.SubElement(rows, NS + "row", r=str(number))
            cell = etree.SubElement(row, NS + "c", r=f"B{number}", t="inlineStr")
            etree.SubElement(etree.SubElement(cell, NS + "is"), NS + "t").text = value
    result = parse(path, "pins")
    blocks = {b.locator.cells[0]: b for b in result.source_blocks}
    assert not result.completeness.complete
    assert blocks["B8"].raw_text == caption
    assert blocks["B9"].raw_text == header
    assert blocks["B8"].locator.text_span.end == len(caption)
    assert blocks["B9"].locator.text_span.end == len(header)
    assert blocks["B10"].effective_status == "UNRESOLVED"
    assert "B10" not in assertions_by_cell(result)
    assert assertions_by_cell(result)["B6"].value == "DIAL-A"
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        check_stored_workbook(path.read_bytes(), ArchiveLimits(), profile=mica_layout("pins"))


@pytest.mark.parametrize(
    ("cell", "caption", "field"),
    [
        ("A2", "CURRENT_\nORDER", "scope_text"),
        ("D3", "Signe\nd by", "header"),
        ("D3", "Signedby", "header"),
    ],
)
def test_only_exact_labels_can_authorize_the_first_table(tmp_path, cell, caption, field):
    doc = scoped_trial(tmp_path)[0]
    path = Path(doc.original_path)
    with _edit(path, path) as (sheet, _):
        _cell(sheet, cell).find(f"{NS}is/{NS}t").text = caption
    result = _preview(_repin(doc))
    assert not result.completeness.complete
    [block] = [b for b in result.source_blocks if b.locator.cells == ("D4",)]
    assert block.formatting[field] == caption
    assert "D4" not in assertions_by_cell(result)


def _adjacent_trim(tmp_path, caption, *, heading="multiple", fitted=False):
    from openpyxl import load_workbook

    docs = scoped_trial(tmp_path)
    path = Path(docs[0].original_path)
    book = load_workbook(path)
    sheet = book["trim"]
    assert sheet["A7"].value == "Call lamp"
    sheet.delete_rows(7)
    if caption:
        sheet.append([caption])
        if heading == "multiple":
            sheet.append(["Historic item", "Old fitment", None, "Historic signatory"])
        elif heading == "single":
            sheet.append(["Prior instruction"])
        elif heading == "gap":
            sheet.append([None, "/", None, " "])
        sheet.append(["Call lamp", fitted, None, "trim desk"])
    book.save(path)
    book.close()
    docs[0] = _repin(docs[0])
    return docs


@pytest.mark.parametrize(
    "caption,heading,fitted",
    [
        ("HISTORICAL_REFERENCE", "multiple", False),
        ("PLANNED_USE", "multiple", True),
        ("HISTORICAL_REFERENCE with a note", "multiple", False),
        ("HISTORICAL_REFERENCE: previous order", "multiple", False),
        ("HISTORICAL_REFERENCE（2024）", "multiple", False),
        ("PLANNED_USE：next season", "multiple", False),
        ("  HistORICAL_\nREFERENCE，旧订单", "single", True),
        ("PLANNED_USE/next", "gap", False),
        ("CURRENT_ORDER—second schedule", "none", True),
        ("PLANNED_\nUSE next season", "multiple", False),
        ("  HistORICAL_\nREFERENCE  ", "multiple", False),
        ("HISTORICAL_REFERENCE", "single", True),
        ("HISTORICAL_REFERENCE", "gap", False),
        ("HISTORICAL_REFERENCE", "none", False),
    ],
)
def test_adjacent_scope_cannot_supply_current_signed_fitment(
    tmp_path, release, caption, heading, fitted
):
    from busconfig.pipeline import run_pipeline

    docs = _adjacent_trim(tmp_path, caption, heading=heading, fitted=fitted)
    order, receipts = inspect_order_sources(docs, release)
    result = next(p for p in receipts if p.document.role == "trim")
    assert not result.completeness.complete
    assert {i.code for i in result.issues} == {"PARSE_INCOMPLETE"}
    last = 8 if heading == "none" else 9
    assert f"trim!A7:D{last}" in result.completeness.unsupported_regions
    cells = {b.locator.cells[0]: b for b in result.source_blocks}
    assert cells["A7"].raw_text == caption
    assert cells["A7"].locator.text_span.end == len(caption)
    assert cells[f"B{last}"].raw_text == str(fitted)
    for cell in ("A7", f"A{last}", f"B{last}", f"D{last}"):
        assert cells[cell].effective_status == "UNRESOLVED"
        assert cells[cell].formatting["statement_scope"] is None
        assert cell not in assertions_by_cell(result)
    assert assertions_by_cell(result)["B6"].value is False
    lamp = next(d for d in order.root_demands if d.function_id == "F-LAMP")
    assert lamp.demand_state == "UNDETERMINED"
    assert not run_pipeline(order, release).validation.approval_eligible
    raw = Path(docs[0].original_path).read_bytes()
    check_stored_workbook(raw, ArchiveLimits(), require_visible=False, profile=mica_layout("trim"))
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        check_stored_workbook(raw, ArchiveLimits(), profile=mica_layout("trim"))


@pytest.mark.parametrize(
    "label",
    [
        "HISTORICAL_REFERENCE_extra",
        "HISTORICAL_REFERENCE2024: a record",
        "PLANNED_USE说明",
        "HISTORICAL_REFER:ENCE",
        "note about HISTORICAL_REFERENCE",
        "Signe\nd by the trim desk",
    ],
)
def test_partial_text_with_another_record_keeps_its_field(tmp_path, label):
    docs = _adjacent_trim(tmp_path, label, heading="none")
    result = _preview(docs[0])
    assert result.completeness.complete
    assert assertions_by_cell(result)["A7"].raw_text == label
    assert assertions_by_cell(result)["B8"].value is False
    raw = Path(docs[0].original_path).read_bytes()
    check_stored_workbook(raw, ArchiveLimits(), profile=mica_layout("trim"))


@pytest.mark.parametrize(
    "caption", ["HISTORICAL_REFERENCE", "PLANNED_USE next season", "Planned_\nuse：schedule"]
)
def test_adjacent_scope_keeps_caption_side_notes_unresolved(tmp_path, caption):
    from openpyxl import load_workbook

    doc = _adjacent_trim(tmp_path, caption)[0]
    path = Path(doc.original_path)
    book = load_workbook(path)
    book["trim"]["D7"] = "From 2025"
    book.save(path)
    book.close()
    for version in ("xlsx-structure-v1", doc.parser_version):
        result = _preview(_repin(doc).model_copy(update={"parser_version": version}))
        assert not result.completeness.complete
        cells = {b.locator.cells[0]: b for b in result.source_blocks}
        assert cells["D7"].raw_text == "From 2025"
        assert cells["B9"].raw_text == "False"
        for cell in ("A7", "D7", "A8", "B9", "D9"):
            assert cells[cell].effective_status == "UNRESOLVED"
            assert cells[cell].formatting["statement_scope"] is None
            assert cell not in assertions_by_cell(result)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        check_stored_workbook(path.read_bytes(), ArchiveLimits(), profile=mica_layout("trim"))


@pytest.mark.parametrize("caption", ["HISTORICAL_REFERENCE", "PLANNED_USE next season"])
@pytest.mark.parametrize(
    "boundary", ["Current connection", "PLANNED_USE", "Current connection|Device"]
)
def test_later_header_keeps_intervening_bindings_out_of_current_facts(
    tmp_path, release, caption, boundary
):
    def append_section(sheet):
        sheet.append([caption])
        sheet.append([None, "DIAL-B"])
        sheet.append([None, *boundary.split("|")])
        sheet.append(["Shelf dial", "DIAL-C"])

    doc = workbook(
        tmp_path,
        "pins",
        {
            "Device": "Shelf dial",
            "Current connection": "DIAL-A",
            "Loom note": "Reed collar",
            "Planned use": "spare",
            "Prior order connection": "DIAL-C",
        },
        edit=append_section,
        version="v1",
    )
    order, [report] = inspect_order_sources([doc], release)
    assert all(a.value != "DIAL-B" for a in order.assertions)
    assert all(f.value != "DIAL-B" for f in order.facts)
    assert any(f.property == "binding" and f.value == "DIAL-A" for f in order.facts)
    for result in (
        report,
        _preview(doc.model_copy(update={"parser_version": "xlsx-structure-v1"})),
    ):
        assert not result.completeness.complete
        cells = {b.locator.cells[0]: b for b in result.source_blocks}
        assert cells["A5"].raw_text == caption
        assert cells["B6"].raw_text == "DIAL-B"
        for cell in ("A5", "B6", "B7", "B8"):
            assert cells[cell].effective_status == "UNRESOLVED"
            assert cells[cell].formatting["statement_scope"] is None
            assert cell not in assertions_by_cell(result)


def test_scope_note_matching_keeps_the_complete_custom_header(tmp_path):
    from openpyxl import load_workbook

    doc = scoped_trial(tmp_path)[0]
    profile = mica_layout("trim", doc.layout_profile)
    label = "HISTORICAL_REFERENCE: owner"
    data = profile.model_dump(mode="json")
    headers = data["required_headers"]["CURRENT_ORDER"]
    headers[headers.index("Signed by")] = label
    profile = type(profile).model_validate(data)
    path = Path(doc.original_path)
    book = load_workbook(path)
    sheet = book["trim"]
    assert sheet["D3"].value == "Signed by"
    sheet["D3"] = sheet["D8"] = label
    sheet["D9"] = "earlier owner"
    book.save(path)
    book.close()
    parsed = parse_xlsx(_repin(doc), profile)
    assert assertions_by_cell(parsed)["D7"].value == "trim desk"
    assert not parsed.completeness.complete
    assert "trim!D8:D9" in parsed.completeness.unsupported_regions
    assert "D9" not in assertions_by_cell(parsed)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        check_stored_workbook(path.read_bytes(), ArchiveLimits(), profile=profile)


def test_cached_caption_with_punctuation_can_warn_but_cannot_supply_a_claim(tmp_path):
    doc = _adjacent_trim(tmp_path, "schedule")[0]
    path = Path(doc.original_path)
    caption = "HISTORICAL_REFERENCE: prior schedule"
    with _edit(path, path) as (sheet, _):
        _write_cell(sheet, "A7", caption, expression='"schedule"', kind="str")
    for version in (doc.parser_version, "xlsx-structure-v1"):
        parsed = _preview(_repin(doc).model_copy(update={"parser_version": version}))
        assert "trim!A7:D9" in parsed.completeness.unsupported_regions
        cells = {b.locator.cells[0]: b for b in parsed.source_blocks}
        assert cells["B9"].effective_status == "UNRESOLVED"
        assert "B9" not in assertions_by_cell(parsed)
        if version == doc.parser_version:
            assert cells["A7"].formatting["cached_value"] == caption
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        check_stored_workbook(path.read_bytes(), ArchiveLimits(), profile=mica_layout("trim"))


def _obscure_trailing_rows(doc, value):
    from openpyxl import load_workbook

    path = Path(doc.original_path)
    book = load_workbook(path)
    sheet = book["trim"]
    sheet.row_dimensions[7].hidden = True
    sheet.row_dimensions[9].hidden = True
    sheet.column_dimensions["B"].hidden = True
    sheet.sheet_view.showZeros = False
    sheet["B9"] = value
    book.save(path)
    book.close()
    if value == "=1-1":
        with _edit(path, path) as (sheet, _):
            _write_cell(sheet, "B9", "0", expression="1-1")
    return _repin(doc)


@pytest.mark.parametrize("version", ["xlsx-structure-v1", "xlsx-values-v2"])
@pytest.mark.parametrize("value", [0, False, "=1-1"])
def test_unresolved_scope_still_reports_native_visibility(tmp_path, version, value):
    doc = _adjacent_trim(tmp_path, "PLANNED_USE")[0]
    original = _obscure_trailing_rows(doc, value)
    result = _preview(original.model_copy(update={"parser_version": version}))
    assert not result.completeness.complete
    cells = {b.locator.cells[0]: b for b in result.source_blocks}
    for address in ("A7", "A8", "B8", "A9", "B9", "D9"):
        block = cells[address]
        assert block.formatting["row_hidden"] is (address[-1] in "79")
        assert block.formatting.get("column_hidden", False) is (address[0] == "B")
        assert block.effective_status == "UNRESOLVED"
        assert block.formatting["statement_scope"] is None
        assert address not in assertions_by_cell(result)
    messages = [i.message for i in result.issues]
    for row in (7, 9):
        assert messages.count(f"trim!{row}:{row}: hidden data row") == 1
    target = cells["B9"]
    assert target.raw_text == str(value)
    if type(value) is int:
        assert "zero" in target.formatting["format_review"]
        assert f"trim!B9: {target.formatting['format_review']}" in messages
    if value is False:
        assert target.formatting["data_type"] == "b"
        assert "format_review" not in target.formatting
    if value == "=1-1":
        if version == "xlsx-values-v2":
            assert type(target.formatting["cached_value"]) is int
            assert target.formatting["cached_value"] == 0
            assert target.formatting["formula_cell"] == "B9"
            assert [i.code for i in result.issues if target.block_id in i.evidence_ids] == [
                "FORMULA_CACHE_UNVERIFIED"
            ]
        else:
            assert "cached_value" not in target.formatting
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        check_stored_workbook(
            Path(original.original_path).read_bytes(), ArchiveLimits(), profile=mica_layout("trim")
        )


def _blocked_schedule_signature(site, decision, *, preflight):
    from tests.integration.test_export_api import export_request

    url = "/decisions/" + decision["decision_revision_id"]
    current = site.get(url)
    # Only an otherwise approvable draft gets an extra workbook preflight on GET.
    # The approval endpoint always inspects the original again.
    assert current["source_problem"] == preflight
    assert not current["can_approve"]
    command = export_request(decision)
    del command["kind"], command["scope"]
    command["reason"] = "Verify only current signatures"
    blocked = site.post(url + "/approvals", "first", command, 409)
    assert blocked["code"] == "WORKBOOK_POLICY_CHANGED"
    assert site.runner.repo.current_approval("TRIAL") is None


@pytest.mark.parametrize(
    "caption,obscured",
    [
        ("HISTORICAL_REFERENCE", False),
        ("HISTORICAL_REFERENCE", True),
        ("HISTORICAL_REFERENCE: previous order", False),
        ("PLANNED_USE：next season", True),
    ],
)
def test_adjacent_scope_correction_needs_a_new_current_schedule(
    site, release, tmp_path, caption, obscured
):
    from tests.http_cases import create
    from tests.integration.test_export_api import approve_request
    from tests.integration.test_visibility_upgrade import _run, _upload

    repo = site.runner.repo
    repo.install(release)
    create(site, release.snapshot_id)
    original = _adjacent_trim(tmp_path, caption)
    if obscured:
        original[0] = _obscure_trailing_rows(original[0], False)
    _upload(site, original, "two-tables")
    preview = site.get("/orders/TRIAL/imports/IN-1")
    assert not preview["complete"]
    first = _run(site, release, 1)
    assert not first["approval_eligible"]
    _blocked_schedule_signature(site, first, preflight=None)
    rid = first["decision_revision_id"]
    evidence = repo.evidence(rid)
    old = next(
        b
        for b in evidence.order.source_blocks
        if b.locator.sheet == "trim" and b.locator.cells == ("B9",)
    )
    assert old.raw_text == "False" and old.effective_status == "UNRESOLVED"
    assert old.formatting["data_type"] == "b"
    if obscured:
        assert old.formatting["row_hidden"] and old.formatting["column_hidden"]

    folder = tmp_path / "corrected"
    folder.mkdir()
    corrected = scoped_trial(folder)
    upload = _upload(site, corrected, "single-table", 1, rid, full=True)
    assert upload["input_generation"] == 2
    assert site.get("/orders/TRIAL/imports/IN-2")["complete"]
    second = _run(site, release, 2, rid)
    assert second["can_approve"]
    assert approve_request(site, second)["validation_hash"] == second["validation_hash"]
    assert site.get("/orders/TRIAL/imports/IN-1") == preview
    assert repo.evidence(rid) == evidence


@pytest.mark.parametrize("signed", [False, True])
@pytest.mark.parametrize("caption", ["HISTORICAL_REFERENCE", "HISTORICAL_REFERENCE（2024）"])
def test_adjacent_scope_recheck_distinguishes_new_and_recorded_signature(
    site, release, tmp_path, monkeypatch, signed, caption
):
    from busconfig.ingest import xlsx_parser
    from tests.http_cases import create
    from tests.integration.test_export_api import approve_request
    from tests.integration.test_visibility_upgrade import _run, _upload

    docs = _adjacent_trim(tmp_path, caption)
    repo = site.runner.repo
    repo.install(release)
    create(site, release.snapshot_id)
    with monkeypatch.context() as old:
        if caption == "HISTORICAL_REFERENCE":
            # Simulate the former table boundary and its package pin.
            old.setattr(xlsx_parser, "PACKAGE_VERSION", "xlsx-package-v25")
            old.setattr(
                xlsx_parser,
                "_table_rows",
                lambda sheet, rows, header, profile, caches: (
                    sorted(r for r in rows if r > header),
                    [],
                ),
            )
        else:
            # v26 missed the annotated caption, not the rest of the table checks.
            original = xlsx_parser._starts_with_scope
            old.setattr(xlsx_parser, "PACKAGE_VERSION", "xlsx-package-v26")
            old.setattr(
                xlsx_parser,
                "_starts_with_scope",
                lambda text, scopes: text != caption and original(text, scopes),
            )
        _upload(site, docs, "import")
        prior = _run(site, release, 1)
        assert prior["can_approve"]
        if signed:
            approval = approve_request(site, prior)
    rid = prior["decision_revision_id"]
    original = repo.evidence(rid)
    if signed:
        assert approve_request(site, prior) == approval
        assert (
            site.get("/orders/TRIAL")["current_approval"]["validation_hash"]
            == approval["validation_hash"]
        )
    else:
        _blocked_schedule_signature(site, prior, preflight="WORKBOOK_POLICY_CHANGED")
    assert repo.evidence(rid) == original
    assert site.get("/orders/TRIAL/imports/IN-1")["complete"]


def test_wrapped_body_text_does_not_end_a_table_on_a_partial_match(tmp_path):
    doc = scoped_trial(tmp_path)[0]
    path = Path(doc.original_path)
    label = "Signe\nd by the trim desk"
    with _edit(path, path) as (sheet, _):
        _cell(sheet, "D4").find(f"{NS}is/{NS}t").text = label
    result = _preview(_repin(doc))
    assert result.completeness.complete
    assert assertions_by_cell(result)["D4"].raw_text == label
    check_stored_workbook(path.read_bytes(), ArchiveLimits(), profile=mica_layout("trim"))


@pytest.mark.parametrize(
    "caption", ["HISTORICAL_REFERENCE", "HISTORICAL_REFERENCE ", "HISTORICAL_\nREFERENCE"]
)
def test_link_only_gap_is_rechecked_before_the_first_signature(
    site, release, tmp_path, monkeypatch, caption
):
    from busconfig.ingest import xlsx_parser
    from tests.http_cases import create
    from tests.integration.test_export_api import export_request
    from tests.integration.test_visibility_upgrade import _run, _upload

    docs = scoped_trial(tmp_path)
    path = Path(docs[0].original_path)
    with _edit(path, path) as (sheet, _):
        rows = sheet.find(NS + "sheetData")
        for r, text in [(9, caption), (10, "Another signature"), (11, "prior desk")]:
            row = etree.SubElement(rows, NS + "row", r=str(r))
            cell = etree.SubElement(row, NS + "c", r=f"D{r}", t="inlineStr")
            etree.SubElement(etree.SubElement(cell, NS + "is"), NS + "t").text = text
        _link(sheet, "C8", "trim!A4")
    docs[0] = _repin(docs[0])
    result = _preview(docs[0])
    assert not result.completeness.complete
    assert "D11" not in assertions_by_cell(result)
    check_stored_workbook(
        path.read_bytes(), ArchiveLimits(), require_visible=False, profile=mica_layout("trim")
    )
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        check_stored_workbook(path.read_bytes(), ArchiveLimits(), profile=mica_layout("trim"))

    # Simulate only the previous decision about where this one table ended.
    # Keep the actual documents, PostgreSQL registry and application paths.
    repo = site.runner.repo
    repo.install(release)
    create(site, release.snapshot_id)
    with monkeypatch.context() as earlier:

        def original(sheet, rows, header_row, profile, caches):
            return sorted(r for r in rows if r > header_row), []

        earlier.setattr(xlsx_parser, "_table_rows", original)
        _upload(site, docs, "load")
        prior = _run(site, release, 1)
        assert prior["can_approve"]
    rid = prior["decision_revision_id"]
    url = "/decisions/" + rid
    view = site.get(url)
    assert view["source_problem"] == "WORKBOOK_POLICY_CHANGED" and not view["can_approve"]
    command = export_request(prior)
    del command["kind"], command["scope"]
    command["reason"] = "Check the old draft before signature"
    assert site.post(url + "/approvals", "first", command, 409)["code"] == "WORKBOOK_POLICY_CHANGED"
    assert repo.current_approval("TRIAL") is None
    assert site.get("/orders/TRIAL/imports/IN-1")["complete"]
