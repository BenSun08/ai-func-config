import hashlib
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile, ZipInfo

import pytest
from openpyxl import load_workbook
from openpyxl.worksheet.formula import ArrayFormula, DataTableFormula

from busconfig.domain.contracts import ArchiveLimits, ParseResult, SourceDocument, ValueState
from busconfig.domain.invariants import SourceIdentityError
from busconfig.domain.serialization import canonical_json
from busconfig.ingest.file_guard import ArchiveGuardError, read_guarded_archive
from busconfig.ingest.xlsx_parser import PARSER_VERSION, load_layout_profile, parse_xlsx

ROOT = Path(__file__).resolve().parents[2]
ANCHOR = ROOT / "tests/fixtures/anchors/orders/M32-r1"
SAMPLES = ROOT / "tests/fixtures/xlsx"


def source_for(path, role, revision="M32-r1"):
    profile_id = f"mica-{role}-v1"
    return SourceDocument(
        document_id=f"DOC-{revision}-{role}",
        role=role,
        business_revision=revision,
        byte_hash="sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
        original_path=str(path),
        layout_profile=profile_id,
        parser_version=PARSER_VERSION,
    )


def parse(path, role, revision="M32-r1"):
    source = source_for(path, role, revision)
    profile = load_layout_profile(ROOT / "config/layouts" / f"{source.layout_profile}.yaml")
    return parse_xlsx(source, profile)


def test_merged_multiline_cells_keep_provenance():
    result = parse(ANCHOR / "logic.xlsx", "logic")
    assert result.completeness.complete
    assert {"logic!A8", "logic!B8", "logic!C8"} <= set(result.completeness.supported_regions)
    assert not result.issues
    blocks = {block.locator.cells: block for block in result.source_blocks}
    description = blocks[("B8",)]
    assert description.locator.sheet == "logic"
    assert description.raw_text == (
        "Tide step. While the gallery is awake advance through 0/2/5/0, once per actuation.\n"
        "While asleep ignore it."
    )
    assert description.formatting["header"] == "Control description"
    assert description.formatting["header_cell"] == "B7"
    assert description.formatting["scope_cell"] == "A6"
    assert description.formatting["scope_range"] == "A6:C6"
    assert description.formatting["statement_scope"] == "CURRENT_ORDER"
    assert description.locator.text_span.end == len(description.raw_text)
    assert blocks[("C8",)].raw_text == ""
    assert ParseResult.model_validate_json(result.model_dump_json()) == result


def test_current_history_planned_columns_stay_separate():
    result = parse(ANCHOR / "pins.xlsx", "pins")
    assert result.completeness.complete
    assert not result.issues
    endpoints = {
        block.locator.cells: (block.raw_text, block.formatting["statement_scope"])
        for block in result.source_blocks
    }
    assert endpoints[("B6",)] == ("DIAL-A", "CURRENT_ORDER")
    assert endpoints[("D6",)] == ("DIAL-B", "HISTORICAL_REFERENCE")
    assert endpoints[("E6",)] == ("spare input", "PLANNED_USE")
    assert result.document.business_revision == "M32-r1"


def test_reordered_columns_follow_their_native_headers():
    result = parse(SAMPLES / "reordered/pins.xlsx", "pins", "reordered-r1")
    assert result.completeness.complete
    by_cell = {block.locator.cells: block for block in result.source_blocks}
    assert by_cell[("D6",)].formatting["statement_scope"] == "PLANNED_USE"
    assert by_cell[("E6",)].formatting["statement_scope"] == "HISTORICAL_REFERENCE"
    assert by_cell[("E6",)].raw_text == "DIAL-B"
    assert by_cell[("C6",)].raw_text == "Reed collar\n  Keep original spacing."


