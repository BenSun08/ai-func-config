"""Review hidden or struck native authoring fields before releasing any knowledge."""

import hashlib
import json
import shutil
from contextlib import closing, contextmanager
from copy import copy
from pathlib import Path

import pytest
from openpyxl import load_workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Font

from busconfig.knowledge.command import compile_command
from busconfig.knowledge.snapshots import (
    KnowledgeInputs,
    compile_knowledge,
    load_published_snapshot,
    snapshot_bytes,
)

ROOT = Path(__file__).resolve().parents[2]
ANCHORS = ROOT / "tests/fixtures/anchors/knowledge"
FIELDS = [
    ("Rules", "G2", "REQUIRE_FUNCTION"),
    ("ConfigAttributes", "H2", "CONFIRMED"),
    ("AttributeDefinitions", "G2", "REQUIRED_CONDITION"),
]


@pytest.fixture
def bundle(tmp_path):
    return shutil.copytree(ANCHORS, tmp_path / "knowledge")


def _role(sheet):
    return "experience" if sheet in {"Rules", "Guide"} else "attributes"


def _inputs(bundle):
    return KnowledgeInputs.model_validate_json((bundle / "knowledge-inputs.json").read_bytes())


@contextmanager
def _edit(bundle, sheet):
    path = bundle / getattr(_inputs(bundle), _role(sheet)).original_path
    with closing(load_workbook(path)) as book:
        yield book[sheet]
        book.save(path)
    _pin(bundle, sheet)


def _pin(bundle, sheet):
    path = bundle / "knowledge-inputs.json"
    manifest = json.loads(path.read_bytes())
    source = manifest[_role(sheet)]
    data = (bundle / source["original_path"]).read_bytes()
    source["byte_hash"] = "sha256:" + hashlib.sha256(data).hexdigest()
    path.write_text(json.dumps(manifest), encoding="utf-8")


def _strike(cell):
    font = copy(cell.font)
    font.strike = True
    cell.font = font


def _blocked(bundle, title, address, reason):
    inputs = _inputs(bundle)
    source = getattr(inputs, _role(title))
    path = bundle / source.original_path
    data = path.read_bytes()
    result = compile_knowledge(inputs, directory=bundle)
    assert result.issues, "The compiler silently accepted an unresolved authoring field"
    target = f"{title}!{address}" if address else title
    assert any(
        issue.code == "PARSE_INCOMPLETE"
        and issue.severity == "BLOCKING"
        and issue.scope == "knowledge"
        and issue.resolution_target == target
        and issue.evidence_ids == (source.document_id,)
        and target in issue.message
        and reason in issue.message.lower()
        for issue in result.issues
    ), result.issues
    with pytest.raises(ValueError, match="KNOWLEDGE_PUBLICATION_BLOCKED"):
        result.validated_snapshot()
    assert data == path.read_bytes()
    assert result.draft_snapshot.contents.inputs == inputs
    return result.draft_snapshot.contents


@pytest.mark.parametrize(("title", "address", "value"), FIELDS)
@pytest.mark.parametrize("hidden", [True, False], ids=["hidden-row", "struck-cell"])
def test_authority_markers_block_reviewed_content(bundle, title, address, value, hidden):
    with _edit(bundle, title) as sheet:
        assert sheet[address].value == value
        if hidden:
            sheet.row_dimensions[2].hidden = True
        else:
            _strike(sheet[address])
    draft = _blocked(bundle, title, "2:2" if hidden else address, "hidden" if hidden else "strike")
    if title == "Rules":
        assert draft.rules is None
    elif title == "ConfigAttributes":
        assert draft.attributes.assertions
        assert all("H2" not in fact.sheet_locator.cells for fact in draft.attributes.assertions)
    else:
        assert draft.attributes.definitions
        assert all(d.attribute_code != "mechanism" for d in draft.attributes.definitions)
        assert all(f.attribute_code != "mechanism" for f in draft.attributes.assertions)


@pytest.mark.parametrize(("title", "address", "value"), FIELDS)
def test_partial_rich_text_strike_is_not_flattened(bundle, title, address, value):
    with _edit(bundle, title) as sheet:
        sheet[address].value = CellRichText(
            value[:2], TextBlock(InlineFont(strike=True), value[2:])
        )
    _blocked(bundle, title, address, "strike")


