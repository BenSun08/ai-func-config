"""Native order bytes must survive decoding without silently choosing or concealing a value."""

from contextlib import closing, contextmanager
from copy import deepcopy
from zipfile import ZipFile

import pytest
from lxml import etree
from openpyxl import load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Font
from openpyxl.xml.constants import SHEET_MAIN_NS

from busconfig.domain.contracts import ArchiveLimits, ParseResult, ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import check_stored_workbook, parse_xlsx
from busconfig.orders.native import mica_layout
from tests.integration.test_xlsx_parser import (
    ANCHOR,
    SAMPLES,
    assertions_by_cell,
    parse,
    source_for,
)

NS = f"{{{SHEET_MAIN_NS}}}"
PINS = ANCHOR / "pins.xlsx"


@contextmanager
def _edit(path, source=PINS, sheet=1):
    with ZipFile(source) as original:
        parts = {name: original.read(name) for name in original.namelist()}
    key = f"xl/worksheets/sheet{sheet}.xml"
    root = etree.fromstring(parts[key])
    yield root, parts
    parts[key] = etree.tostring(root)
    with ZipFile(path, "w") as output:
        for name, content in parts.items():
            output.writestr(name, content)


def _cell(root, ref="B6"):
    return root.find(f".//{NS}c[@r='{ref}']")


def _stored(path, **options):
    check_stored_workbook(path.read_bytes(), ArchiveLimits(), **options)


def _rejected(path):
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        parse(path, "pins")
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path, require_visible=False)


def _unresolved(path):
    before = path.read_bytes()
    result = parse(path, "pins")
    assert not result.completeness.complete
    assert any(i.code == "PARSE_INCOMPLETE" and i.severity == "BLOCKING" for i in result.issues)
    assert ParseResult.model_validate_json(result.model_dump_json()) == result
    target = next(b for b in result.source_blocks if b.locator.cells == ("B6",))
    assert target.locator.sheet == "pins" and target.raw_text == "DIAL-A"
    assert target.locator.text_span.end == 6 and target.effective_status == "UNRESOLVED"
    assert "pins!B6" not in result.completeness.supported_regions
    observation = assertions_by_cell(result).get("B6")
    assert observation is None or observation.value_state == ValueState.MISSING
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)
    _stored(path, require_visible=False)
    assert before == path.read_bytes()
    return result, target


@pytest.mark.parametrize(
    "case",
    [
        "duplicate-row",
        "duplicate-cell",
        "different-row",
        "row-order",
        "bad-row",
        "bad-ref",
        "mixed",
        "two-texts",
        "two-runs-in-one",
        "nested",
        "duplicate-value",
        "duplicate-formula",
        "invalid-boolean",
        "invalid-number",
        "invalid-type",
        "invalid-style",
        "missing-string",
        "inline-loss",
        "merged-value",
        "extra-cell-text",
    ],
)
def test_unrepresentable_native_order_is_rejected_before_it_can_supply_evidence(tmp_path, case):
    path = tmp_path / "native.xlsx"
    with _edit(path) as (sheet, _):
        cell = _cell(sheet)
        row = cell.getparent()
        inline = cell.find(NS + "is")
        text = inline.find(NS + "t")
        if case == "duplicate-row":
            row.addnext(deepcopy(row))
        elif case == "duplicate-cell":
            cell.addnext(deepcopy(cell))
            text.text = "DIAL-B"
        elif case == "different-row":
            cell.set("r", "B7")
        elif case == "row-order":
            row.addprevious(etree.Element(NS + "row", r="7"))
        elif case == "bad-row":
            row.set("r", "0")
        elif case == "bad-ref":
            cell.set("r", "B0_6")
        elif case == "mixed":
            text.text = "DIAL-"
            etree.SubElement(etree.SubElement(inline, NS + "r"), NS + "t").text = "A"
        elif case in {"two-texts", "two-runs-in-one"}:
            if case == "two-runs-in-one":
                inline.remove(text)
                inline = etree.SubElement(inline, NS + "r")
                inline.append(text)
            text.text = "DIAL-B"
            etree.SubElement(inline, NS + "t").text = "DIAL-A"
        elif case == "nested":
            etree.SubElement(text, NS + "t").text = "DIAL-B"
        elif case == "duplicate-value":
            etree.SubElement(cell, NS + "v").text = "DIAL-B"
        elif case == "duplicate-formula":
            cell.remove(inline)
            cell.set("t", "n")
            for expression in ("1+1", "1+2"):
                etree.SubElement(cell, NS + "f").text = expression
        elif case in {"invalid-boolean", "invalid-number", "invalid-type", "missing-string"}:
            kind, raw = {
                "invalid-boolean": ("b", "2"),
                "invalid-number": ("n", "1_2"),
                "invalid-type": ("qty", "DIAL-A"),
                "missing-string": ("s", "-1"),
            }[case]
            cell.remove(inline)
            cell.set("t", kind)
            etree.SubElement(cell, NS + "v").text = raw
        elif case == "invalid-style":
            cell.set("s", "-1")
        elif case == "inline-loss":
            text.text = "x005F_DIAL-A"
        elif case == "merged-value":
            etree.SubElement(sheet.find(NS + "mergeCells"), NS + "mergeCell", ref="A6:B6")
        else:
            inline.tail = "DIAL-B"
    _rejected(path)