def test_unmerged_blank_band_and_wrong_scope_remain_unmapped():
    result = parse(SAMPLES / "partial/pins.xlsx", "pins", "partial-r1")
    assert not result.completeness.complete
    assert not result.completeness.mandatory_sections_found
    assert result.completeness.unmapped_columns == ("pins!B", "pins!C", "pins!D")
    assert "Unprofiled" in result.completeness.unsupported_regions
    assert "pins!A6" in result.completeness.supported_regions
    assert "pins!D6" not in result.completeness.supported_regions
    assert all(issue.code == "PARSE_INCOMPLETE" for issue in result.issues)
    assert any(
        "D5" in issue.message and "Prior order connection" in issue.message
        for issue in result.issues
    )
    by_cell = {block.locator.cells: block for block in result.source_blocks}
    assert by_cell[("D6",)].raw_text == "DIAL-B"
    for ref in ("B6", "C6", "D6"):
        assert by_cell[(ref,)].effective_status == "UNRESOLVED"
        assert by_cell[(ref,)].formatting["statement_scope"] is None
    assert by_cell[("E6",)].formatting["statement_scope"] == "PLANNED_USE"
    assert set(assertions_by_cell(result)) == {"A6", "E6"}


def test_ambiguous_header_never_picks_first_match(tmp_path):
    book = load_workbook(ANCHOR / "logic.xlsx", keep_links=False)
    book["logic"]["C7"] = "Control description"
    path = tmp_path / "duplicate.xlsx"
    book.save(path)
    result = parse(path, "logic")
    assert not result.completeness.mandatory_sections_found
    assert result.completeness.unmapped_columns == ("logic!B", "logic!C")
    assert result.issues


def test_field_header_merged_into_data_is_not_a_valid_mapping(tmp_path):
    book = load_workbook(ANCHOR / "pins.xlsx", keep_links=False)
    book["pins"].merge_cells("D5:D6")
    path = tmp_path / "vertical-header.xlsx"
    book.save(path)
    result = parse(path, "pins")
    assert result.completeness.unmapped_columns == ("pins!D",)
    assert "pins!D5:D6" in result.completeness.unsupported_regions
    assert not result.completeness.mandatory_sections_found
    cell = next(b for b in result.source_blocks if b.locator.cells == ("D6",))
    assert cell.formatting["statement_scope"] is None


def test_hidden_rows_blanks_and_formulas_remain_source_data(tmp_path):
    book = load_workbook(ANCHOR / "logic.xlsx", keep_links=False)
    sheet = book["logic"]
    sheet["B9"] = "  Keep both spaces.\n   And the indentation.  "
    sheet["B9"].hyperlink = "https://example.invalid/external.xlsx"
    sheet.row_dimensions[9].hidden = True
    sheet["C10"] = "='[external.xlsx]Sheet1'!A1"
    path = tmp_path / "unresolved.xlsx"
    book.save(path)
    result = parse(path, "logic")
    by_cell = {block.locator.cells: block for block in result.source_blocks}
    assert by_cell[("A9",)].raw_text == ""
    assert by_cell[("B9",)].raw_text == "  Keep both spaces.\n   And the indentation.  "
    assert by_cell[("B9",)].formatting["row_hidden"] is True
    assert by_cell[("B9",)].formatting["hyperlink"] == "https://example.invalid/external.xlsx"
    assert by_cell[("B9",)].effective_status == "UNRESOLVED"
    assert by_cell[("C10",)].raw_text == "='[external.xlsx]Sheet1'!A1"
    assert by_cell[("C10",)].formatting["data_type"] == "f"
    assert by_cell[("C10",)].effective_status == "UNRESOLVED"
    assert not result.completeness.complete
    cells = assertions_by_cell(result)
    assert not {"A9", "B9", "C9"}.intersection(cells)
    assert cells["C10"].value_state == ValueState.MISSING and cells["C10"].value is None


