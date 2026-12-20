"""Excel tables can change the displayed ink and background of a native value."""

from contextlib import closing
from copy import deepcopy
from shutil import copytree

import pytest
from lxml import etree
from openpyxl import load_workbook
from openpyxl.formatting.rule import Rule
from openpyxl.styles import Font
from openpyxl.styles.differential import DifferentialStyle
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.xml.constants import ARC_CONTENT_TYPES, ARC_STYLE, PKG_REL_NS, REL_NS

from busconfig.domain.contracts import ArchiveLimits, ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import check_stored_workbook, parse_xlsx
from busconfig.knowledge.snapshots import compile_knowledge
from busconfig.orders.native import inspect_order_sources, mica_layout
from tests.integration.test_native_order_markers import NS, PINS, _edit, _rejected, _stored
from tests.integration.test_native_profiles import LOGIC, SWITCH, workbook
from tests.integration.test_xlsx_parser import assertions_by_cell, parse, source_for
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs, _native_sheet
from tests.unit.test_knowledge_visibility import _edit as author

_PART = "xl/tables/table1.xml"
_RELS = "xl/worksheets/_rels/sheet1.xml.rels"


@pytest.mark.parametrize("region", ["B1:C1", "K1:L1", "B2:C2", "D4:D4"])
@pytest.mark.parametrize("merged", [False, True])
def test_named_table_beside_title_only_matters_on_source_grid(tmp_path, merged, region):
    def change(sheet):
        if merged:
            sheet.merge_cells("A1:K1")
        _table(sheet, region)

    doc = workbook(tmp_path, "logic", LOGIC, edit=change)
    preview = parse_xlsx(doc, mica_layout(doc.role, doc.layout_profile))
    path = tmp_path / "logic.xlsx"
    if not merged and region in {"B1:C1", "K1:L1"}:
        assert preview.completeness.complete and not preview.issues
        _stored(path)
    else:
        assert not preview.completeness.complete
        assert f"logic!{region}" in preview.completeness.unsupported_regions
        _stored(path, require_visible=False)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


def _table(sheet, address, *, style="TableStyleDark1", header=False, **options):
    table = Table(
        displayName=f"Values{len(sheet.tables) + 1}",
        ref=address,
        headerRowCount=int(header),
        **options,
    )
    if style is not None:
        table.tableStyleInfo = TableStyleInfo(name=style, showRowStripes=True)
    sheet.add_table(table)
    return table


@pytest.mark.parametrize("style", ["TableStyleDark1", None])
def test_table_fill_can_conceal_both_a_header_and_a_conditional_count(tmp_path, release, style):
    def edit(sheet):
        assert sheet["F3"].value == "Physical positions" and sheet["F4"].value == 2
        sheet["F3"].number_format = "[Black]@"
        rule = Rule(type="top10", rank=1, dxf=DifferentialStyle(font=Font(color="FF404040")))
        sheet.conditional_formatting.add("F4", rule)
        _table(sheet, "A3:P4", header=True, style=style)

    source = workbook(tmp_path, "switches", SWITCH, edit=edit)
    path = tmp_path / "switches.xlsx"
    original = path.read_bytes()
    order, (receipt,) = inspect_order_sources([source], release)
    [count] = [b for b in receipt.source_blocks if b.locator.cells == ("F4",)]
    assert count.raw_text == "2" and count.document_hash == source.byte_hash
    assert count.formatting["header_cell"] == "F3"
    assert receipt.completeness.complete is (style is None)
    positions = [f.value for f in order.facts if f.property == "positions"]
    if style is None:
        assert positions == [2] and count.effective_status == "CURRENT"
        _stored(path)
    else:
        assert not positions and count.effective_status == "UNRESOLVED"
        assert "switches!A3:P4" in receipt.completeness.unsupported_regions
        assert "switches!F" in receipt.completeness.unmapped_columns
        assert "A3:P4" in count.formatting["format_review"]
        assert any(i.code == "PARSE_INCOMPLETE" and i.severity == "BLOCKING" for i in order.issues)
        _stored(path, require_visible=False)
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
    assert path.read_bytes() == original