@pytest.mark.parametrize("title", [field[0] for field in FIELDS])
@pytest.mark.parametrize("state", ["hidden", "veryHidden"])
def test_hidden_authority_sheet_blocks_release(bundle, title, state):
    with _edit(bundle, title) as sheet:
        sheet.sheet_state = state
    _blocked(bundle, title, "", "hidden")


@pytest.mark.parametrize(
    ("mode", "location", "reason"),
    [
        ("header", "G1", "strike"),
        ("header-row", "1:1", "hidden"),
        ("row", "2:2", "strike"),
        ("column", "G:G", "strike"),
        ("group", "F:H", "strike"),
        ("hidden-column", "G:G", "hidden"),
        ("hidden-group", "F:H", "hidden"),
    ],
)
def test_header_and_dimension_review(bundle, mode, location, reason):
    with _edit(bundle, "Rules") as sheet:
        if mode == "header":
            _strike(sheet["G1"])
        elif mode == "header-row":
            sheet.row_dimensions[1].hidden = True
        elif mode == "row":
            sheet["G2"]._style = None
            sheet.row_dimensions[2].font = Font(strike=True)
        elif mode == "column":
            sheet["G2"]._style = None
            sheet.column_dimensions["G"].font = Font(strike=True)
        elif mode == "hidden-column":
            sheet.column_dimensions["G"].hidden = True
        else:
            sheet.column_dimensions.group("F", "H", hidden=mode == "hidden-group")
            if mode == "group":
                sheet["G2"]._style = None
                sheet.column_dimensions["F"].font = Font(strike=True)
    _blocked(bundle, "Rules", location, reason)


def test_review_diagnostics_survive_cli_publication_attempt(bundle, tmp_path):
    with _edit(bundle, "Rules") as sheet:
        _strike(sheet["G2"])
    out = tmp_path / "draft"
    assert compile_command(bundle, out, publish=True) == 2
    issues = json.loads((out / "issues.json").read_bytes())
    draft = json.loads((out / "draft.json").read_bytes())
    assert issues == draft["contents"]["issues"]
    assert issues[0]["resolution_target"] == "Rules!G2"
    assert not (out / "snapshot.json").exists()


def test_only_authoritative_regions_require_review(bundle):
    for title in ("Guide", "WideView"):
        with _edit(bundle, title) as sheet:
            sheet.sheet_state = "veryHidden"
            sheet.row_dimensions[1].hidden = True
            sheet.column_dimensions["A"].hidden = True
            _strike(sheet["A1"])
    with _edit(bundle, "Rules") as sheet:
        sheet.column_dimensions["W"].hidden = True
        sheet.row_dimensions[35].hidden = True
        sheet.row_dimensions[36].font = Font(strike=True)
        sheet["G2"].value = CellRichText("REQUIRE_", TextBlock(InlineFont(b=True), "FUNCTION"))
    snapshot = compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    assert len(snapshot.contents.rules.rules) == 7
    assert len(snapshot.contents.attributes.assertions) == 5


def test_native_authoring_guard_preserves_existing_snapshot_bytes():
    path = ROOT / "docs/examples/mica-knowledge/snapshot.json"
    snapshot = compile_knowledge(_inputs(ANCHORS), directory=ANCHORS).validated_snapshot()
    assert snapshot_bytes(snapshot) == path.read_bytes()
    assert load_published_snapshot(path, expected_snapshot_id=snapshot.snapshot_id) == snapshot


def test_hidden_duplicate_cannot_select_visible_winner(bundle):
    with _edit(bundle, "ConfigAttributes") as sheet:
        sheet.append([c.value for c in sheet[2]])
        index = sheet.max_row
        sheet.row_dimensions[index].hidden = True
    draft = _blocked(bundle, "ConfigAttributes", f"{index}:{index}", "hidden")
    assert any(i.code == "DUPLICATE_ATTRIBUTE" for i in draft.issues)
    assert all("H2" not in fact.sheet_locator.cells for fact in draft.attributes.assertions)