@pytest.mark.parametrize(
    ("role", "cell", "raw"),
    [
        ("switches", "D5", "PETAL"),
        ("trim", "A4", "Route tag"),
    ],
)
def test_other_order_layouts_have_their_own_mappings(role, cell, raw):
    directory = ANCHOR if role == "switches" else ANCHOR.parent / "M33-r1"
    result = parse(directory / f"{role}.xlsx", role, revision=directory.name)
    assert result.completeness.complete
    block = next(b for b in result.source_blocks if b.locator.cells == (cell,))
    assert block.locator.sheet == role
    assert block.raw_text == raw
    assert block.formatting["statement_scope"] == "CURRENT_ORDER"


def test_header_only_sheet_reports_missing_data(tmp_path):
    book = load_workbook(ANCHOR / "pins.xlsx", keep_links=False)
    book["pins"].delete_rows(6)
    path = tmp_path / "only-headers.xlsx"
    book.save(path)
    result = parse(path, "pins")
    assert not result.completeness.complete
    assert not result.completeness.mandatory_sections_found
    assert result.issues
    assert not result.source_blocks


@pytest.mark.parametrize("heading", ["Prior order connection", "Archived endpoint designation"])
def test_second_table_cannot_inherit_first_tables_scopes(tmp_path, heading):
    book = load_workbook(ANCHOR / "pins.xlsx", keep_links=False)
    sheet = book["pins"]
    sheet["B8"] = "HISTORICAL_REFERENCE"
    sheet["B9"] = heading
    sheet["B10"] = "archived endpoint"
    path = tmp_path / "two-tables.xlsx"
    book.save(path)
    result = parse(path, "pins")
    assert not result.completeness.complete
    assert result.issues
    assert any(
        "B8" in region and "B10" in region for region in result.completeness.unsupported_regions
    )
    assert all(
        b.formatting["statement_scope"] != "CURRENT_ORDER"
        for b in result.source_blocks
        if b.raw_text == "archived endpoint"
    )


def test_scope_word_in_data_does_not_start_a_header_band(tmp_path):
    book = load_workbook(ANCHOR / "logic.xlsx", keep_links=False)
    book["logic"]["B9"] = "HISTORICAL_REFERENCE"
    book["logic"]["B10"] = "Keep this line as well."
    path = tmp_path / "scope-word.xlsx"
    book.save(path)
    result = parse(path, "logic")
    assert result.completeness.complete
    blocks = {b.locator.cells: b for b in result.source_blocks}
    assert blocks[("B9",)].raw_text == "HISTORICAL_REFERENCE"
    assert blocks[("B9",)].formatting["statement_scope"] == "CURRENT_ORDER"
    assert blocks[("B10",)].raw_text == "Keep this line as well."


def test_link_target_does_not_fill_a_blank_cell(tmp_path):
    book = load_workbook(ANCHOR / "logic.xlsx", keep_links=False)
    sheet = book["logic"]
    target = "https://example.invalid/linked.xlsx"
    sheet["B10"] = target
    sheet["B10"].hyperlink = target
    sheet["B10"].hyperlink.ref = "B9:B10"
    path = tmp_path / "link-labels.xlsx"
    book.save(path)
    blocks = {b.locator.cells: b for b in parse(path, "logic").source_blocks}
    assert blocks[("B9",)].raw_text == ""
    assert blocks[("B10",)].raw_text == target
    assert blocks[("B9",)].formatting["hyperlink"] == target


def test_hash_and_declared_layout_are_verified_before_mapping():
    path = ANCHOR / "pins.xlsx"
    source = source_for(path, "pins")
    pins = load_layout_profile(ROOT / "config/layouts/mica-pins-v1.yaml")
    logic = load_layout_profile(ROOT / "config/layouts/mica-logic-v1.yaml")
    with pytest.raises(SourceIdentityError, match="SOURCE_HASH_MISMATCH"):
        parse_xlsx(source.model_copy(update={"byte_hash": "sha256:" + "0" * 64}), pins)
    with pytest.raises(ValueError, match="layout"):
        parse_xlsx(source, logic)