def test_only_observations_under_the_styled_range_require_review(tmp_path):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        _table(book.active, "B6:B1048576", style="PrivateStyle")
        book.save(path)
    limits = ArchiveLimits(max_worksheet_cells=100)
    parsed = parse_xlsx(source_for(path, "pins"), mica_layout("pins"), limits=limits)
    assert not parsed.completeness.complete
    cells = assertions_by_cell(parsed)
    assert cells["B6"].value_state == ValueState.MISSING
    assert cells["B6"].raw_text == "DIAL-A"
    assert cells["D6"].value == "DIAL-B" and cells["D6"].statement_scope == "HISTORICAL_REFERENCE"
    assert cells["E6"].statement_scope == "PLANNED_USE"
    assert "B6:B1048576" in next(i.message for i in parsed.issues if "pins!B6" in i.message)
    check_stored_workbook(path.read_bytes(), limits, require_visible=False)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        check_stored_workbook(path.read_bytes(), limits)


def test_missing_cell_under_an_active_header_keeps_its_blank_state(tmp_path):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        del book.active["B6"]
        _table(book.active, "B6:B7")
        book.save(path)
    result = parse(path, "pins")
    assert not result.completeness.complete
    [blank] = [b for b in result.source_blocks if b.locator.cells == ("B6",)]
    assert blank.raw_text == "" and blank.effective_status == "UNRESOLVED"
    assert assertions_by_cell(result)["B6"].value_state == ValueState.MISSING
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


@pytest.mark.parametrize(
    "folder,role,revision,title",
    [
        ("M38-r1", "submission", "TRIM-D4", "Submission"),
        ("M42-r2", "parent-decision", "CALL-D1", "Selections"),
        ("M42-r2", "parent-decision", "CALL-D1", "Decision"),
    ],
)
def test_external_choices_require_readable_tables_on_every_sheet(
    tmp_path, release, folder, role, revision, title
):
    path = tmp_path / "choices.xlsx"
    with closing(load_workbook(PINS.parent.parent / folder / f"{role}.xlsx")) as book:
        _table(book[title], "B1:C2", header=True)
        book.save(path)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        inspect_order_sources((source_for(PINS, "pins"), source_for(path, role, revision)), release)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


@pytest.mark.parametrize(
    "title,address",
    [
        ("Rules", "N1:O2"),
        ("AttributeDefinitions", "G2:H3"),
        ("ConfigAttributes", "G5:G6"),
    ],
)
def test_table_style_blocks_publication_at_the_original_area(tmp_path, title, address):
    bundle = copytree(ANCHORS, tmp_path / "bundle")
    with author(bundle, title) as sheet:
        _table(sheet, address, header=title == "Rules")
    draft = _blocked(bundle, title, address, "table style")
    if title == "Rules":
        assert draft.rules is None
    if title == "ConfigAttributes":
        assert {a.sheet_locator.cells[0] for a in draft.attributes.assertions} == {"A2", "A3", "A4"}


def test_outside_the_grid_and_plain_tables_leave_both_readers_unchanged(tmp_path):
    def decorate(sheet):
        _table(sheet, "XFD1:XFD1048576")
        _table(sheet, "B500:B504")
        _table(sheet, "A5:B6", style=None, header=sheet.title == "pins")

    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        decorate(book.active)
        book.save(path)
    parsed = parse(path, "pins")
    assert parsed.completeness.complete
    assert assertions_by_cell(parsed)["B6"].value == "DIAL-A"
    _stored(path)
    bundle = copytree(ANCHORS, tmp_path / "bundle")
    with author(bundle, "Rules") as sheet:
        decorate(sheet)
    assert compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()


def _pins_table(path):
    with closing(load_workbook(PINS)) as book:
        _table(book.active, "A5:C6", style=None, header=True)
        book.save(path)


@pytest.mark.parametrize("style_info", [False, True])
def test_default_style_for_new_tables_does_not_repaint_an_unnamed_table(tmp_path, style_info):
    path = tmp_path / "pins.xlsx"
    _pins_table(path)
    with _edit(path, path) as (_, parts):
        styles = etree.fromstring(parts[ARC_STYLE])
        styles.find(NS + "tableStyles").set("defaultTableStyle", "TableStyleDark1")
        parts[ARC_STYLE] = etree.tostring(styles)
        if style_info:
            table = etree.fromstring(parts[_PART])
            etree.SubElement(table, NS + "tableStyleInfo", showRowStripes="1")
            parts[_PART] = etree.tostring(table)
    parsed = parse(path, "pins")
    assert parsed.completeness.complete
    assert assertions_by_cell(parsed)["B6"].value == "DIAL-A"
    _stored(path)


