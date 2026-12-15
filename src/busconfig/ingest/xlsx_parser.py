"""Extract structure and typed source assertions from profiled native worksheets."""

import math
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import get_args
from zipfile import BadZipFile

import yaml
from lxml import etree
from openpyxl import load_workbook
from openpyxl.cell.rich_text import CellRichText
from openpyxl.packaging.relationship import get_dependents, get_rels_path
from openpyxl.reader.excel import ExcelReader
from openpyxl.utils import coordinate_to_tuple, get_column_letter
from openpyxl.utils.datetime import ISO_DURATION, ISO_REGEX
from openpyxl.worksheet.cell_range import CellRange
from openpyxl.worksheet.formula import ArrayFormula, DataTableFormula
from openpyxl.xml.constants import REL_NS, SHEET_MAIN_NS, XLSM, XLSX, XLTM, XLTX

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
from busconfig.ingest.xlsx_formulas import FormulaCells
from busconfig.ingest.xlsx_native import OrderMarkers

_STRUCTURE_VERSION = "xlsx-structure-v1"
PARSER_VERSION = "xlsx-values-v2"
# A stricter intake rule changes which bytes may proceed even when the
# extracted values for accepted documents do not change.
PACKAGE_VERSION = "xlsx-package-v3"


class _UniqueProfileLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        self.flatten_mapping(node)
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise ValueError(f"Duplicate layout mapping key {key!r}")
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load_layout_profile(path: Path) -> LayoutProfile:
    """Load the caller's local layout configuration, independent of workbook content."""
    return LayoutProfile.model_validate(
        yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueProfileLoader)
    )


def _read_package(reader: ExcelReader, limits: ArchiveLimits) -> None:
    reader.read_manifest()
    # A filename does not determine the native part type. The reader also opens
    # templates and macro workbooks, and raises IOError for other OOXML packages.
    package = reader.package
    declared = {p.ContentType for p in (*package.Override, *package.Default)}
    main_count = sum(p.ContentType == XLSX for p in (*package.Override, *package.Default))
    if main_count != 1 or declared.intersection({XLSM, XLTM, XLTX}):
        raise ArchiveGuardError("INVALID_XLSX", limits)


@contextmanager
def _decode_errors(limits, member=None):
    try:
        yield
    except ArchiveGuardError:
        raise
    except (
        BadZipFile,
        OSError,
        KeyError,
        ValueError,
        SyntaxError,
        TypeError,
        IndexError,
        OverflowError,
    ) as exc:
        raise ArchiveGuardError("INVALID_XLSX", limits, member) from exc


def _order_sheets(data, limits, *, dense_rows=False, require_visible=False):
    with _decode_errors(limits):
        owners = _preflight(data, limits, dense_rows=dense_rows, order=True)
        reader = ExcelReader(BytesIO(data), read_only=True, keep_links=False)
        with reader.archive:
            reader.read()
            markers = OrderMarkers.from_reader(reader, limits)
            sheets = {}
            for sheet in reader.wb.worksheets:
                if sheet.title in sheets:
                    raise ValueError("duplicate sheet")
                sheets[sheet.title] = markers.inspect(sheet, require_visible=require_visible)
            return sheets, owners


def check_stored_workbook(
    data: bytes, limits: ArchiveLimits, *, require_visible: bool = True
) -> None:
    """Recheck digest-verified, archive-guarded order bytes under the current package policy.

    Only a reviewable draft may retain obscured evidence. No caller may accept
    competing native coordinates or values, including an already stored workbook.
    """
    _order_sheets(data, limits, dense_rows=True, require_visible=require_visible)


def check_worksheet_work(
    data: bytes, limits: ArchiveLimits, *, dense_rows=False, order=False
) -> None:
    """Bound native decoding and sparse-grid work before loading any worksheet."""
    with _decode_errors(limits):
        _preflight(data, limits, dense_rows=dense_rows, order=order)