def parse_value_sample(role):
    path = SAMPLES / "value-rules" / f"{role}.xlsx"
    profile = load_layout_profile(ROOT / "config/layouts" / f"value-{role}-v1.yaml")
    source = source_for(path, role, "value-r1").model_copy(
        update={"layout_profile": profile.profile_id}
    )
    return parse_xlsx(source, profile)


def assertions_by_cell(result):
    blocks = {b.block_id: b for b in result.source_blocks}
    return {blocks[a.source_block_ids[0]].locator.cells[0]: a for a in result.assertions}


def test_slash_only_is_blank():
    cells = assertions_by_cell(parse_value_sample("switches"))
    assert "G4" in cells, "mapped source cell must emit a typed assertion"
    assert (cells["G4"].value_state, cells["G4"].value, cells["G4"].raw_text) == (
        ValueState.MISSING,
        None,
        "/",
    )
    assert cells["G5"].value_state == ValueState.MISSING
    assert cells["G5"].raw_text == "  /  "
    assert (cells["C4"].value_state, cells["C4"].value) == (ValueState.KNOWN, "0/1/2/3")
    assert cells["G6"].value == "=literal/label"


def test_false_and_zero_are_values():
    result = parse_value_sample("switches")
    cells = assertions_by_cell(result)
    assert "D4" in cells, "the native Boolean must survive parsing"
    assert cells["D4"].value_state == ValueState.KNOWN and cells["D4"].value is False
    assert cells["F4"].value_state == ValueState.KNOWN
    assert type(cells["F4"].value) is int and cells["F4"].value == 0
    assert cells["E4"].value_state == ValueState.NOT_APPLICABLE
    assert cells["E4"].value is None
    assert cells["D4"].source_block_ids[0] in cells["E4"].source_block_ids
    assert (cells["E5"].value_state, cells["E5"].raw_text) == (ValueState.MISSING, "")
    assert cells["B5"].property == "Physical positions" and cells["B5"].value == 2
    assert cells["C5"].property == "Controlled states" and cells["C5"].value == "0/1/2/3/4"
    assert ParseResult.model_validate_json(result.model_dump_json()) == result


def test_formula_without_cache_is_unknown():
    result = parse_value_sample("switches")
    cells = assertions_by_cell(result)
    assert "B6" in cells, "the missing formula result must be an explicit unknown"
    formula = cells["B6"]
    assert (formula.raw_text, formula.value_state, formula.value) == (
        "=1+1",
        ValueState.MISSING,
        None,
    )
    assert any(
        i.code == "FORMULA_CACHE_MISSING" and i.evidence_ids == formula.source_block_ids
        for i in result.issues
    )
    assert not result.completeness.complete


def test_saved_formula_cache_is_retained_without_asserting_freshness():
    result = parse_value_sample("switches")
    cells = assertions_by_cell(result)
    blocks = {b.locator.cells[0]: b for b in result.source_blocks}
    for ref, expression, saved in (("D6", "=TRUE()", False), ("F6", "=2+2", 0)):
        block = blocks[ref]
        assert block.raw_text == expression
        assert "cached_value" in block.formatting
        assert type(block.formatting["cached_value"]) is type(saved)
        assert block.formatting["cached_value"] == saved
        assert cells[ref].value_state == ValueState.MISSING and cells[ref].value is None
        assert any(
            i.code == "FORMULA_CACHE_UNVERIFIED" and i.evidence_ids == (block.block_id,)
            for i in result.issues
        )
    assert cells["E6"].value_state == ValueState.MISSING


def test_pin_assertions_keep_controller_rows_and_column_scopes():
    result = parse_value_sample("pins")
    cells = assertions_by_cell(result)
    assert "C4" in cells and "C5" in cells
    assert cells["C4"].value == cells["C5"].value == "P7"
    assert cells["A4"].subject_id == cells["C4"].subject_id != cells["C5"].subject_id
    assert cells["A5"].subject_id == cells["C5"].subject_id
    assert (cells["D4"].statement_scope, cells["D4"].value) == ("CURRENT_ORDER", "vent")
    assert (cells["E4"].statement_scope, cells["E4"].value) == ("HISTORICAL_REFERENCE", "lamp")
    assert (cells["F4"].statement_scope, cells["F4"].value) == ("PLANNED_USE", "spare")
    assert result.completeness.complete and not result.issues