@pytest.mark.parametrize(
    "mode", ["shared", "inherited", "no-strike", "bad-string-id", "bad-style-id"]
)
def test_native_shared_strings_and_base_styles(bundle, mode):
    # The native example has an empty string pool. Emit the exact two OOXML
    # cases which openpyxl's writer would otherwise simplify on save.
    from zipfile import ZipFile

    from lxml import etree
    from openpyxl.xml.constants import SHEET_MAIN_NS

    ns = f"{{{SHEET_MAIN_NS}}}"
    path = bundle / _inputs(bundle).experience.original_path
    with ZipFile(path) as src:
        parts = {name: src.read(name) for name in src.namelist()}
    worksheet = "xl/worksheets/sheet2.xml"
    root = etree.fromstring(parts[worksheet])
    cell = root.find(f".//{ns}c[@r='G2']")
    if mode in {"inherited", "bad-style-id"}:
        styles = etree.fromstring(parts["xl/styles.xml"])
        fonts = styles.find(ns + "fonts")
        base = styles.find(ns + "cellStyleXfs")
        xfs = styles.find(ns + "cellXfs")
        font = etree.SubElement(fonts, ns + "font")
        etree.SubElement(font, ns + "strike")
        etree.SubElement(base, ns + "xf", fontId=str(len(fonts) - 1))
        etree.SubElement(xfs, ns + "xf", xfId=str(len(base) - 1), applyFont="0")
        for table in (fonts, base, xfs):
            table.set("count", str(len(table)))
        cell.set("s", "-1" if mode == "bad-style-id" else str(len(xfs) - 1))
        parts["xl/styles.xml"] = etree.tostring(styles)
    else:
        shared = etree.fromstring(parts["xl/sharedStrings.xml"])
        item = etree.SubElement(shared, ns + "si")
        for value in ("REQUIRE_", "FUNCTION"):
            run = etree.SubElement(item, ns + "r")
            props = etree.SubElement(run, ns + "rPr")
            strike = mode != "no-strike" and value == "FUNCTION"
            etree.SubElement(props, ns + "strike", val="1" if strike else "0")
            etree.SubElement(run, ns + "t").text = value
        cell.set("t", "s")
        cell.find(ns + "v").text = "-1" if mode == "bad-string-id" else str(len(shared) - 1)
        parts["xl/sharedStrings.xml"] = etree.tostring(shared)
    parts[worksheet] = etree.tostring(root)
    with ZipFile(path, "w") as dest:
        for name, data in parts.items():
            dest.writestr(name, data)
    _pin(bundle, "Rules")
    if mode == "no-strike":
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    elif mode.startswith("bad-"):
        _blocked(bundle, "Rules", "G2", "invalid")
    else:
        _blocked(bundle, "Rules", "G2", "strike")


def test_conditional_strike_needs_review_without_evaluating_its_predicate(bundle):
    from openpyxl.formatting.rule import FormulaRule

    with _edit(bundle, "Rules") as sheet:
        sheet.conditional_formatting.add(
            "G2:G1048576", FormulaRule(formula=["A2=0"], font=Font(strike=True))
        )
    _blocked(bundle, "Rules", "G2:G1048576", "strike")


def test_non_overlapping_conditional_strike_is_inert(bundle):
    from openpyxl.formatting.rule import FormulaRule

    with _edit(bundle, "Rules") as sheet:
        sheet.conditional_formatting.add(
            "Z1:Z1048576", FormulaRule(formula=["A2=0"], font=Font(strike=True))
        )
        sheet.conditional_formatting.add(
            "G2:G1048576", FormulaRule(formula=["A2=0"], font=Font(strike=False, b=True))
        )
    compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()


def test_dense_worksheet_budget_precedes_authoring_visibility(bundle):
    with _edit(bundle, "Rules") as sheet:
        _strike(sheet["G2"])
        sheet["A1048576"] = "Too far"
    result = compile_knowledge(_inputs(bundle), directory=bundle)
    assert [i.code for i in result.issues] == ["XLSX_WORKSHEET_LIMIT"]


def test_default_hidden_rows_block_authoring(bundle):
    with _edit(bundle, "ConfigAttributes") as sheet:
        sheet.sheet_format.zeroHeight = True
    _blocked(bundle, "ConfigAttributes", "", "hidden")


