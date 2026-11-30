"""Extract structure and typed source assertions from profiled native worksheets."""

import math
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import get_args

import yaml
from openpyxl import load_workbook
from openpyxl.cell.rich_text import CellRichText
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.cell_range import CellRange
from openpyxl.worksheet.formula import ArrayFormula, DataTableFormula

from busconfig.domain.contracts import (
    ArchiveLimits,
    Completeness,
    Issue,
    LayoutProfile,
    ParseResult,
    SourceAssertion,
    SourceBlock,
    SourceDocument,
    StatementScope,
    TextSpan,
    ValueState,
    XlsxLocator,
)
from busconfig.domain.invariants import source_block_id, validate_source_ids
from busconfig.domain.serialization import canonical_hash
from busconfig.ingest.file_guard import ArchiveGuardError, read_guarded_archive

_STRUCTURE_VERSION = "xlsx-structure-v1"
PARSER_VERSION = "xlsx-values-v2"


def load_layout_profile(path: Path) -> LayoutProfile:
    """Load the caller's local layout configuration, independent of workbook content."""
    return LayoutProfile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


@dataclass
class _Extraction:
    blocks: list[SourceBlock] = field(default_factory=list)
    assertions: list[SourceAssertion] = field(default_factory=list)
    formula_issues: list[Issue] = field(default_factory=list)
    supported: list[str] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)
    mapped: list[str] = field(default_factory=list)
    unmapped: list[str] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    mandatory_found: bool = False

    def unsupported_region(self, region: str, reason: str) -> None:
        self.unsupported.append(region)
        self.messages.append(f"{region}: {reason}")

    def formula_review(self, block: SourceBlock) -> None:
        address = f"{block.locator.sheet}!{block.locator.cells[0]}"
        if block.formatting["cached_value"] is None:
            code, reason = "FORMULA_CACHE_MISSING", "no stored formula result"
        else:
            code, reason = "FORMULA_CACHE_UNVERIFIED", "stored formula result requires review"
        self.unsupported.append(address)
        self.formula_issues.append(
            Issue(
                issue_id=f"ISSUE-{block.block_id}-cache",
                code=code,
                scope=block.document_id,
                evidence_ids=(block.block_id,),
                resolution_target=block.block_id,
                message=f"{address}: {reason}",
            )
        )

    def result(self, source: SourceDocument, limits: ArchiveLimits) -> ParseResult:
        return ParseResult(
            document=source,
            archive_limits=limits,
            source_blocks=tuple(self.blocks),
            assertions=tuple(self.assertions),
            issues=tuple(
                Issue(
                    issue_id=f"{source.document_id}-parse-{number}",
                    code="PARSE_INCOMPLETE",
                    scope=source.document_id,
                    evidence_ids=(),
                    resolution_target=source.layout_profile,
                    message=message,
                )
                for number, message in enumerate(self.messages, 1)
            )
            + tuple(self.formula_issues),
            completeness=Completeness(
                complete=not (self.messages or self.formula_issues),
                supported_regions=tuple(self.supported),
                unsupported_regions=tuple(self.unsupported),
                mapped_columns=tuple(self.mapped),
                unmapped_columns=tuple(self.unmapped),
                mandatory_sections_found=self.mandatory_found,
            ),
        )


def _raw_text(cell):
    value = cell.value
    if isinstance(value, ArrayFormula):
        return value.text or ""
    if isinstance(value, DataTableFormula) or value is None:
        return ""
    return str(value)


def _table_rows(sheet, rows, header_row, profile, extracted):
    """Stop at a second scope band. The profile describes exactly one table."""
    data_rows = sorted(row for row in rows if row > header_row)
    scopes = get_args(StatementScope)
    labels = {name for names in profile.required_headers.values() for name in names}
    for index, row in enumerate(data_rows):
        values = [sheet.cell(row, col).value for col in rows[row]]
        if not any(value in scopes for value in values):
            continue
        separate_band = all(value in scopes for value in values) and (
            row - 1 not in rows or len(values) > 1
        )
        known_header = any(
            _raw_text(sheet.cell(row + 1, col)) in labels for col in rows.get(row + 1, ())
        )
        if separate_band or known_header:
            remainder = set.union(*(rows[r] for r in data_rows[index:]))
            start = sheet.cell(row, min(remainder)).coordinate
            end = sheet.cell(data_rows[-1], max(remainder)).coordinate
            extracted.unsupported_region(f"{sheet.title}!{start}:{end}", "unexpected scope band")
            return data_rows[:index]
    return data_rows


