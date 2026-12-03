"""Attribute import acceptance through the native workbook and effective library body."""

import hashlib
import json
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


def _snapshot_bundle(root):
    from hashlib import sha256
    from shutil import copyfile

    root.mkdir()
    sources = {
        "library": (
            "function-library.docx",
            "example-function-library",
            "function-library",
            "mica-function-library-v1",
            "docx-effective-v2",
            "tests/fixtures/anchors/knowledge/function-library.docx",
        ),
        "attributes": (
            "attributes.xlsx",
            "example-attributes",
            "attributes",
            "config-attributes-v1",
            "attributes-v1",
            "templates/configuration_attributes.xlsx",
        ),
        "experience": (
            "experience.xlsx",
            "example-experience",
            "experience",
            "experience-rules-v1",
            "rules-v1",
            "templates/experience_rules.xlsx",
        ),
        "compositions": (
            "compositions.yaml",
            "example-compositions",
            "compositions",
            "composition-templates-v1",
            "compositions-v1",
            None,
        ),
    }
    (root / "compositions.yaml").write_text("schema_version: '1.0'\ntemplates: []\n")
    profile = root / "library-layout.json"
    copyfile("config/layouts/mica-function-library-v1.json", profile)
    manifest = {
        "release_membership": json.loads(Path("templates/knowledge-inputs.json").read_bytes())[
            "release_membership"
        ],
        "layout_profile_hash": "sha256:" + sha256(profile.read_bytes()).hexdigest(),
        "fact_paths": {
            "options.assist": "BOOLEAN",
            "pulse.count": "INTEGER",
            "trim.code": "STRING",
        },
    }
    for key, (name, identity, role, layout, parser, original) in sources.items():
        if original:
            copyfile(original, root / name)
        manifest[key] = {
            "document_id": identity,
            "role": role,
            "business_revision": "MICA-K1",
            "byte_hash": "sha256:" + sha256((root / name).read_bytes()).hexdigest(),
            "original_path": name,
            "layout_profile": layout,
            "parser_version": parser,
        }
    return manifest


def _run_knowledge(root, manifest, output, *options):
    import subprocess
    import sys

    (root / "knowledge-inputs.json").write_text(json.dumps(manifest))
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "busconfig.cli",
            "knowledge",
            "compile",
            "--input",
            str(root),
            "--output",
            str(output),
            *options,
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def test_blocked_draft_cannot_publish(tmp_path):
    from hashlib import sha256

    root = tmp_path / "input"
    manifest = _snapshot_bundle(root)
    path = root / "attributes.xlsx"
    book = load_workbook(path)
    sheet = book["ConfigAttributes"]
    headers = {cell.value: cell.column for cell in sheet[1]}
    for row in range(2, sheet.max_row + 1):
        cell = sheet.cell(row, headers["value"])
        if type(cell.value) is bool:
            cell.value = not cell.value
            break
    else:
        pytest.fail("The reviewed workbook must contain a Boolean example")
    book.save(path)
    book.close()
    manifest["attributes"]["byte_hash"] = "sha256:" + sha256(path.read_bytes()).hexdigest()

    output = tmp_path / "out"
    result = _run_knowledge(root, manifest, output, "--publish")
    assert result.returncode == 2
    assert (output / "draft.json").is_file(), result.stderr
    issues = json.loads((output / "issues.json").read_text())
    assert any(i["code"] == "ATTRIBUTE_BODY_DISAGREEMENT" and i["evidence_ids"] for i in issues)
    assert not (output / "snapshot.json").exists()