@pytest.mark.parametrize(
    "role, title, case, expected",
    [
        ("attributes", "ConfigAttributes", "headers", "ConfigAttributes!1"),
        ("experience", "Rules", "headers", "Rules!1"),
        ("attributes", "AttributeDefinitions", "absent", "AttributeDefinitions"),
        ("experience", "Rules", "empty", "Rules"),
    ],
)
def test_authoring_structure_has_a_native_target(bundle, role, title, case, expected):
    from busconfig.api.knowledge_issues import review_issue

    with _edit(bundle, title) as sheet:
        if case == "headers":
            sheet["A1"] = "not a header"
        elif case == "absent":
            sheet.parent.remove(sheet)
        else:
            sheet.delete_rows(2, sheet.max_row)
    inputs = _inputs(bundle)
    source = getattr(inputs, role)
    result = compile_knowledge(inputs, directory=bundle)
    with pytest.raises(ValueError, match="KNOWLEDGE_PUBLICATION_BLOCKED"):
        result.validated_snapshot()
    diagnostics = [review_issue(issue, inputs, set()) for issue in result.issues]
    assert any(
        row["resolution_target"] == expected
        and row["document_id"] == source.document_id
        and row["evidence_ids"] == (source.document_id,)
        for row in diagnostics
    )


@contextmanager
def _native_sheet(bundle, title):
    # The pinned examples use sheet2 for both Rules and ConfigAttributes.
    # Round-tripping through openpyxl would discard x14 and duplicate coordinates.
    from zipfile import ZipFile

    from lxml import etree
    from openpyxl.xml.constants import SHEET_MAIN_NS

    path = bundle / getattr(_inputs(bundle), _role(title)).original_path
    with ZipFile(path) as src:
        parts = {name: src.read(name) for name in src.namelist()}
    part = "xl/worksheets/sheet2.xml"
    sheet = etree.fromstring(parts[part])
    yield sheet, f"{{{SHEET_MAIN_NS}}}"
    parts[part] = etree.tostring(sheet)
    with ZipFile(path, "w") as dest:
        for name, data in parts.items():
            dest.writestr(name, data)
    _pin(bundle, title)


@pytest.mark.parametrize("override", ["absent", "unspecified", "explicit", "group"])
def test_zero_default_width_applies_only_to_unoverridden_authoring_columns(bundle, override):
    with _native_sheet(bundle, "Rules") as (sheet, ns):
        sheet.find(ns + "sheetFormatPr").set("defaultColWidth", "0")
        column = sheet.find(f".//{ns}col[@min='7']")
        if override == "unspecified":
            del column.attrib["width"]
        elif override in {"absent", "group"}:
            column.getparent().remove(column)
            if override == "group":
                sheet.find(f".//{ns}col[@min='6']").set("max", "7")
    if override in {"explicit", "group"}:
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    else:
        _blocked(bundle, "Rules", "G:G", "hidden")


@pytest.mark.parametrize("kind", ["x14", "x14-false", "unknown-dxf", "negative-dxf"])
@pytest.mark.parametrize("address", ["G2", "Y2", "G111"])
def test_native_conditional_formats_check_only_applicable_ranges(bundle, kind, address):
    from lxml import etree

    with _native_sheet(bundle, "Rules") as (sheet, ns):
        if kind.startswith("x14"):
            x14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
            xm = "{http://schemas.microsoft.com/office/excel/2006/main}"
            ext = etree.SubElement(
                etree.SubElement(sheet, ns + "extLst"),
                ns + "ext",
                uri="{78C0D931-6437-407D-A8EE-F0AAD7539E65}",
            )
            formats = etree.SubElement(ext, x14 + "conditionalFormattings")
            region = etree.SubElement(formats, x14 + "conditionalFormatting")
            rule = etree.SubElement(
                region,
                x14 + "cfRule",
                type="expression",
                priority="1",
                id="{CC364D30-7895-44D7-8F2A-C5F09BF8A431}",
            )
            etree.SubElement(rule, xm + "f").text = "1=0"
            font = etree.SubElement(etree.SubElement(rule, x14 + "dxf"), ns + "font")
            strike = etree.SubElement(font, ns + "strike")
            if kind == "x14-false":
                strike.set("val", "false")
                etree.SubElement(font, ns + "b")
            etree.SubElement(region, xm + "sqref").text = f"Z9 {address}"
        else:
            region = etree.SubElement(sheet, ns + "conditionalFormatting", sqref=address)
            rule = etree.SubElement(
                region,
                ns + "cfRule",
                type="expression",
                priority="1",
                dxfId="999" if kind == "unknown-dxf" else "-1",
            )
            etree.SubElement(rule, ns + "formula").text = "1=0"
    if address == "G2" and kind != "x14-false":
        _blocked(bundle, "Rules", address, "strike" if kind == "x14" else "invalid")
    else:
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()


