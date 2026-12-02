"""Attribute import acceptance through the native workbook and effective library body."""

import hashlib
from pathlib import Path

import pytest
from docx import Document
from openpyxl import Workbook, load_workbook

from busconfig.domain.contracts import DocxLayoutProfile, SourceDocument
from busconfig.ingest.docx_parser import parse_docx

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = ROOT / "tests/fixtures/anchors/knowledge/function-library.docx"
TEMPLATE = ROOT / "templates/configuration_attributes.xlsx"
PROFILE = ROOT / "config/layouts/mica-function-library-v1.json"
DEFINITIONS = (
    "attribute_code",
    "value_type",
    "unit",
    "domain",
    "applicability_predicate",
    "comparison_operator",
    "decision_role",
    "order_evidence_hints",
    "definition_evidence",
    "missing_policy",
    "schema_version",
)
COLUMNS = (
    "function_id",
    "config_revision_id",
    "attribute_code",
    "scope",
    "unit",
    "value_state",
    "value",
    "review_state",
    "reviewer",
    "document_id",
    "document_revision",
    "document_hash",
    "source_path",
    "schema_version",
)


def source(path, role, profile, version):
    return SourceDocument(
        document_id=f"example-{role}",
        role=role,
        business_revision="MICA-K1",
        byte_hash="sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
        original_path=str(path),
        layout_profile=profile,
        parser_version=version,
    )


def make_library(tmp_path, field, raw, *, lifecycle=None):
    path = tmp_path / "library.docx"
    doc = Document()
    doc.add_heading("Beacon", 1)
    doc.add_heading("Glint", 2)
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = field
    table.cell(0, 1).text = raw
    doc.save(path)
    profile = DocxLayoutProfile.model_validate(
        {
            "profile_id": "example",
            "role": "function-library",
            "function_level": 1,
            "configuration_level": 2,
            "effective_content_policy": "WORD_FINAL",
            "functions": {
                "Beacon": {
                    "function_id": "F-BEACON",
                    "configurations": {
                        "Glint": {
                            "configuration_id": "GLINT",
                            "config_revision_id": "GLINT.1",
                            "revision": "1",
                            "lifecycle": lifecycle,
                        }
                    },
                }
            },
        }
    )
    parsed = parse_docx(
        source(path, profile.role, profile.profile_id, "docx-effective-v2"), profile
    )
    assert parsed.completeness.complete
    return parsed


@pytest.fixture
def library(tmp_path):
    return make_library(tmp_path, "resets_on_clear", "False")


def workbook(library):
    book = Workbook()
    defs = book.active
    defs.title = "AttributeDefinitions"
    defs.append(DEFINITIONS)
    defs.append(
        (
            "resets_on_clear",
            "BOOLEAN",
            None,
            None,
            "always",
            "EQ",
            "REQUIRED_CONDITION",
            "logic",
            "Mica clear input definition",
            "UNKNOWN",
            "1.0",
        )
    )
    sheet = book.create_sheet("ConfigAttributes")
    sheet.append(COLUMNS)
    block = next(b for b in library.source_blocks if b.locator.cell == (0, 1))
    sheet.append(
        (
            "F-BEACON",
            "GLINT.1",
            "resets_on_clear",
            "configuration",
            None,
            "KNOWN",
            False,
            "CONFIRMED",
            "Fictional reviewer",
            library.document.document_id,
            "MICA-K1",
            library.document.byte_hash,
            block.locator.xml_path,
            "1.0",
        )
    )
    return book


def run_import(path, library):
    from busconfig.knowledge.compiler import import_attributes

    return import_attributes(
        source(path, "attributes", "config-attributes-v1", "attributes-v1"), library
    )


def edited_report(tmp_path, library, **changes):
    book = workbook(library)
    for field, value in changes.items():
        book["ConfigAttributes"].cell(2, COLUMNS.index(field) + 1).value = value
    path = tmp_path / "attributes.xlsx"
    book.save(path)
    return run_import(path, library)


def test_attribute_body_disagreement_blocks_release(tmp_path, library):
    report = edited_report(tmp_path, library, value=True)
    assert report.blocked
    (issue,) = report.issues
    assert issue.code == "ATTRIBUTE_BODY_DISAGREEMENT"
    assert issue.location == "ConfigAttributes!2"
    assert (
        next(b.block_id for b in library.source_blocks if b.raw_text == "False")
        in issue.evidence_ids
    )
    assert not report.assertions