@pytest.mark.parametrize("formula", [ArrayFormula("B9:C9", "=B8:C8"), DataTableFormula("B9:C9")])
def test_stored_range_formula_outputs_remain_unverified(tmp_path, formula):
    book = load_workbook(ANCHOR / "logic.xlsx", keep_links=False)
    sheet = book["logic"]
    sheet["B9"] = formula
    sheet["C9"] = 0
    path = tmp_path / "range.xlsx"
    book.save(path)
    result = parse(path, "logic")
    cells = assertions_by_cell(result)
    assert cells["C9"].value_state == ValueState.MISSING and cells["C9"].value is None
    block = next(b for b in result.source_blocks if b.locator.cells == ("C9",))
    assert block.formatting["formula_cell"] == "B9"
    assert block.formatting["cached_value"] == 0
    assert any(
        i.code == "FORMULA_CACHE_UNVERIFIED" and i.evidence_ids == (block.block_id,)
        for i in result.issues
    )


@pytest.mark.parametrize("case", ["partial", "reordered"])
def test_pinned_structure_version_replays_its_original_report(case):
    report = ParseResult.model_validate_json((SAMPLES / case / "pins.normalized.json").read_bytes())
    source = report.document.model_copy(update={"original_path": str(SAMPLES / case / "pins.xlsx")})
    profile = load_layout_profile(ROOT / "config/layouts/mica-pins-v1.yaml")
    assert parse_xlsx(source, profile) == report.model_copy(update={"document": source})


@pytest.mark.parametrize("role", ["pins", "switches"])
def test_value_report_replay_retains_original_values_and_adds_control_header(role):
    folder = SAMPLES / "value-rules"
    prior = ParseResult.model_validate_json((folder / f"{role}.normalized.json").read_bytes())
    expected = prior.model_dump(mode="json")
    expected["document"]["original_path"] = str(folder / f"{role}.xlsx")
    # The original T03 report predates the explicit header added in bb5c650.
    if role == "switches":
        controlled = {"E4", "E5", "E6"}
        for block in expected["source_blocks"]:
            if block["locator"]["cells"][0] in controlled:
                assert "blank_inapplicable_if_false" not in block["formatting"]
                block["formatting"]["blank_inapplicable_if_false"] = "Indicator fitted"
                controlled.remove(block["locator"]["cells"][0])
        assert not controlled
    # JSON equality keeps native false distinct from integer zero.
    assert canonical_json(parse_value_sample(role)) == canonical_json(expected)


def test_unknown_header_blocks_completeness(tmp_path):
    book = load_workbook(ANCHOR / "pins.xlsx", keep_links=False)
    sheet = book["pins"]
    sheet["F4"], sheet["F5"], sheet["F6"] = "CURRENT_ORDER", "Unmapped field", "样本"
    path = tmp_path / "extra-column.xlsx"
    book.save(path)
    result = parse(path, "pins")
    assert result.completeness.mandatory_sections_found
    assert not result.completeness.complete
    assert result.completeness.unmapped_columns == ("pins!F",)
    assert any(i.code == "PARSE_INCOMPLETE" and "pins!F5" in i.message for i in result.issues)
    extra = next(b for b in result.source_blocks if b.locator.cells == ("F6",))
    assert (extra.locator.sheet, extra.raw_text, extra.effective_status) == (
        "pins",
        "样本",
        "UNRESOLVED",
    )
    assert extra.formatting["statement_scope"] is None
    assert "F6" not in assertions_by_cell(result)


