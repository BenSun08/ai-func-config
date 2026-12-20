"""Compare native order evidence and stored-workbook acceptance before projection."""

from contextlib import closing
from copy import deepcopy

import pytest
from lxml import etree
from openpyxl import Workbook, load_workbook
from openpyxl.xml.constants import REL_NS

from busconfig.domain.contracts import ArchiveLimits, ParseResult, ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import check_stored_workbook, check_worksheet_work, parse_xlsx
from busconfig.orders.native import inspect_order_sources, mica_layout
from tests.integration.test_native_order_markers import NS, PINS, _cell, _edit, _stored
from tests.integration.test_xlsx_parser import assertions_by_cell, parse, source_for


def _write_cell(sheet, address, value, *, kind="n", expression=None, **formula):
    cell = _cell(sheet, address)
    cell[:] = []
    cell.set("t", kind)
    if formula or expression is not None:
        etree.SubElement(cell, NS + "f", **formula).text = expression
    if value is not None:
        etree.SubElement(cell, NS + "v").text = value


def _reject(path, release):
    original = path.read_bytes()
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        check_worksheet_work(original, ArchiveLimits(), dense_rows=True, order=True)
    for strict in (True, False):
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX") as error:
            _stored(path, require_visible=strict)
        assert error.value.limits == ArchiveLimits()
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        parse(path, "pins")
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        inspect_order_sources([source_for(path, "pins")], release)
    assert path.read_bytes() == original


@pytest.mark.parametrize(
    "case",
    [
        "missing-part",
        "duplicate-list",
        "duplicate-workbook",
        "missing-relation",
        "missing-id",
        "reused-part",
        "no-sheets",
        "duplicate-relation",
        "duplicate-name",
        "duplicate-number",
        "wrong-relation",
    ],
)
def test_declared_sheet_cannot_disappear_or_alias_another(tmp_path, release, case):
    path = tmp_path / "declared.xlsx"
    with closing(load_workbook(PINS)) as book:
        book.create_sheet("supplement")["A1"] = "Extra restriction"
        book.save(path)
    with _edit(path, path) as (_, parts):
        if case == "missing-part":
            del parts["xl/worksheets/sheet2.xml"]
        elif case == "duplicate-workbook":
            manifest = etree.fromstring(parts["[Content_Types].xml"])
            other = deepcopy(next(t for t in manifest if t.get("PartName") == "/xl/workbook.xml"))
            other.set("PartName", "/xl/another.xml")
            manifest.append(other)
            parts["[Content_Types].xml"] = etree.tostring(manifest)
            parts["xl/another.xml"] = parts["xl/workbook.xml"]
        elif case == "duplicate-relation":
            key = "xl/_rels/workbook.xml.rels"
            rels = etree.fromstring(parts[key])
            rels.append(etree.Element(rels[0].tag, **rels[0].attrib))
            parts[key] = etree.tostring(rels)
        else:
            workbook = etree.fromstring(parts["xl/workbook.xml"])
            sheets = workbook.find(NS + "sheets")
            key = f"{{{REL_NS}}}id"
            if case == "no-sheets":
                sheets[:] = []
            elif case == "duplicate-list":
                reduced = deepcopy(sheets)
                del reduced[1]
                sheets.addnext(reduced)
            elif case == "duplicate-name":
                sheets[1].set("name", sheets[0].get("name").upper())
            elif case == "duplicate-number":
                sheets[1].set("sheetId", sheets[0].get("sheetId"))
            elif case == "wrong-relation":
                rels = etree.fromstring(parts["xl/_rels/workbook.xml.rels"])
                style = next(r for r in rels if r.get("Type").endswith("/styles"))
                sheets[1].set(key, style.get("Id"))
            elif case == "missing-id":
                del sheets[1].attrib[key]
            elif case == "missing-relation":
                sheets[1].set(key, "unbound")
            else:
                sheets[1].set(key, sheets[0].get(key))
            parts["xl/workbook.xml"] = etree.tostring(workbook)
    _reject(path, release)