def _map_headers(sheet, band_row, columns, profile, unsupported_merges, extracted, formula_cells):
    # Only a horizontal merge *in the scope band* grants inheritance.
    band_merges = {
        col: region
        for region in sheet.merged_cells.ranges
        if region.min_row == region.max_row == band_row
        for col in range(region.min_col, region.max_col + 1)
    }
    contexts = {}
    pairs = {}
    for col in columns:
        merge = band_merges.get(col)
        scope = sheet.cell(band_row, merge.min_col if merge else col)
        header = sheet.cell(band_row + 1, col)
        contexts[col] = {
            "header": _raw_text(header),
            "header_cell": header.coordinate,
            "scope_text": _raw_text(scope),
            "scope_cell": scope.coordinate,
            "scope_range": str(merge) if merge else None,
            "statement_scope": None,
        }
        if any(header.coordinate in r or scope.coordinate in r for r in unsupported_merges):
            continue
        if header.coordinate in formula_cells or scope.coordinate in formula_cells:
            continue
        if scope.data_type == header.data_type == "s" and not (
            scope.font.strike
            or header.font.strike
            or isinstance(scope.value, CellRichText)
            or isinstance(header.value, CellRichText)
        ):
            pairs[col] = (scope.value, header.value)

    counts = Counter(pairs.values())
    required = {
        (scope, name) for scope, names in profile.required_headers.items() for name in names
    }
    mapped = set()
    for col, context in contexts.items():
        pair = pairs.get(col)
        address = f"{sheet.title}!{get_column_letter(col)}"
        if pair in required and counts[pair] == 1:
            extracted.mapped.append(address)
            mapped.add(pair)
            context["statement_scope"] = pair[0]
            extracted.supported.append(f"{sheet.title}!{context['header_cell']}")
        else:
            extracted.unmapped.append(address)
            extracted.messages.append(
                f"{sheet.title}!{context['header_cell']}: unmapped or ambiguous header "
                f"{context['header']!r} under {context['scope_text']!r} at {context['scope_cell']}"
            )
    missing = required - mapped
    extracted.mandatory_found = not missing
    for scope, name in sorted(missing):
        extracted.messages.append(f"{sheet.title}: missing required header {name!r} in {scope}")
    return contexts


def _data_block(cell, source, metadata, unresolved):
    raw = _raw_text(cell)
    locator = XlsxLocator(
        sheet=cell.parent.title,
        cells=(cell.coordinate,),
        text_span=TextSpan(start=0, end=len(raw)),
    )
    return SourceBlock(
        block_id=source_block_id(source, locator),
        document_id=source.document_id,
        document_hash=source.byte_hash,
        locator=locator,
        raw_text=raw,
        effective_status="UNRESOLVED" if unresolved else "CURRENT",
        formatting=metadata,
    )


def _restore_link_blanks(sheet, data, *, data_only=False):
    # The editable openpyxl view binds hyperlinks by filling an empty cell with
    # the target. Its streaming view reads the original value without that substitution.
    ambiguous = {
        cell.coordinate: cell
        for cell in sheet._cells.values()
        if cell.hyperlink and cell.value in (cell.hyperlink.target, cell.hyperlink.location)
    }
    if not ambiguous:
        return
    with closing(
        load_workbook(BytesIO(data), read_only=True, data_only=data_only, keep_links=False)
    ) as raw_book:
        linked = ambiguous.values()
        region = raw_book[sheet.title].iter_rows(
            min_row=min(c.row for c in linked),
            max_row=max(c.row for c in linked),
            min_col=min(c.column for c in linked),
            max_col=max(c.column for c in linked),
        )
        for row in region:
            for cell in row:
                if cell.value is not None:
                    ambiguous.pop(cell.coordinate, None)
    for cell in ambiguous.values():
        cell.value = None