def _worksheet_parts(reader, limits, order):
    workbook = reader.parser.workbook_part_name
    # The decoder keeps only one list when the workbook declares several.
    document = etree.fromstring(
        reader.archive.read(workbook),
        parser=etree.XMLParser(resolve_entities=False, no_network=True),
    )
    tables = document.findall(f"{{{SHEET_MAIN_NS}}}sheets")
    if len(tables) != 1 or len(tables[0].findall(f"{{{SHEET_MAIN_NS}}}sheet")) != len(
        reader.parser.sheets
    ):
        raise ArchiveGuardError("INVALID_XLSX", limits, workbook)
    if not order:
        for sheet, relation in reader.parser.find_sheets():
            if "chartsheet" not in relation.Type and relation.target in reader.valid_files:
                yield sheet, relation.target
        return

    # find_sheets skips missing IDs, read_worksheets skips missing parts, and a
    # relationship dictionary hides duplicate IDs. Check the native list first.
    rels = get_dependents(reader.archive, get_rels_path(workbook))
    by_id = rels.to_dict()
    if not reader.parser.sheets or len(rels) != len(by_id):
        raise ArchiveGuardError("INVALID_XLSX", limits, workbook)
    names, numbers, targets = set(), set(), set()
    for sheet in reader.parser.sheets:
        relation = by_id.get(sheet.id)
        if (
            not sheet.id
            or not sheet.name
            or sheet.name.lower() in names
            or sheet.sheetId in numbers
            or relation is None
            or relation.TargetMode == "External"
            or relation.Type not in {f"{REL_NS}/worksheet", f"{REL_NS}/chartsheet"}
        ):
            raise ArchiveGuardError("INVALID_XLSX", limits, workbook)
        target = relation.target
        if target in targets or target not in reader.valid_files:
            raise ArchiveGuardError("INVALID_XLSX", limits, target)
        names.add(sheet.name.lower())
        numbers.add(sheet.sheetId)
        targets.add(target)
        if relation.Type == f"{REL_NS}/worksheet":
            yield sheet, target


def _complete_date(raw):
    # openpyxl accepts a prefix and an optional separator even with no time.
    if not raw.isascii():
        return False
    if match := ISO_REGEX.fullmatch(raw):
        return bool(match["date"] and match["time"]) == ("T" in raw)
    return ISO_DURATION.fullmatch(raw) is not None


def _preflight(data, limits, *, dense_rows, order):
    owners = {}
    reader = ExcelReader(BytesIO(data), read_only=True, keep_links=False)
    with reader.archive as archive:
        _read_package(reader, limits)
        reader.read_workbook()
        work = 0
        for sheet, target in _worksheet_parts(reader, limits, order):
            formulas = FormulaCells()
            rows = set()
            columns = set()
            link_bounds = None
            sheet_ns = f"{{{SHEET_MAIN_NS}}}"
            row_index = column_index = last_row = 0
            with _decode_errors(limits, target), archive.open(target) as stream:
                elements = etree.iterparse(
                    stream, events=("start", "end"), resolve_entities=False, no_network=True
                )
                for event, item in elements:
                    tag = item.tag
                    if event == "start":
                        if order and item.getparent() is None and tag != sheet_ns + "worksheet":
                            raise ArchiveGuardError("INVALID_XLSX", limits, target)
                        if tag == sheet_ns + "row":
                            row_index = int(item.get("r", row_index + 1))
                            if order and not 1 <= row_index <= 1048576:
                                raise ArchiveGuardError("INVALID_XLSX", limits, target)
                            last_row = max(last_row, row_index)
                            column_index = 0
                            work += 1
                        continue
                    if tag == sheet_ns + "col":
                        start, end = int(item.get("min", "0")), int(item.get("max", "0"))
                        if not 1 <= start <= end <= 16384:
                            raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", limits, target)
                        work += end - start + 1
                    elif tag == sheet_ns + "c":
                        work += 1
                        if ref := item.get("r"):
                            row, column_index = coordinate_to_tuple(ref)
                        else:
                            row, column_index = row_index, column_index + 1
                        if order and (
                            item.getparent().tag != sheet_ns + "row"
                            or row != row_index
                            or not 1 <= column_index <= 16384
                        ):
                            raise ArchiveGuardError("INVALID_XLSX", limits, target)
                        rows.add(row)
                        columns.add(column_index)
                        if order:
                            if item.get("t") == "d" and (raw := item.findtext(sheet_ns + "v")):
                                if not _complete_date(raw):
                                    raise ArchiveGuardError("INVALID_XLSX", limits, target)
                            formulas.inspect(item, row, column_index)
                    elif tag in {sheet_ns + name for name in ("mergeCell", "hyperlink", "f")} and (
                        ref := item.get("ref")
                    ):
                        bounds = CellRange(ref)
                        work += (bounds.max_row - bounds.min_row + 1) * (
                            bounds.max_col - bounds.min_col + 1
                        )
                        if tag == sheet_ns + "hyperlink":
                            if link_bounds is None:
                                link_bounds = bounds
                            else:
                                link_bounds = link_bounds.union(bounds)
                    if work > limits.max_worksheet_cells:
                        raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", limits, target)
                    # Retain formula and scalar payloads through the enclosing cell's end event.
                    if (
                        order
                        and item.getparent() is not None
                        and item.getparent().tag == sheet_ns + "c"
                    ):
                        continue
                    item.clear()
                    while item.getprevious() is not None:
                        del item.getparent()[0]
                if order:
                    owners[sheet.name] = formulas.finish()
            if dense_rows:
                work += last_row * max(columns, default=1)
            else:
                work += len(rows) * len(columns)
            if link_bounds is not None:
                work += (link_bounds.max_row - link_bounds.min_row + 1) * (
                    link_bounds.max_col - link_bounds.min_col + 1
                )
            if work > limits.max_worksheet_cells:
                raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", limits, target)
    return owners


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
        scope_present = any(value in scopes for value in values)
        separate_band = all(value in scopes for value in values) and (
            row - 1 not in rows or len(values) > 1
        )
        known_header = any(
            _raw_text(sheet.cell(row + 1, col)) in labels for col in rows.get(row + 1, ())
        )
        repeated_headers = all(isinstance(value, str) and value in labels for value in values)
        if repeated_headers or (scope_present and (separate_band or known_header)):
            start_index = index
            if repeated_headers and index > 0 and data_rows[index - 1] == row - 1:
                preceding = data_rows[index - 1]
                if preceding - 1 not in rows:
                    start_index -= 1
            remainder = set.union(*(rows[r] for r in data_rows[start_index:]))
            start = sheet.cell(data_rows[start_index], min(remainder)).coordinate
            end = sheet.cell(data_rows[-1], max(remainder)).coordinate
            extracted.unsupported_region(f"{sheet.title}!{start}:{end}", "unexpected scope band")
            return data_rows[:start_index], data_rows[start_index:]
    return data_rows, []