def _share(parts, cell):
    content_types = etree.fromstring(parts["[Content_Types].xml"])
    etree.SubElement(
        content_types,
        content_types.tag.replace("Types", "Override"),
        PartName="/xl/sharedStrings.xml",
        ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml",
    )
    parts["[Content_Types].xml"] = etree.tostring(content_types)
    rels = etree.fromstring(parts["xl/_rels/workbook.xml.rels"])
    etree.SubElement(
        rels,
        rels.tag.removesuffix("s"),
        Id="rId99",
        Target="sharedStrings.xml",
        Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings",
    )
    parts["xl/_rels/workbook.xml.rels"] = etree.tostring(rels)
    pool = etree.Element(NS + "sst", count="2", uniqueCount="2")
    etree.SubElement(etree.SubElement(pool, NS + "si"), NS + "t").text = "x005F_UNUSED"
    item = cell.find(NS + "is")
    cell.remove(item)
    item.tag = NS + "si"
    pool.append(item)
    cell.set("t", "s")
    etree.SubElement(cell, NS + "v").text = "1"
    parts["xl/sharedStrings.xml"] = etree.tostring(pool)


@pytest.mark.parametrize("case", ["plain", "double", "struck", "loss", "bad-index"])
def test_shared_text_is_checked_at_the_referenced_index(tmp_path, case):
    path = tmp_path / "shared.xlsx"
    with _edit(path) as (sheet, parts):
        cell = _cell(sheet)
        value = cell.find(NS + "is")
        text = value.find(NS + "t")
        if case == "double":
            etree.SubElement(value, NS + "t").text = "DIAL-B"
        elif case == "struck":
            value.remove(text)
            run = etree.SubElement(value, NS + "r")
            etree.SubElement(etree.SubElement(run, NS + "rPr"), NS + "strike")
            run.append(text)
        elif case == "loss":
            text.text = "x005F_DIAL-A"
        _share(parts, cell)
        if case == "bad-index":
            cell.find(NS + "v").text = "2"
    if case == "plain":
        assert assertions_by_cell(parse(path, "pins"))["B6"].value == "DIAL-A"
        _stored(path)
    elif case == "struck":
        _unresolved(path)
    else:
        _rejected(path)