def _formula_caches(sheet, data, rows, columns):
    """Pair formula cells and range outputs with the cached view of the same bytes."""
    formulas = [c for c in sheet._cells.values() if c.data_type == "f"]
    if not formulas:
        return {}
    owners = {cell.coordinate: cell.coordinate for cell in formulas}
    for cell in formulas:
        if isinstance(cell.value, (ArrayFormula, DataTableFormula)):
            region = CellRange(cell.value.ref)
            covered_rows = (row for row in rows if region.min_row <= row <= region.max_row)
            covered_columns = [col for col in columns if region.min_col <= col <= region.max_col]
            for row in covered_rows:
                for col in covered_columns:
                    owners.setdefault(sheet.cell(row, col).coordinate, cell.coordinate)
    caches = {}
    with closing(load_workbook(BytesIO(data), data_only=True, keep_links=False)) as saved:
        cached_sheet = saved[sheet.title]
        _restore_link_blanks(cached_sheet, data, data_only=True)
        for ref, owner in owners.items():
            cached = cached_sheet[ref]
            value = cached.value
            if not _native_scalar(value):
                # The JSON evidence envelope can retain Excel dates/durations as display text.
                value = _raw_text(cached)
            caches[ref] = {
                "formula_cell": owner,
                "cached_value": value,
                "cached_data_type": cached.data_type,
            }
    return caches


def _native_scalar(value):
    if isinstance(value, float):
        return math.isfinite(value)
    return value is None or isinstance(value, (str, int, bool))


def _assert_row(source, sheet_name, row, observations, profile):
    # Row identity scopes native fields before any domain entity linking takes place.
    digest = canonical_hash(
        (source.document_id, source.byte_hash, source.business_revision, sheet_name, row)
    )
    subject_id = "ROW-" + digest.removeprefix("sha256:")
    false_flags = {
        key: block.block_id
        for key, (block, value) in observations.items()
        if value is False and block.effective_status == "CURRENT"
    }
    for (scope, header), (block, native) in observations.items():
        value, state = None, ValueState.MISSING
        evidence = [block.block_id]
        if block.effective_status == "CURRENT":
            blank = (
                native is None
                or native == ""
                or (isinstance(native, str) and native.strip() == "/")
            )
            flag = profile.blank_inapplicable_if_false.get(scope, {}).get(header)
            if not blank:
                value, state = native, ValueState.KNOWN
            elif (scope, flag) in false_flags:
                state = ValueState.NOT_APPLICABLE
                evidence.append(false_flags[(scope, flag)])
        assertion_hash = canonical_hash(
            (source.parser_version, source.layout_profile, block.block_id)
        )
        yield SourceAssertion(
            assertion_id="ASSERT-" + assertion_hash.removeprefix("sha256:"),
            subject_id=subject_id,
            property=header,
            statement_scope=scope,
            value=value,
            value_state=state,
            raw_text=block.raw_text,
            source_block_ids=tuple(evidence),
            origin="NATIVE_DOCUMENT",
        )