@pytest.mark.parametrize(
    "changes",
    [
        {"function_id": None},
        {"function_id": "F-OTHER"},
        {"config_revision_id": None},
        {"config_revision_id": "GLINT"},
        {"config_revision_id": "GLINT.4"},
    ],
)
def test_config_owner_and_revision_required(tmp_path, library, changes):
    report = edited_report(tmp_path, library, **changes)
    assert report.blocked and not report.assertions
    assert report.issues[0].code == "CONFIG_OWNER_OR_REVISION_INVALID"


@pytest.mark.parametrize(
    "changes",
    [
        {"value": 0},
        {"value": None},
        {"value": "=FALSE()"},
        {"value_state": "MISSING"},
        {"unit": "s"},
        {"schema_version": "2.0"},
        {"review_state": "UNREVIEWED"},
        {"reviewer": None},
        {"attribute_code": "unregistered"},
        {"scope": "rear"},
        {"source_path": "wrong"},
        {"document_hash": "sha256:" + "a" * 64},
        {"document_revision": "other"},
        {"document_id": "order"},
    ],
)
def test_invalid_assertions_cannot_enter_index(tmp_path, library, changes):
    report = edited_report(tmp_path, library, **changes)
    assert report.blocked and not report.assertions


def test_duplicate_key_has_no_winner_and_wide_sheet_is_display_only(tmp_path, library):
    book = workbook(library)
    sheet = book["ConfigAttributes"]
    sheet.append([c.value for c in sheet[2]])
    sheet["G3"] = True
    book.create_sheet("WideView").append(["untrusted display"])
    path = tmp_path / "duplicate.xlsx"
    book.save(path)
    report = run_import(path, library)
    assert report.blocked and not report.assertions
    assert {i.location for i in report.issues} == {"ConfigAttributes!2", "ConfigAttributes!3"}


def test_template_indexes_native_fictional_body_and_keeps_typed_values():
    profile = DocxLayoutProfile.model_validate_json(PROFILE.read_bytes())
    library = parse_docx(
        source(LIBRARY, profile.role, profile.profile_id, "docx-effective-v2"), profile
    )
    report = run_import(TEMPLATE, library)
    assert not report.blocked and not report.issues
    values = {(a.config_revision_id, a.attribute_code): a for a in report.assertions}
    assert values["GLINT.1", "resets_on_clear"].value is False
    delay = values["SEND.1", "emit_delay_ms"]
    assert type(delay.value) is int and delay.value == 0 and delay.unit == "ms"
    assert delay.body_block.locator.text_span is not None
    assert delay.sheet_locator.sheet == "ConfigAttributes"
    assert report.workbook.byte_hash == source(TEMPLATE, "attributes", "x", "y").byte_hash
    with TEMPLATE.open("rb") as stream:
        book = load_workbook(stream, read_only=True)
        assert "WideView" in book.sheetnames
        book.close()


@pytest.mark.parametrize(
    "field,code,scope,kind,operator,raw,value,state,unit,blocked",
    [
        ("delay_ms", "delay_ms", "configuration", "INTEGER", "EQ", "8", 8, "KNOWN", "s", True),
        ("delay_ms", "delay_ms", "configuration", "INTEGER", "EQ", "8", 8, "KNOWN", None, True),
        (
            "ratio [1]",
            "ratio",
            "configuration",
            "DECIMAL",
            "EQ",
            "0.10000000000000001",
            0.1,
            "KNOWN",
            None,
            True,
        ),
        (
            "ratio [1]",
            "ratio",
            "configuration",
            "DECIMAL",
            "EQ",
            "0.125",
            0.125,
            "KNOWN",
            None,
            False,
        ),
        ("rear/signal", "signal", "rear", "STRING_ID", "EQ", "S4", "S4", "KNOWN", None, False),
        ("flag", "flag", "configuration", "BOOLEAN", "EQ", "", None, "MISSING", None, False),
        ("flag", "flag", "configuration", "BOOLEAN", "EQ", "", None, "NOT_APPLICABLE", None, True),
        (
            "flag",
            "flag",
            "configuration",
            "BOOLEAN",
            "EQ",
            "NOT_APPLICABLE",
            None,
            "NOT_APPLICABLE",
            None,
            False,
        ),
        (
            "steps",
            "steps",
            "configuration",
            "ORDERED_SEQUENCE",
            "SEQUENCE_EQUALS",
            "[2,0,1]",
            "[2,1,0]",
            "KNOWN",
            None,
            True,
        ),
        (
            "wires",
            "wires",
            "configuration",
            "BINDING_LIST",
            "SET_EQUALS",
            '[{"role":"reed","pin":"A"}]',
            '[{"pin":"A","role":"reed"}]',
            "KNOWN",
            None,
            False,
        ),
        (
            "wires",
            "wires",
            "configuration",
            "BINDING_LIST",
            "SET_EQUALS",
            '[{"role":"reed","pin":"A"}]',
            '[{"pin":"B","role":"reed"}]',
            "KNOWN",
            None,
            True,
        ),
        (
            "items",
            "items",
            "configuration",
            "SET",
            "SET_EQUALS",
            "[false,0]",
            "[0,false]",
            "KNOWN",
            None,
            False,
        ),
    ],
)
def test_scoped_typed_body_field(
    tmp_path, field, code, scope, kind, operator, raw, value, state, unit, blocked
):
    lib = make_library(tmp_path, field, raw)
    book = workbook(lib)
    defs = book["AttributeDefinitions"]
    for name, val in dict(
        attribute_code=code, value_type=kind, comparison_operator=operator, unit=unit
    ).items():
        defs.cell(2, DEFINITIONS.index(name) + 1).value = val
    sheet = book["ConfigAttributes"]
    for name, val in dict(
        attribute_code=code, scope=scope, value=value, value_state=state, unit=unit
    ).items():
        sheet.cell(2, COLUMNS.index(name) + 1).value = val
    path = tmp_path / "values.xlsx"
    book.save(path)
    report = run_import(path, lib)
    assert report.blocked is blocked, report.issues
    assert len(report.assertions) == int(not blocked)