@pytest.mark.parametrize("band", ["headerRow", "data"])
@pytest.mark.parametrize("source", ["table", "column"])
@pytest.mark.parametrize("kind", ["CellStyle", "DxfId"])
def test_explicit_table_formats_do_not_require_a_named_style(tmp_path, band, source, kind):
    path = tmp_path / "pins.xlsx"
    _pins_table(path)
    with _edit(path, path) as (_, parts):
        table = etree.fromstring(parts[_PART])
        scope = table if source == "table" else table.find(NS + "tableColumns")[1]
        scope.set(band + kind, "Accent" if kind == "CellStyle" else "0")
        parts[_PART] = etree.tostring(table)
    result = parse(path, "pins")
    assert not result.completeness.complete
    states = {b.locator.cells[0]: b.effective_status for b in result.source_blocks}
    assert states["B6"] == "UNRESOLVED" and states["D6"] == "CURRENT"
    assert states["A6"] == ("UNRESOLVED" if source == "table" else "CURRENT")
    assert ("pins!B" in result.completeness.unmapped_columns) is (band == "headerRow")
    _stored(path, require_visible=False)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


def test_table_metadata_has_its_own_bounded_work_before_projection(tmp_path):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        _table(book.active, "A900:HZ901")
        book.save(path)
    limits = ArchiveLimits(max_worksheet_cells=100)
    with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
        parse_xlsx(source_for(path, "pins"), mica_layout("pins"), limits=limits)
    with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
        check_stored_workbook(path.read_bytes(), limits, require_visible=False)


def test_table_can_move_with_its_relationship_and_manifest(tmp_path):
    path = tmp_path / "pins.xlsx"
    _pins_table(path)
    with _edit(path, path) as (sheet, parts):
        links = etree.fromstring(parts[_RELS])
        links[0].set("Target", "../other/values.xml")
        links[0].set("TargetMode", "Internal")
        parts[_RELS] = etree.tostring(links)
        manifest = etree.fromstring(parts[ARC_CONTENT_TYPES])
        manifest.find(f"*[@PartName='/{_PART}']").set("PartName", "/xl/other/values.xml")
        parts[ARC_CONTENT_TYPES] = etree.tostring(manifest)
        table = etree.fromstring(parts.pop(_PART))
        table.set("ref", "$a$5:$c$6")
        etree.SubElement(table, NS + "tableStyleInfo", name="TableStyleDark1")
        parts["xl/other/values.xml"] = etree.tostring(table)
        del sheet.find(NS + "tableParts").attrib["count"]
    parsed = parse(path, "pins")
    assert not parsed.completeness.complete
    [target] = [b for b in parsed.source_blocks if b.locator.cells == ("B6",)]
    assert "$a$5:$c$6" in target.formatting["format_review"]
    _stored(path, require_visible=False)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


def test_empty_relationship_part_does_not_require_a_table(tmp_path):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (_, parts):
        parts[_RELS] = etree.tostring(etree.Element(f"{{{PKG_REL_NS}}}Relationships"))
    assert parse(path, "pins").completeness.complete
    _stored(path)


@pytest.mark.parametrize("conflict", ["range", "name", "id", "target"])
def test_two_table_references_require_distinct_owners_and_areas(tmp_path, conflict):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        _table(book.active, "A5:B6", style=None, header=True)
        _table(book.active, "B6:C6" if conflict == "range" else "C6:D6", style=None)
        book.save(path)
    with _edit(path, path) as (_, parts):
        if conflict in {"name", "id"}:
            second = _PART.replace("table1", "table2")
            table = etree.fromstring(parts[second])
            table.set(conflict, "VALUES1" if conflict == "name" else "1")
            parts[second] = etree.tostring(table)
        elif conflict == "target":
            links = etree.fromstring(parts[_RELS])
            links[1].set("Target", "../tables/table1.xml")
            parts[_RELS] = etree.tostring(links)
    _rejected(path)


