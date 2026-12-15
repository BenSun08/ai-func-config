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