@pytest.mark.parametrize(
    "case",
    [
        "zero-width",
        "zero-height",
        "default-width",
        "default-height",
        "default-hidden",
        "zero-header",
        "hidden-row",
        "hidden-scope",
        "title",
        "strike",
        "base-style",
        "x14",
    ],
)
def test_formatting_preserves_unresolved_evidence_and_blocks_a_new_signature(tmp_path, case):
    path = tmp_path / "review.xlsx"
    with _edit(path) as (sheet, parts):
        cell = _cell(sheet)
        defaults = sheet.find(NS + "sheetFormatPr")
        column = sheet.find(f".//{NS}col[@min='2']")
        if case == "zero-width":
            column.set("width", "0")
        elif case == "zero-height":
            cell.getparent().set("ht", "0")
        elif case == "default-width":
            defaults.set("defaultColWidth", "0")
            column.getparent().remove(column)
        elif case == "default-height":
            defaults.set("defaultRowHeight", "0")
        elif case == "default-hidden":
            defaults.set("zeroHeight", "1")
        elif case == "zero-header":
            _cell(sheet, "B5").getparent().set("ht", "0")
        elif case == "hidden-row":
            cell.getparent().set("hidden", "1")
        elif case == "hidden-scope":
            sheet.find(f".//{NS}col[@min='1']").set("hidden", "1")
        elif case == "title":
            _cell(sheet, "A1").getparent().set("hidden", "1")
        elif case in {"strike", "base-style"}:
            styles = etree.fromstring(parts["xl/styles.xml"])
            fonts = styles.find(NS + "fonts")
            xfs = styles.find(NS + "cellXfs")
            bases = styles.find(NS + "cellStyleXfs")
            etree.SubElement(etree.SubElement(fonts, NS + "font"), NS + "strike")
            if case == "base-style":
                etree.SubElement(bases, NS + "xf", fontId=str(len(fonts) - 1))
                etree.SubElement(xfs, NS + "xf", xfId=str(len(bases) - 1), applyFont="0")
            else:
                etree.SubElement(xfs, NS + "xf", fontId=str(len(fonts) - 1))
            for node in (fonts, xfs, bases):
                node.set("count", str(len(node)))
            cell.set("s", str(len(xfs) - 1))
            parts["xl/styles.xml"] = etree.tostring(styles)
        else:
            x14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
            xm = "{http://schemas.microsoft.com/office/excel/2006/main}"
            ext = etree.SubElement(
                etree.SubElement(sheet, NS + "extLst"),
                NS + "ext",
                uri="{78C0D931-6437-407D-A8EE-F0AAD7539E65}",
            )
            group = etree.SubElement(ext, x14 + "conditionalFormattings")
            region = etree.SubElement(group, x14 + "conditionalFormatting")
            rule = etree.SubElement(region, x14 + "cfRule", type="expression", priority="1")
            etree.SubElement(rule, xm + "f").text = "1=0"
            font = etree.SubElement(etree.SubElement(rule, x14 + "dxf"), NS + "font")
            etree.SubElement(font, NS + "strike")
            etree.SubElement(region, xm + "sqref").text = "Z1 B6"
    _, target = _unresolved(path)
    if case in {"zero-height", "hidden-row"}:
        assert target.formatting["row_hidden"]
    if case in {"zero-width", "default-width"}:
        assert target.formatting["column_hidden"]


@pytest.mark.parametrize("address", ["B6:B1048576", "B5", "A4", "B6 D6"])
def test_conditional_strike_affects_only_the_relevant_scopes(tmp_path, address):
    path = tmp_path / "condition.xlsx"
    with closing(load_workbook(PINS, keep_links=False)) as book:
        book["pins"].conditional_formatting.add(
            address, FormulaRule(formula=["1=0"], font=Font(strike=True))
        )
        book.save(path)
    result, _ = _unresolved(path)
    observed = assertions_by_cell(result)
    assert observed["E6"].statement_scope == "PLANNED_USE"
    assert observed["E6"].value == "spare input"
    assert observed["D6"].statement_scope == "HISTORICAL_REFERENCE"
    if address == "B6 D6":
        assert observed["D6"].value_state == ValueState.MISSING
    else:
        assert observed["D6"].value == "DIAL-B"


def test_unrelated_formatting_and_positive_width_overrides_remain_inert(tmp_path):
    path = tmp_path / "visible.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book["pins"]
        sheet.sheet_format.defaultColWidth = 0
        sheet.row_dimensions[999].hidden = True
        sheet.column_dimensions["Z"].hidden = True
        sheet.conditional_formatting.add(
            "Z2:Z1048576", FormulaRule(formula=["1=1"], font=Font(strike=True))
        )
        sheet.conditional_formatting.add(
            "B6", FormulaRule(formula=["1=1"], font=Font(strike=False, b=True))
        )
        book.save(path)
    assert parse(path, "pins").completeness.complete
    _stored(path)


@pytest.mark.parametrize(
    "folder, name, number", [("M38-r1", "submission", 1), ("M42-r2", "parent-decision", 2)]
)
def test_stored_recheck_includes_selection_worksheets(tmp_path, folder, name, number):
    source = ANCHOR.parent / folder / f"{name}.xlsx"
    _stored(source)
    path = tmp_path / "choice.xlsx"
    with _edit(path, source, number) as (sheet, _):
        _cell(sheet, "B2").getparent().set("ht", "0")
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


def test_stored_recheck_has_the_same_worksheet_work_limit_as_intake():
    with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
        check_stored_workbook(PINS.read_bytes(), ArchiveLimits(max_worksheet_cells=3))


def test_stored_recheck_preserves_ordinary_formula_and_cache_review():
    path = SAMPLES / "value-rules/switches.xlsx"
    _stored(path, require_visible=False)