@pytest.mark.parametrize(
    ("option", "code"),
    [
        ("max_file_bytes", "ARCHIVE_FILE_LIMIT"),
        ("max_members", "ARCHIVE_MEMBER_LIMIT"),
        ("max_expanded_bytes", "ARCHIVE_EXPANSION_LIMIT"),
    ],
)
def test_archive_limits_precede_extraction(option, code, monkeypatch):

    source = source_for(ANCHOR / "pins.xlsx", "pins")
    profile = load_layout_profile(ROOT / "config/layouts/mica-pins-v1.yaml")
    limits = ArchiveLimits(**{option: 1})
    monkeypatch.setattr(ZipFile, "open", lambda *a, **kw: pytest.fail("read a member payload"))
    with pytest.raises(ArchiveGuardError) as rejected:
        parse_xlsx(source, profile, limits=limits)
    assert rejected.value.code == code
    assert rejected.value.limits == limits


@pytest.mark.parametrize("name", ["../outside.xml", "/absolute.xml", r"C:\office.xml", "a/../b"])
def test_unsafe_entry_rejected_before_member_read(name, monkeypatch):
    source = source_for(ANCHOR / "pins.xlsx", "pins")
    profile = load_layout_profile(ROOT / "config/layouts/mica-pins-v1.yaml")
    original = ZipFile.infolist

    def directory_with_unsafe_name(archive):
        members = original(archive)
        return [*members, ZipInfo(name)]

    monkeypatch.setattr(ZipFile, "infolist", directory_with_unsafe_name)
    monkeypatch.setattr(ZipFile, "open", lambda *a, **kw: pytest.fail("read a member payload"))
    with pytest.raises(ArchiveGuardError, match="ARCHIVE_UNSAFE_ENTRY") as rejected:
        parse_xlsx(source, profile)
    assert rejected.value.member == name


@pytest.mark.parametrize("prior_identity", ["document", "block", "assertion"])
def test_duplicate_source_identity_rejected(prior_identity):
    previous = parse(ANCHOR / "logic.xlsx", "logic")
    ids = {
        "document": previous.document.document_id,
        "block": previous.source_blocks[0].block_id,
        "assertion": previous.assertions[0].assertion_id,
    }
    source = source_for(ANCHOR / "pins.xlsx", "pins")
    profile = load_layout_profile(ROOT / "config/layouts/mica-pins-v1.yaml")
    with pytest.raises(SourceIdentityError) as rejected:
        parse_xlsx(
            source.model_copy(update={"document_id": ids[prior_identity]}),
            profile,
            previous_results=(previous,),
        )
    assert (rejected.value.code, rejected.value.source_id) == (
        "SOURCE_ID_COLLISION",
        ids[prior_identity],
    )
    assert parse_xlsx(source, profile, previous_results=(previous,)).completeness.complete


def test_unicode_filename_roundtrip(tmp_path):
    original = tmp_path / "pins.xlsx"
    note = "保留原始说明和换行。\n" * 256
    book = load_workbook(ANCHOR / "pins.xlsx", keep_links=False)
    book["pins"]["C6"] = note
    book.save(original)
    path = tmp_path / "线束与引脚（修订一）.xlsx"
    path.write_bytes(original.read_bytes())
    result = parse(path, "pins")
    restored = ParseResult.model_validate_json(result.model_dump_json())
    assert restored.document.original_path == str(path)
    assert restored.source_blocks == parse(original, "pins").source_blocks
    observed = next(block for block in restored.source_blocks if block.locator.cells == ("C6",))
    assert observed.raw_text == note
    assert observed.locator.text_span.end == len(note)
    assert restored.archive_limits is not None