@pytest.mark.parametrize(
    "case",
    [
        "foreign",
        "external",
        "missing-link",
        "unused-link",
        "duplicate-link-id",
        "wrong-content",
        "wrong-root",
        "foreign-part",
        "nested-style",
        "wrong-parent",
        "duplicate-parts",
        "wrong-count",
        "duplicate-id",
        "wrong-width",
        "column-id",
        "table-options",
        "two-styles",
        "missing-ref",
        "no-row",
        "no-column",
        "reversed",
        "out-of-bounds",
    ],
)
def test_ambiguous_table_binding_cannot_be_a_reviewable_draft(tmp_path, case):
    path = tmp_path / "pins.xlsx"
    _pins_table(path)
    with _edit(path, path) as (sheet, parts):
        refs = sheet.find(NS + "tableParts")
        links = etree.fromstring(parts[_RELS])
        table = etree.fromstring(parts[_PART])
        if case == "foreign":
            links[0].set("Type", f"{REL_NS}/hyperlink")
        elif case == "external":
            links[0].set("TargetMode", "External")
        elif case == "missing-link":
            refs[0].set(f"{{{REL_NS}}}id", "missing")
        elif case == "unused-link":
            sheet.remove(refs)
        elif case == "duplicate-link-id":
            links.append(deepcopy(links[0]))
        elif case == "wrong-content":
            types = etree.fromstring(parts[ARC_CONTENT_TYPES])
            target = types.find(f"*[@PartName='/{_PART}']")
            target.set("ContentType", "application/xml")
            parts[ARC_CONTENT_TYPES] = etree.tostring(types)
        elif case == "wrong-root":
            table.tag = NS + "another"
        elif case == "foreign-part":
            refs[0].tag = "{urn:example}tablePart"
        elif case == "nested-style":
            style = etree.SubElement(table, NS + "tableStyleInfo")
            etree.SubElement(style, NS + "name").text = "TableStyleDark1"
        elif case == "wrong-parent":
            sheet.find(NS + "sheetData").append(refs)
        elif case == "duplicate-parts":
            sheet.append(deepcopy(refs))
        elif case == "wrong-count":
            refs.set("count", "2")
        elif case == "duplicate-id":
            refs.append(deepcopy(refs[0]))
            refs.set("count", "2")
        elif case == "wrong-width":
            table.find(NS + "tableColumns").remove(table.find(NS + "tableColumns")[0])
        elif case == "column-id":
            table.find(NS + "tableColumns")[1].set("id", "1")
        elif case == "table-options":
            table.set("tableType", "unrecognised")
        elif case == "two-styles":
            etree.SubElement(table, NS + "tableStyleInfo", name="TableStyleDark1")
            etree.SubElement(table, NS + "tableStyleInfo")
        elif case == "missing-ref":
            del table.attrib["ref"]
        elif case == "no-row":
            table.set("ref", "A:C")
        elif case == "no-column":
            table.set("ref", "5:6")
        elif case == "reversed":
            table.set("ref", "C6:A5")
        elif case == "out-of-bounds":
            table.set("ref", "XFC5:XFE6")
        parts[_RELS] = etree.tostring(links)
        parts[_PART] = etree.tostring(table)
    _rejected(path)


@pytest.mark.parametrize("case", ["external", "missing-ref", "foreign-id"])
def test_invalid_native_table_never_supplies_an_authoring_field(tmp_path, case):
    bundle = copytree(ANCHORS, tmp_path / "bundle")
    with author(bundle, "Rules") as sheet:
        _table(sheet, "O2:O3")
    with _native_sheet(bundle, "Rules") as (sheet, _, parts):
        if case == "external":
            key = _RELS.replace("sheet1", "sheet2")
            links = etree.fromstring(parts[key])
            links[0].set("TargetMode", "External")
            links[0].set("Target", "https://example.invalid/table.xml")
            parts[key] = etree.tostring(links)
        elif case == "missing-ref":
            sheet.remove(sheet.find(NS + "tableParts"))
        else:
            sheet.find(NS + "tableParts")[0].set(f"{{{REL_NS}}}id", "another")
    result = compile_knowledge(_inputs(bundle), directory=bundle)
    assert any(i.code == "INVALID_XLSX" and i.severity == "BLOCKING" for i in result.issues)
    with pytest.raises(ValueError, match="KNOWLEDGE_PUBLICATION_BLOCKED"):
        result.validated_snapshot()