def _requires_format_review(cell, markers):
    return (cell.row, cell.column) in markers.marked or isinstance(cell.value, CellRichText)


def _map_headers(
    sheet,
    band_row,
    columns,
    profile,
    unsupported_merges,
    extracted,
    formula_cells,
    markers,
):
    hidden_columns = markers.hidden_columns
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
        if col in hidden_columns or scope.column in hidden_columns:
            if col in hidden_columns:
                contexts[col]["column_hidden"] = True
            if scope.column in hidden_columns:
                contexts[col]["scope_hidden"] = True
            extracted.unsupported_region(
                f"{sheet.title}!{header.coordinate}", "hidden column or scope"
            )
            continue
        if any(header.coordinate in r or scope.coordinate in r for r in unsupported_merges):
            continue
        if header.coordinate in formula_cells or scope.coordinate in formula_cells:
            continue
        if scope.data_type == header.data_type == "s" and not (
            _requires_format_review(scope, markers)
            or _requires_format_review(header, markers)
            or (band_row, col) in markers.marked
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


def _formula_caches(sheet, data, rows, columns, owners):
    """Pair each validated formula output with the cached view of the same bytes."""
    if not owners:
        return {}
    caches = {}
    with closing(load_workbook(BytesIO(data), data_only=True, keep_links=False)) as saved:
        cached_sheet = saved[sheet.title]
        _restore_link_blanks(cached_sheet, data, data_only=True)
        for (row, column), owner in owners.items():
            if row not in rows or column not in columns:
                continue
            cached = cached_sheet.cell(row, column)
            value = cached.value
            if not _native_scalar(value):
                # The JSON evidence envelope can retain Excel dates/durations as display text.
                value = _raw_text(cached)
            caches[cached.coordinate] = {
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


def _extract_sheet(sheet, source, profile, extracted, data, limits, markers, owners):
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
    data_rows, unresolved_rows = _table_rows(sheet, rows, header_row, profile, extracted)
    columns = sorted(set.union(rows[band_row], rows[header_row], *(rows[r] for r in data_rows)))
    if len(data_rows) * len(columns) > limits.max_worksheet_cells:
        raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", limits, sheet.title)
    emit_values = source.parser_version == PARSER_VERSION
    caches = (
        _formula_caches(sheet, data, rows, set.union(*rows.values()), owners) if emit_values else {}
    )
    trailing_blocks = []
    for row in unresolved_rows:
        for column in sorted(rows[row]):
            cell = sheet.cell(row, column)
            metadata = {"statement_scope": None, "data_type": cell.data_type}
            if isinstance(cell.value, (ArrayFormula, DataTableFormula)):
                metadata["formula_attributes"] = dict(cell.value)
            if cell.hyperlink:
                metadata["hyperlink"] = cell.hyperlink.target or cell.hyperlink.location
            metadata.update(caches.get(cell.coordinate, {}))
            block = _data_block(cell, source, metadata, True)
            if cell.coordinate in caches:
                extracted.formula_review(block)
            trailing_blocks.append(block)
    # These profiles declare no grouped data rows or merged field labels.
    unsupported_merges = sorted(
        (
            r
            for r in sheet.merged_cells.ranges
            if r.max_row >= band_row and not (r.min_row == r.max_row == band_row)
        ),
        key=str,
    )
    geometry_checks = len(columns) * (len(data_rows) + 1) * max(1, len(unsupported_merges))
    if geometry_checks > limits.max_worksheet_cells:
        raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", limits, sheet.title)
    for region in unsupported_merges:
        extracted.unsupported_region(f"{sheet.title}!{region}", "merge outside the scope band")
    contexts = _map_headers(
        sheet,
        band_row,
        columns,
        profile,
        unsupported_merges,
        extracted,
        caches,
        markers,
    )
    if not data_rows:
        extracted.mandatory_found = False
        extracted.messages.append(f"{sheet.title}: missing data rows beneath the headers")
    hidden_band = any(r in markers.hidden_rows for r in (band_row, header_row))
    hidden_table = hidden_band or sheet.sheet_state != "visible"
    if hidden_table:
        extracted.unsupported_region(sheet.title, "sheet or header band is hidden")

    # The declared preamble may bind the native order revision to this sheet.
    for cell in sheet._cells.values():
        if (
            cell.row <= profile.preamble_rows
            and cell.value is not None
            and (
                cell.row in markers.hidden_rows
                or cell.column in markers.hidden_columns
                or _requires_format_review(cell, markers)
            )
        ):
            extracted.unsupported_region(f"{sheet.title}!{cell.coordinate}", "obscured preamble")
            hidden_table = True

    for row in data_rows:
        observations = {}
        hidden_row = row in markers.hidden_rows
        if hidden_row:
            extracted.unsupported_region(f"{sheet.title}!{row}:{row}", "hidden data row")
        for col, context in contexts.items():
            cell = sheet.cell(row, col)
            metadata = dict(context, row_hidden=hidden_row, data_type=cell.data_type)
            flag = profile.blank_inapplicable_if_false.get(context["statement_scope"], {}).get(
                context["header"]
            )
            if emit_values and flag:
                metadata["blank_inapplicable_if_false"] = flag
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
            if _requires_format_review(cell, markers):
                review = markers.marked.get((row, col), "effective text requires formatting review")
                metadata["format_review"] = review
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
    extracted.blocks.extend(trailing_blocks)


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
    with _decode_errors(limits):
        markers, owners = _order_sheets(data, limits)
        with closing(
            load_workbook(BytesIO(data), data_only=False, keep_links=False, rich_text=True)
        ) as book:
            for name in book.sheetnames:
                if name != profile.sheet:
                    extracted.unsupported_region(name, "no sheet mapping in this layout")
            if profile.sheet in {sheet.title for sheet in book.worksheets}:
                sheet = book[profile.sheet]
                _restore_link_blanks(sheet, data)
                _extract_sheet(
                    sheet,
                    source,
                    profile,
                    extracted,
                    data,
                    limits,
                    markers[sheet.title],
                    owners[sheet.title],
                )
            else:
                extracted.unsupported_region(profile.sheet, "required worksheet missing")

    result = extracted.result(source, limits)
    if previous_results:
        imports = (*previous_results, result)
        validate_source_ids(
            [item.document for item in imports],
            [block for item in imports for block in item.source_blocks],
            [assertion for item in imports for assertion in item.assertions],
        )
    return result