@pytest.mark.parametrize(
    "changed_input",
    [
        "library",
        "attributes",
        "experience",
        "compositions",
        "layout",
        "fact_paths",
    ],
)
def test_snapshot_hash_pins_all_inputs(tmp_path, changed_input):
    from hashlib import sha256
    from zipfile import ZipFile

    root = tmp_path / "input"
    manifest = _snapshot_bundle(root)
    output = tmp_path / "out"
    result = _run_knowledge(root, manifest, output, "--publish")
    assert result.returncode == 0, result.stderr
    original = (output / "snapshot.json").read_bytes()
    original_id = json.loads(original)["snapshot_id"]
    assert (output / "snapshot.sha256").read_text().split()[0] == sha256(original).hexdigest()

    if changed_input == "layout":
        path = root / "library-layout.json"
        path.write_bytes(path.read_bytes() + b"\n")
        manifest["layout_profile_hash"] = "sha256:" + sha256(path.read_bytes()).hexdigest()
    elif changed_input == "fact_paths":
        manifest["fact_paths"]["options.spare"] = "BOOLEAN"
    else:
        path = root / manifest[changed_input]["original_path"]
        if changed_input == "compositions":
            path.write_bytes(path.read_bytes() + b"# Fictional authoring note\n")
        else:
            # Change input bytes without editing the native body or reviewed rows.
            with ZipFile(path, "a") as archive:
                archive.comment = b"Fictional authoring note"
        digest = "sha256:" + sha256(path.read_bytes()).hexdigest()
        manifest[changed_input]["byte_hash"] = digest
        if changed_input == "library":
            attrs = root / "attributes.xlsx"
            book = load_workbook(attrs)
            sheet = book["ConfigAttributes"]
            column = next(c.column for c in sheet[1] if c.value == "document_hash")
            for row in range(2, sheet.max_row + 1):
                if sheet.cell(row, column).value is not None:
                    sheet.cell(row, column).value = digest
            book.save(attrs)
            book.close()
            manifest["attributes"]["byte_hash"] = "sha256:" + sha256(attrs.read_bytes()).hexdigest()
    result = _run_knowledge(root, manifest, output, "--publish")
    assert result.returncode != 0
    assert (output / "snapshot.json").read_bytes() == original

    changed = tmp_path / "changed"
    result = _run_knowledge(root, manifest, changed, "--publish")
    assert result.returncode == 0, result.stderr
    assert json.loads((changed / "snapshot.json").read_bytes())["snapshot_id"] != original_id