def test_input_documents_require_distinct_ids(tmp_path, library):
    from busconfig.knowledge.compiler import import_attributes

    path = tmp_path / "collision.xlsx"
    workbook(library).save(path)
    attributes = source(path, "attributes", "config-attributes-v1", "attributes-v1")
    collision = attributes.model_copy(update={"document_id": library.document.document_id})
    report = import_attributes(collision, library)
    assert report.blocked and not report.assertions
    assert report.issues[0].code == "SOURCE_ID_COLLISION"


def test_historical_library_revision_keeps_its_lifecycle(tmp_path):
    library = make_library(tmp_path, "resets_on_clear", "False", lifecycle="historical")
    report = edited_report(tmp_path, library)
    assert not report.blocked
    (assertion,) = report.assertions
    assert (assertion.configuration_id, assertion.revision, assertion.lifecycle) == (
        "GLINT",
        "1",
        "historical",
    )
    assert assertion.body_block.effective_status == "CURRENT"


def test_native_reserved_state_cannot_be_indexed_as_known_string(tmp_path):
    library = make_library(tmp_path, "resets_on_clear", "NOT_APPLICABLE")
    book = workbook(library)
    book["AttributeDefinitions"]["B2"] = "STRING_ID"
    book["ConfigAttributes"]["G2"] = "NOT_APPLICABLE"
    path = tmp_path / "attributes.xlsx"
    book.save(path)

    report = run_import(path, library)
    assert report.blocked
    assert not report.assertions


def test_attribute_label_and_value_must_share_the_same_native_table(tmp_path):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    base = make_library(tmp_path, "resets_on_clear", "False")
    doc = Document(base.document.original_path)
    original = doc.tables[0]._tbl
    doc.element.body.remove(original)
    outer = doc.add_table(rows=1, cols=2)
    left = outer.cell(0, 0).add_table(rows=2, cols=1)
    left.cell(1, 0).text = "resets_on_clear"
    right = outer.cell(0, 1).add_table(rows=2, cols=2)
    deleted = OxmlElement("w:del")
    deleted.set(qn("w:id"), "1")
    deleted.set(qn("w:author"), "Fictional reviewer")
    run = OxmlElement("w:r")
    text = OxmlElement("w:delText")
    text.text = "unrelated_switch"
    run.append(text)
    deleted.append(run)
    right.cell(1, 0).paragraphs[0]._p.append(deleted)
    right.cell(1, 1).text = "False"
    native = tmp_path / "nested.docx"
    doc.save(native)

    # Use the exact profile from the simple synthetic library with the new bytes.
    profile = DocxLayoutProfile.model_validate(
        dict(
            profile_id="example",
            role="function-library",
            function_level=1,
            configuration_level=2,
            effective_content_policy="WORD_FINAL",
            functions={
                "Beacon": {
                    "function_id": "F-BEACON",
                    "configurations": {
                        "Glint": {
                            "configuration_id": "GLINT",
                            "config_revision_id": "GLINT.1",
                            "revision": "1",
                        }
                    },
                }
            },
        )
    )
    library = parse_docx(
        source(native, profile.role, profile.profile_id, "docx-effective-v2"), profile
    )
    assert library.completeness.complete
    book = workbook(library)
    value = next(b for b in library.source_blocks if b.raw_text == "False")
    book["ConfigAttributes"]["M2"] = value.locator.xml_path
    path = tmp_path / "attributes.xlsx"
    book.save(path)

    report = run_import(path, library)
    assert report.blocked
    assert not report.assertions