def _extract_sheet(sheet, source, profile, extracted, data):
    # iter_rows() materializes the bounding rectangle, including distant, unauthored cells.
    # Index the native cells once before requesting blank cells in profiled rows.
    rows = defaultdict(set)
    for cell in sheet._cells.values():
        if cell.row > profile.preamble_rows and (cell.value is not None or cell.hyperlink):
            rows[cell.row].add(cell.column)
    if not rows:
        extracted.unsupported_region(sheet.title, "missing scope band and field headers")
        return
    band_row = min(rows)
    header_row = band_row + 1
    data_rows = _table_rows(sheet, rows, header_row, profile, extracted)
    columns = sorted(set.union(rows[band_row], rows[header_row], *(rows[r] for r in data_rows)))
    emit_values = source.parser_version == PARSER_VERSION
    caches = (
        _formula_caches(sheet, data, [band_row, header_row, *data_rows], columns)
        if emit_values
        else {}
    )
    # These profiles declare no grouped data rows or merged field labels.
    unsupported_merges = sorted(
        (
            r
            for r in sheet.merged_cells.ranges
            if r.max_row >= band_row and not (r.min_row == r.max_row == band_row)
        ),
        key=str,
    )
    for region in unsupported_merges:
        extracted.unsupported_region(f"{sheet.title}!{region}", "merge outside the scope band")
    contexts = _map_headers(
        sheet, band_row, columns, profile, unsupported_merges, extracted, caches
    )
    if not data_rows:
        extracted.mandatory_found = False
        extracted.messages.append(f"{sheet.title}: missing data rows beneath the headers")
        return
    hidden_band = any(sheet.row_dimensions[r].hidden for r in (band_row, header_row))
    hidden_table = hidden_band or sheet.sheet_state != "visible"
    if hidden_table:
        extracted.unsupported_region(sheet.title, "sheet or header band is hidden")

    for row in data_rows:
        observations = {}
        hidden_row = bool(sheet.row_dimensions[row].hidden)
        if hidden_row:
            extracted.unsupported_region(f"{sheet.title}!{row}:{row}", "hidden data row")
        for col, context in contexts.items():
            cell = sheet.cell(row, col)
            metadata = dict(context, row_hidden=hidden_row, data_type=cell.data_type)
            unresolved = hidden_table or hidden_row or context["statement_scope"] is None
            for region in unsupported_merges:
                if cell.coordinate in region:
                    unresolved = True
                    metadata["merged_range"] = str(region)
            if cell.hyperlink:
                metadata["hyperlink"] = cell.hyperlink.target or cell.hyperlink.location
            if isinstance(cell.value, (ArrayFormula, DataTableFormula)):
                metadata["formula_attributes"] = dict(cell.value)
            review = {"f": "formula requires value review", "e": "spreadsheet error"}.get(
                cell.data_type
            )
            is_formula = cell.coordinate in caches
            if is_formula:
                metadata.update(caches[cell.coordinate])
                review = "formula requires value review"
            elif emit_values and not _native_scalar(cell.value):
                review = "native value requires type review"
            if cell.font.strike or isinstance(cell.value, CellRichText):
                review = "effective text requires formatting review"
            if review and not is_formula:
                extracted.unsupported_region(f"{sheet.title}!{cell.coordinate}", review)
            block = _data_block(cell, source, metadata, unresolved or bool(review))
            extracted.blocks.append(block)
            if is_formula:
                extracted.formula_review(block)
            if emit_values and not unresolved:
                observations[(context["statement_scope"], context["header"])] = (block, cell.value)
            if block.effective_status == "CURRENT":
                extracted.supported.append(f"{sheet.title}!{cell.coordinate}")
        if observations:
            extracted.assertions.extend(
                _assert_row(source, sheet.title, row, observations, profile)
            )


def parse_xlsx(
    source: SourceDocument,
    profile: LayoutProfile,
    *,
    limits: ArchiveLimits = ArchiveLimits(),
    previous_results: tuple[ParseResult, ...] = (),
) -> ParseResult:
    """Read pinned local bytes. Formula expressions and link targets remain inert data."""
    if (source.layout_profile, source.role) != (profile.profile_id, profile.role):
        raise ValueError("Declared source role and layout must match the supplied profile")
    if source.parser_version not in {_STRUCTURE_VERSION, PARSER_VERSION}:
        raise ValueError(f"Unsupported XLSX parser version {source.parser_version!r}")
    data = read_guarded_archive(source, limits)
    extracted = _Extraction()
    try:
        with closing(
            load_workbook(BytesIO(data), data_only=False, keep_links=False, rich_text=True)
        ) as book:
            for name in book.sheetnames:
                if name != profile.sheet:
                    extracted.unsupported_region(name, "no sheet mapping in this layout")
            if profile.sheet in {sheet.title for sheet in book.worksheets}:
                sheet = book[profile.sheet]
                _restore_link_blanks(sheet, data)
                _extract_sheet(sheet, source, profile, extracted, data)
            else:
                extracted.unsupported_region(profile.sheet, "required worksheet missing")
    except (OSError, KeyError, ValueError, SyntaxError, TypeError, IndexError) as exc:
        raise ArchiveGuardError("INVALID_XLSX", limits) from exc

    result = extracted.result(source, limits)
    if previous_results:
        imports = (*previous_results, result)
        validate_source_ids(
            [item.document for item in imports],
            [block for item in imports for block in item.source_blocks],
            [assertion for item in imports for assertion in item.assertions],
        )
    return result