def test_effective_limits_roundtrip_at_inclusive_boundaries():

    path = SAMPLES / "partial/pins.xlsx"
    with ZipFile(path) as archive:
        members = archive.infolist()
    limits = ArchiveLimits(
        max_file_bytes=path.stat().st_size,
        max_members=len(members),
        max_expanded_bytes=sum(member.file_size for member in members),
    )
    source = source_for(path, "pins")
    profile = load_layout_profile(ROOT / "config/layouts/mica-pins-v1.yaml")
    result = parse_xlsx(source, profile, limits=limits)
    assert not result.completeness.complete
    assert ParseResult.model_validate_json(result.model_dump_json()).archive_limits == limits
    old_report = result.model_dump_json(exclude={"archive_limits"})
    assert ParseResult.model_validate_json(old_report).archive_limits is None


def test_invalid_document_archive_is_a_typed_rejection(tmp_path):
    path = tmp_path / "unreadable.xlsx"
    path.write_bytes(b"synthetic placeholder")
    with pytest.raises(ArchiveGuardError, match="ARCHIVE_INVALID"):
        parse(path, "pins")


def test_wrong_native_document_type_is_a_typed_rejection():
    path = ROOT / "tests/fixtures/anchors/knowledge/function-library.docx"
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        parse(path, "pins")


def test_shared_guard_accepts_native_docx_with_the_same_limits():
    path = ROOT / "tests/fixtures/anchors/knowledge/function-library.docx"
    source = source_for(path, "library")
    assert read_guarded_archive(source, ArchiveLimits()) == path.read_bytes()
    with pytest.raises(ArchiveGuardError, match="ARCHIVE_MEMBER_LIMIT"):
        read_guarded_archive(source, ArchiveLimits(max_members=1))


@pytest.mark.parametrize("difference", [-1, 1])
def test_shared_guard_checks_declared_size_against_member_bytes(difference, monkeypatch):
    source = source_for(ANCHOR / "pins.xlsx", "pins")
    original = ZipFile.infolist

    def directory_with_miscount(archive):
        members = original(archive)
        members[0].file_size += difference
        return members

    monkeypatch.setattr(ZipFile, "infolist", directory_with_miscount)
    with pytest.raises(ArchiveGuardError, match="ARCHIVE_INVALID"):
        read_guarded_archive(source, ArchiveLimits())


def test_invalid_cached_value_is_a_typed_rejection(tmp_path):
    path = tmp_path / "invalid-cache.xlsx"
    with ZipFile(SAMPLES / "value-rules/switches.xlsx") as native, ZipFile(path, "w") as output:
        for name in native.namelist():
            data = native.read(name)
            if name == "xl/worksheets/sheet1.xml":
                sheet = ElementTree.fromstring(data)
                sheet.find(".//{*}c[@r='F6']/{*}v").text = "invalid numeric cache"
                data = ElementTree.tostring(sheet)
            output.writestr(name, data)
    profile = load_layout_profile(ROOT / "config/layouts/value-switches-v1.yaml")
    source = source_for(path, "switches").model_copy(update={"layout_profile": profile.profile_id})
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        parse_xlsx(source, profile)


def test_unrecognized_zip_version_is_a_typed_rejection(tmp_path):
    path = tmp_path / "future-format.xlsx"
    member = ZipInfo("example.txt")
    member.extract_version = 99
    with ZipFile(path, "w") as archive:
        archive.writestr(member, "synthetic content")
    with pytest.raises(ArchiveGuardError, match="ARCHIVE_UNSUPPORTED_ENTRY"):
        parse(path, "pins")


def test_archived_section_without_scope_token_stays_unresolved(tmp_path):
    book = load_workbook(ANCHOR / "pins.xlsx")
    sheet = book["pins"]
    sheet["B8"] = "Archived installation"
    sheet["B9"] = "Prior order connection"
    sheet["B10"] = "archived endpoint"
    path = tmp_path / "archived.xlsx"
    book.save(path)

    result = parse(path, "pins")
    assert not result.completeness.complete
    assert "B10" not in assertions_by_cell(result)
    block = next(b for b in result.source_blocks if b.locator.cells == ("B10",))
    assert block.raw_text == "archived endpoint"
    assert block.effective_status == "UNRESOLVED"