def test_condition_scan_does_not_expand_whole_sheet_ranges(tmp_path):
    path = tmp_path / "whole.xlsx"
    with closing(load_workbook(PINS)) as book:
        book["pins"].conditional_formatting.add(
            "A1:XFD1048576", FormulaRule(formula=["FALSE()"], font=Font(strike=True))
        )
        book.save(path)
    result = parse_xlsx(
        source_for(path, "pins"), mica_layout("pins"), limits=ArchiveLimits(max_worksheet_cells=100)
    )
    assert not result.completeness.complete
    assert all(b.effective_status == "UNRESOLVED" for b in result.source_blocks)


@pytest.mark.parametrize("kind", ["b", "n", "str"])
def test_formula_with_empty_cache_remains_unknown(tmp_path, kind):
    path = tmp_path / "empty-cache.xlsx"
    with _edit(path) as (sheet, _):
        cell = _cell(sheet)
        cell.set("t", kind)
        cell.remove(cell.find(NS + "is"))
        etree.SubElement(cell, NS + "f").text = "TRUE()"
        etree.SubElement(cell, NS + "v")
    parsed = parse(path, "pins")
    assertion = assertions_by_cell(parsed)["B6"]
    assert assertion.raw_text == "=TRUE()" and assertion.value_state == ValueState.MISSING
    assert any(issue.code == "FORMULA_CACHE_MISSING" for issue in parsed.issues)
    _stored(path, require_visible=False)


@pytest.mark.parametrize("shared", [True, False])
def test_legal_runs_preserve_text_and_ignore_phonetic_annotations(tmp_path, shared):
    path = tmp_path / "annotated.xlsx"
    with _edit(path) as (sheet, parts):
        cell = _cell(sheet)
        inline = cell.find(NS + "is")
        inline.remove(inline.find(NS + "t"))
        for value in ("DIAL-", "A"):
            run = etree.SubElement(inline, NS + "r")
            etree.SubElement(etree.SubElement(run, NS + "rPr"), NS + "b")
            etree.SubElement(run, NS + "t").text = value
        annotation = etree.SubElement(inline, NS + "rPh", sb="0", eb="1")
        etree.SubElement(annotation, NS + "t").text = "phonetic only"
        if shared:
            _share(parts, cell)
    parsed = parse(path, "pins")
    target = next(b for b in parsed.source_blocks if b.locator.cells == ("B6",))
    assert target.raw_text == "DIAL-A" and target.effective_status == "UNRESOLVED"
    assert assertions_by_cell(parsed)["B6"].value_state == ValueState.MISSING
    _stored(path, require_visible=False)


@pytest.mark.parametrize(
    "case",
    [
        "orphan",
        "bounds",
        "inline-formula",
        "invalid-dxf",
        "duplicate-default",
        "early-merge",
        "invalid-width",
        "invalid-height",
    ],
)
def test_invalid_native_markup_cannot_bypass_review_by_being_discarded(tmp_path, case):
    path = tmp_path / "dropped.xlsx"
    with _edit(path) as (sheet, _):
        cell = _cell(sheet)
        if case == "orphan":
            cell.getparent().addnext(deepcopy(cell))
        elif case == "bounds":
            row = cell.getparent()
            row.set("r", "1048577")
            for item in row:
                item.set("r", item.get("r").replace("6", "1048577"))
        elif case == "inline-formula":
            cell.insert(0, etree.Element(NS + "f"))
            cell[0].text = "1+1"
        elif case == "duplicate-default":
            defaults = sheet.find(NS + "sheetFormatPr")
            defaults.addnext(deepcopy(defaults))
            defaults.set("zeroHeight", "1")
        elif case == "early-merge":
            merges = sheet.find(NS + "mergeCells")
            etree.SubElement(merges, NS + "mergeCell", ref="A6:B6")
            sheet.find(NS + "sheetData").addprevious(merges)
        elif case == "invalid-width":
            sheet.find(f".//{NS}col[@min='2']").set("width", "NaN")
        elif case == "invalid-height":
            cell.getparent().set("ht", "-2")
        else:
            block = etree.SubElement(sheet, NS + "conditionalFormatting", sqref="B6")
            etree.SubElement(block, NS + "cfRule", type="expression", dxfId="999")
    _rejected(path)


def test_hidden_historical_selections_are_not_restored_as_visible(tmp_path):
    source = ANCHOR.parent / "M42-r2/parent-decision.xlsx"
    path = tmp_path / "history.xlsx"
    with _edit(path, source, 2) as (_, parts):
        book = etree.fromstring(parts["xl/workbook.xml"])
        book.find(f".//{NS}sheet[@name='Selections']").set("state", "veryHidden")
        parts["xl/workbook.xml"] = etree.tostring(book)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)