@pytest.mark.parametrize(
    "address, expected_targets, remaining",
    [
        ("G3", {"G3", "4:4"}, {2, 5, 6}),
        ("G3 G5", {"G3", "G5", "4:4"}, {2, 6}),
        ("N6", {"N6", "4:4"}, {2, 3, 5}),
        ("G1", {"G1", "4:4"}, set()),
        ("G5:G1048576", {"G5:G1048576", "4:4"}, {2, 3}),
        ("G3:G5 H5:H1048576", {"G3:G5", "H5:H1048576", "4:4"}, {2}),
    ],
)
def test_conditional_review_retains_other_draft_rows(bundle, address, expected_targets, remaining):
    from openpyxl.formatting.rule import FormulaRule

    with _edit(bundle, "ConfigAttributes") as sheet:
        sheet.row_dimensions[4].hidden = True
        sheet.conditional_formatting.add(
            address, FormulaRule(formula=["1=0"], font=Font(strike=True))
        )
    draft = _blocked(bundle, "ConfigAttributes", address.split()[0], "strike")
    targets = [i.resolution_target for i in draft.issues if i.code == "PARSE_INCOMPLETE"]
    assert sorted(targets) == sorted(f"ConfigAttributes!{a}" for a in expected_targets)
    assert {fact.sheet_locator.cells[0] for fact in draft.attributes.assertions} == {
        f"A{row}" for row in remaining
    }


@pytest.mark.parametrize(
    "case, expected, reason",
    [
        ("row", "2:2", "duplicate"),
        ("cell", "G2", "duplicate"),
        ("value", "G2", "ambiguous"),
        ("mixed", "G2", "ambiguous"),
        ("cross-row", "G7", "row"),
        ("bad-string", "G2", "invalid"),
        ("bad-header-string", "G1", "invalid"),
    ],
)
@pytest.mark.parametrize("title", ["Rules", "ConfigAttributes"])
def test_native_coordinates_are_validated_before_reading_values(
    bundle, title, case, expected, reason
):
    from copy import deepcopy

    with _native_sheet(bundle, title) as (sheet, ns):
        row = sheet.find(f".//{ns}row[@r='2']")
        cell = row.find(f"{ns}c[@r='G2']")
        if case == "row":
            row.addnext(deepcopy(row))
        elif case == "cell":
            cell.addnext(deepcopy(cell))
            cell.find(ns + "v").text = "discarded"
        elif case in {"value", "mixed"}:
            from lxml import etree

            extra = etree.SubElement(cell, ns + ("v" if case == "value" else "is"))
            if case == "mixed":
                extra = etree.SubElement(extra, ns + "t")
            extra.text = "REJECTED"
        elif case == "cross-row":
            cell.set("r", "G7")
        else:
            if case == "bad-header-string":
                cell = sheet.find(f".//{ns}c[@r='G1']")
            cell.set("t", "s")
            cell.find(ns + "v").text = "999999"
    draft = _blocked(bundle, title, expected, reason)
    if title == "ConfigAttributes":
        expected_cells = set() if case == "bad-header-string" else {"A3", "A4", "A5", "A6"}
        assert {
            fact.sheet_locator.cells[0] for fact in draft.attributes.assertions
        } == expected_cells


def test_implicit_coordinates_and_unpopulated_hidden_rows_remain_supported(bundle):
    from lxml import etree

    with _native_sheet(bundle, "Rules") as (sheet, ns):
        row = sheet.find(f".//{ns}row[@r='2']")
        del row.attrib["r"]
        del row.find(f"{ns}c[@r='G2']").attrib["r"]
        etree.SubElement(row.getparent(), ns + "row", r="88", hidden="1")
    snapshot = compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    assert len(snapshot.contents.rules.rules) == 7


@pytest.mark.parametrize("address", ["G0", "G4:G2", "invalid", ""])
def test_unresolved_conditional_targets_report_the_sheet_without_echoing_input(bundle, address):
    from lxml import etree

    with _native_sheet(bundle, "Rules") as (sheet, ns):
        region = etree.SubElement(sheet, ns + "conditionalFormatting", sqref=address)
        rule = etree.SubElement(region, ns + "cfRule", type="expression", priority="1", dxfId="99")
        etree.SubElement(rule, ns + "formula").text = "1=0"
    _blocked(bundle, "Rules", "", "invalid conditional range")