def test_row_strike_requires_review_without_cell_override(tmp_path):
    from openpyxl.styles import Font

    book = load_workbook(ANCHOR / "pins.xlsx")
    sheet = book["pins"]
    sheet["B6"]._style = None
    sheet.row_dimensions[6].font = Font(strike=True)
    path = tmp_path / "struck.xlsx"
    book.save(path)

    result = parse(path, "pins")
    assert not result.completeness.complete
    assert assertions_by_cell(result)["B6"].value_state == ValueState.MISSING
    assert assertions_by_cell(result)["A6"].value_state == ValueState.KNOWN


def test_layout_rejects_duplicate_mapping_keys(tmp_path):
    path = tmp_path / "pins.yaml"
    path.write_text(
        "profile_id: example\nrole: pins\nsheet: pins\npreamble_rows: 0\n"
        "required_headers:\n  CURRENT_ORDER: [Pin, Device]\n  CURRENT_ORDER: [Pin]\n"
    )
    with pytest.raises(ValueError, match="Duplicate"):
        load_layout_profile(path)


def test_worksheet_work_limit_rejects_before_editable_loading(monkeypatch):
    from busconfig.ingest import xlsx_parser

    def unexpected_load(*args, **kwargs):
        pytest.fail("worksheet work must be checked before editable loading")

    monkeypatch.setattr(xlsx_parser, "load_workbook", unexpected_load)
    source = source_for(ANCHOR / "pins.xlsx", "pins")
    profile = load_layout_profile(ROOT / "config/layouts/mica-pins-v1.yaml")
    limits = ArchiveLimits(max_worksheet_cells=3)
    with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT") as exc:
        parse_xlsx(source, profile, limits=limits)
    assert exc.value.limits == limits


def test_legacy_parse_report_omits_unknown_archive_limits():
    import json

    report = json.loads((SAMPLES / "partial/pins.normalized.json").read_bytes())
    report.pop("archive_limits", None)
    assert ParseResult.model_validate_json(json.dumps(report)).model_dump(mode="json") == report


def test_merge_geometry_counts_before_editable_loading(tmp_path, monkeypatch):
    from busconfig.ingest import xlsx_parser

    workbook = load_workbook(ANCHOR / "pins.xlsx")
    workbook["pins"].merge_cells("A12:J23")
    path = tmp_path / "merged.xlsx"
    workbook.save(path)

    def unexpected_load(*args, **kwargs):
        pytest.fail("merge work must be checked before editable loading")

    monkeypatch.setattr(xlsx_parser, "load_workbook", unexpected_load)
    source = source_for(path, "pins")
    profile = load_layout_profile(ROOT / "config/layouts/mica-pins-v1.yaml")
    with pytest.raises(ArchiveGuardError, match="XLSX_WORKSHEET_LIMIT"):
        parse_xlsx(source, profile, limits=ArchiveLimits(max_worksheet_cells=100))


@pytest.mark.parametrize("columns", ["B", "B:C", "A"])
def test_hidden_column_or_merged_scope_origin_is_unresolved(tmp_path, columns):
    book = load_workbook(ANCHOR / "logic.xlsx", keep_links=False)
    sheet = book["logic"]
    if ":" in columns:
        sheet.column_dimensions.group("B", "C", hidden=True)
    else:
        sheet.column_dimensions[columns].hidden = True
    path = tmp_path / "columns.xlsx"
    book.save(path)
    book.close()
    result = parse(path, "logic")
    target = next(b for b in result.source_blocks if b.locator.cells == ("B8",))
    assert not result.completeness.complete and target.effective_status == "UNRESOLVED"
    key = "scope_hidden" if columns == "A" else "column_hidden"
    assert target.formatting[key] is True and "While asleep" in target.raw_text
    assert "B8" not in assertions_by_cell(result)
    if columns == "B:C":
        assert "C8" not in assertions_by_cell(result)