@pytest.mark.parametrize(
    "case",
    [
        "two-expressions",
        "no-master",
        "no-member",
        "bad-master",
        "translation-error",
        "index-alias",
        "no-index",
        "bad-index",
        "outside",
        "member-ref",
        "reused-index",
        "wrong-anchor",
        "missing-anchor-address",
        "missing-member-address",
        "member-first",
    ],
)
def test_unrepresentable_shared_formula_is_a_typed_rejection(tmp_path, release, case):
    path = tmp_path / "shared.xlsx"
    with _edit(path) as (sheet, _):
        master = {"t": "shared", "si": "7", "ref": "B6:C6", "expression": "A6+1"}
        member = {"t": "shared", "si": "7"}
        if case == "two-expressions":
            member["expression"] = "A6+2"
        elif case == "no-master":
            master = member
        elif case == "no-member":
            member = {}
        elif case == "bad-master":
            master["expression"] = '("broken'
        elif case == "translation-error":
            master["expression"] = "ZZZ6+1"
        elif case == "index-alias":
            _write_cell(sheet, "D6", "3", expression="B6+1", t="shared", si="07", ref="D6")
        elif case == "no-index":
            del master["si"], member["si"]
        elif case == "bad-index":
            master["si"] = member["si"] = "-1"
        elif case == "outside":
            master["ref"] = "B6"
        elif case == "member-ref":
            member["ref"] = "B6:C6"
        elif case == "reused-index":
            _write_cell(sheet, "D6", "3", expression="B6+1", t="shared", si="7", ref="D6")
        elif case == "wrong-anchor":
            master["ref"] = "A6:C6"
        _write_cell(sheet, "B6", "2", **master)
        _write_cell(sheet, "C6", "4", **member)
        if case in {"missing-anchor-address", "missing-member-address"}:
            del _cell(sheet, "B6" if case == "missing-anchor-address" else "C6").attrib["r"]
        elif case == "member-first":
            _cell(sheet, "B6").addprevious(_cell(sheet, "C6"))
    _reject(path, release)


@pytest.mark.parametrize(
    "kind, ref, collision",
    [
        ("array", None, None),
        ("array", "C6:D6", None),
        ("array", "A6:B6", None),
        ("array", "B6:D6", "array"),
        ("array", "B6:D6", "normal"),
        ("array", "B6:D6", "dataTable"),
        ("array", "B6:D6", "shared"),
        ("dataTable", "B6:D6", "array"),
        ("dataTable", "A6:C6", None),
        ("array", "other!B6:C6", None),
        ("unsupported", "B6:D6", None),
    ],
)
def test_formula_output_has_only_one_local_owner(tmp_path, release, kind, ref, collision):
    path = tmp_path / "range.xlsx"
    with _edit(path) as (sheet, _):
        attrs = {"t": kind}
        if ref is not None:
            attrs["ref"] = ref
        if kind != "dataTable":
            attrs["expression"] = "A6+1"
        _write_cell(sheet, "B6", "1", **attrs)
        if collision:
            extra = {"t": collision}
            if collision != "normal":
                extra["ref"] = "C6"
            if collision == "shared":
                extra["si"] = "7"
            if collision != "dataTable":
                extra["expression"] = "B6+2"
            _write_cell(sheet, "C6", "3", **extra)
    _reject(path, release)


@pytest.mark.parametrize("kind", ["shared", "array", "dataTable"])
def test_formula_anchor_and_distinct_caches_remain_unverified(tmp_path, release, kind):
    path = tmp_path / "results.xlsx"
    with _edit(path) as (sheet, _):
        shared = {"t": "shared", "si": "12"} if kind == "shared" else {}
        expression = None if kind == "dataTable" else "A6+$A$1"
        attrs = shared or {"t": kind}
        _write_cell(sheet, "B6", "0", expression=expression, ref="B6:D6", **attrs)
        _write_cell(sheet, "C6", "0", kind="b", **shared)
        _write_cell(sheet, "D6", None, **shared)
    _stored(path)
    _stored(path, require_visible=False)
    _, [receipt] = inspect_order_sources([source_for(path, "pins")], release)
    assert not receipt.completeness.complete
    assert ParseResult.model_validate_json(receipt.model_dump_json()) == receipt
    by_cell = assertions_by_cell(receipt)
    blocks = {b.locator.cells[0]: b for b in receipt.source_blocks}
    if expression:
        assert blocks["B6"].raw_text == "=A6+$A$1"
    if shared:
        assert blocks["C6"].raw_text == "=B6+$A$1"
        assert blocks["D6"].raw_text == "=C6+$A$1"
    for address, value in [("B6", 0), ("C6", False), ("D6", None)]:
        target = blocks[address]
        assert target.locator.text_span.end == len(target.raw_text)
        assert target.formatting["formula_cell"] == "B6"
        cache = target.formatting["cached_value"]
        assert type(cache) is type(value) and cache == value
        assert target.effective_status == "UNRESOLVED"
        assert by_cell[address].value_state == ValueState.MISSING
        assert by_cell[address].value is None
        code = "FORMULA_CACHE_MISSING" if value is None else "FORMULA_CACHE_UNVERIFIED"
        assert any(
            i.code == code and i.evidence_ids == (target.block_id,) and i.severity == "BLOCKING"
            for i in receipt.issues
        )