@pytest.mark.parametrize("defect", ["unowned_clause", "repeated_function"])
def test_invalid_composition_stays_in_draft(tmp_path, defect):
    root = tmp_path / "input"
    manifest = _snapshot_bundle(root)
    template = {
        "template_id": "CALL-LAMP",
        "revision": "1",
        "template_revision_id": "CALL-LAMP.1",
        "requirement_pattern": "Announce a request",
        "required_clauses": {"emit": "Emit request", "show": "Show lamp"},
        "participants": ["F-CALL", "F-LAMP"],
        "obligations": [
            {
                "clause_id": "emit",
                "function_id": "F-CALL",
                "role": "producer",
                "inputs": [],
                "outputs": ["request"],
                "behavior": "Emit event",
                "source_ref": "MICA-TRACE §1",
            },
            {
                "clause_id": "show",
                "function_id": "F-LAMP",
                "role": "consumer",
                "inputs": ["request"],
                "outputs": [],
                "behavior": "Light lamp",
                "source_ref": "MICA-TRACE §2",
            },
        ],
        "connections": [
            {
                "producer": "F-CALL",
                "output": "request",
                "consumer": "F-LAMP",
                "input": "request",
                "signal_identity": "Bench request",
                "polarity_or_encoding": "Active high",
                "timing": "Same test cycle",
                "reset": "Clear test input",
                "source_ref": "MICA-TRACE §3",
            }
        ],
        "interface_assumptions": "Dedicated event line",
        "operating_domain": "Powered bench",
        "dependencies": [],
        "verification_method": "EVENT_TRACE",
        "verification_basis": "MICA-TRACE",
        "source_ref": "MICA-TRACE",
        "owner": "Mica author",
        "reviewer": "Mica reviewer",
        "review_state": "CONFIRMED",
    }
    if defect == "unowned_clause":
        template["required_clauses"]["reset"] = "Reset after clear"
    else:
        template["participants"].append("F-CALL")
    path = root / "compositions.yaml"
    path.write_text(json.dumps({"schema_version": "1.0", "templates": [template]}))
    manifest["compositions"]["byte_hash"] = (
        "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    )
    output = tmp_path / "out"
    result = _run_knowledge(root, manifest, output)
    assert result.returncode == 0, result.stderr
    issues = json.loads((output / "issues.json").read_text())
    expected = {
        "unowned_clause": "Every required clause needs an explicit obligation owner",
        "repeated_function": "Composition needs distinct participating functions",
    }
    assert any(
        i["code"] == "COMPOSITION_INVALID" and expected[defect] in i["message"] for i in issues
    )
    assert not (output / "snapshot.json").exists()


def test_known_rule_conflict_requires_review_before_publication(tmp_path):
    root = tmp_path / "input"
    manifest = _snapshot_bundle(root)
    path = root / "experience.xlsx"
    book = load_workbook(path)
    sheet = book["Rules"]
    headers = [c.value for c in sheet[1]]
    row = next(
        dict(zip(headers, values))
        for values in sheet.iter_rows(min_row=2, values_only=True)
        if values[headers.index("rule_type")] == "REQUIRE_FUNCTION"
    )
    row.update(
        rule_id="NO-CALL-ALTERNATIVES",
        rule_revision_id="NO-CALL-ALTERNATIVES.1",
        rule_type="FORBID_CONFIG",
        effect=json.dumps({"function_id": "F-CALL", "config_revision_id": "SEND.1"}),
    )
    sheet.append([row[key] for key in headers])
    row.update(
        rule_id="NO-STORE",
        rule_revision_id="NO-STORE.1",
        effect=json.dumps({"function_id": "F-CALL", "config_revision_id": "STORE.1"}),
    )
    sheet.append([row[key] for key in headers])
    book.save(path)
    book.close()
    manifest["experience"]["byte_hash"] = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()

    output = tmp_path / "out"
    result = _run_knowledge(root, manifest, output, "--publish")
    assert result.returncode == 2, result.stderr
    issues = json.loads((output / "issues.json").read_text())
    assert any(i["code"] == "DEPENDENCY_CONFLICT" and len(i["evidence_ids"]) == 3 for i in issues)
    assert not (output / "snapshot.json").exists()


def test_load_published_snapshot_requires_matching_checksum_and_pin(tmp_path):
    from busconfig.knowledge.snapshots import load_published_snapshot

    root = tmp_path / "input"
    manifest = _snapshot_bundle(root)
    output = tmp_path / "out"
    result = _run_knowledge(root, manifest, output, "--publish")
    assert result.returncode == 0, result.stderr
    path = output / "snapshot.json"
    snapshot_id = json.loads(path.read_bytes())["snapshot_id"]
    snapshot = load_published_snapshot(path, expected_snapshot_id=snapshot_id)
    assert "SEND.1" in {revision.config_revision_id for revision in snapshot.config_revisions}
    with pytest.raises(ValueError, match="PIN_MISMATCH"):
        load_published_snapshot(path, expected_snapshot_id="other-snapshot")
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="CHECKSUM_MISMATCH"):
        load_published_snapshot(path, expected_snapshot_id=snapshot_id)


def test_snapshot_rejects_document_id_that_collides_with_library_block(tmp_path):
    root = tmp_path / "input"
    manifest = _snapshot_bundle(root)
    library = manifest["library"] | {"original_path": str(root / "function-library.docx")}
    parsed = parse_docx(
        SourceDocument.model_validate(library),
        DocxLayoutProfile.model_validate_json((root / "library-layout.json").read_bytes()),
    )
    manifest["experience"]["document_id"] = parsed.source_blocks[0].block_id
    output = tmp_path / "out"
    result = _run_knowledge(root, manifest, output, "--publish")
    assert result.returncode == 2, result.stderr
    issues = json.loads((output / "issues.json").read_text())
    assert any(i["code"] == "SOURCE_ID_COLLISION" for i in issues)