@pytest.mark.parametrize("raw", ["2026-01-01ignore", "10:34:56.1234", "PT1Hignored", "2026-01-01T"])
@pytest.mark.parametrize("expression", [None, "TODAY()"])
def test_date_or_cached_date_must_be_consumed_in_full(tmp_path, release, raw, expression):
    path = tmp_path / "dates.xlsx"
    with _edit(path) as (sheet, _):
        _write_cell(sheet, "B6", raw, kind="d", expression=expression)
    _reject(path, release)


@pytest.mark.parametrize(
    "raw,decoded,visible",
    [
        ("2026-01-01", "2026-01-01", False),
        ("2026-01-01T10:20:30.123", "2026-01-01 10:20:30.123000", False),
        ("11:12:13", "11:12:13", True),
        ("PT1H", "1:00:00", True),
    ],
)
def test_complete_date_scalar_still_requires_type_review(tmp_path, raw, decoded, visible):
    path = tmp_path / "date.xlsx"
    with _edit(path) as (sheet, _):
        _write_cell(sheet, "B6", raw, kind="d")
    _stored(path, require_visible=False)
    parsed = parse(path, "pins")
    assert not parsed.completeness.complete
    assert assertions_by_cell(parsed)["B6"].value_state == ValueState.MISSING
    block = next(b for b in parsed.source_blocks if b.locator.cells == ("B6",))
    assert block.raw_text == decoded and block.effective_status == "UNRESOLVED"
    if visible:
        _stored(path)
        assert "format_review" not in block.formatting
    else:
        # General can render a calendar date as its serial number.
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
        assert "number format" in block.formatting["format_review"]


def test_distant_hyperlinks_are_bounded_before_order_projection(tmp_path):
    path = tmp_path / "links.xlsx"
    with _edit(path) as (sheet, _):
        links = etree.SubElement(sheet, NS + "hyperlinks")
        for ref in ("E51", "A6"):
            etree.SubElement(links, NS + "hyperlink", ref=ref, location="pins!A1")
    limits = ArchiveLimits(max_worksheet_cells=100)
    for strict in (True, False):
        with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT") as error:
            check_stored_workbook(path.read_bytes(), limits, require_visible=strict)
        assert error.value.member == "xl/worksheets/sheet1.xml"
        assert error.value.limits == limits
    with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
        parse_xlsx(source_for(path, "pins"), mica_layout("pins"), limits=limits)


@pytest.mark.parametrize("dense", [True, False])
def test_hyperlink_work_limit_is_inclusive_for_full_rectangle(tmp_path, dense):
    path = tmp_path / "union.xlsx"
    with closing(Workbook()) as book:
        sheet = book.active
        sheet["A1"] = "Only value"
        book.save(path)
    with _edit(path, path) as (sheet, _):
        links = etree.SubElement(sheet, NS + "hyperlinks")
        for ref in ("B2", "A4", "D1"):
            etree.SubElement(links, NS + "hyperlink", ref=ref, location="Sheet!A1")
    # One row, one cell, one grid position, three links, and the A1:D4 rectangle.
    for order in (True, False):
        check_worksheet_work(
            path.read_bytes(), ArchiveLimits(max_worksheet_cells=22), dense_rows=dense, order=order
        )
        with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
            check_worksheet_work(
                path.read_bytes(),
                ArchiveLimits(max_worksheet_cells=21),
                dense_rows=dense,
                order=order,
            )
