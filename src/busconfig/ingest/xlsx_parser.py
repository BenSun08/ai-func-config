"""Extract structure and typed source assertions from profiled native worksheets."""

import math
import re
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
from openpyxl.reader.excel import ExcelReader
from openpyxl.utils import coordinate_to_tuple, get_column_letter
from openpyxl.utils.datetime import ISO_DURATION, ISO_REGEX
from openpyxl.worksheet.cell_range import CellRange
from openpyxl.worksheet.formula import ArrayFormula, DataTableFormula
from openpyxl.xml.constants import MAX_COLUMN, SHEET_MAIN_NS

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
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.ingest.file_guard import ArchiveGuardError, read_guarded_archive
from busconfig.ingest.xlsx_formulas import FormulaCells
from busconfig.ingest.xlsx_native import OrderMarkers
from busconfig.ingest.xlsx_parts import worksheet_parts
from busconfig.ingest.xlsx_tables import TABLE_REVIEW

_STRUCTURE_VERSION = "xlsx-structure-v1"
PARSER_VERSION = "xlsx-values-v2"
# Version admission and evidence checks independently of the scalar reader.
PACKAGE_VERSION = "xlsx-package-v27"

_NS = f"{{{SHEET_MAIN_NS}}}"
_RANGE_GROUPS = {_NS + "mergeCells": _NS + "mergeCell", _NS + "hyperlinks": _NS + "hyperlink"}
_RANGE_MEMBERS = frozenset(_RANGE_GROUPS.values())
_WORK_RANGES = _RANGE_MEMBERS | {_NS + "f"}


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


@contextmanager
def _decode_errors(limits, member=None):
    try:
        yield
    except ArchiveGuardError:
        raise
    except (
        BadZipFile,
        AttributeError,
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
            markers = OrderMarkers.from_reader(reader, limits, formula_owners=owners)
            sheets = {}
            for sheet in reader.wb.worksheets:
                if sheet.title in sheets:
                    raise ValueError("duplicate sheet")
                sheets[sheet.title] = markers.inspect(sheet, require_visible=require_visible)
            return sheets, owners


def check_stored_workbook(
    data: bytes,
    limits: ArchiveLimits,
    *,
    require_visible: bool = True,
    profile: LayoutProfile | None = None,
) -> None:
    """Recheck digest-verified, archive-guarded order bytes under the current package policy.

    Only a reviewable draft may retain obscured evidence. No caller may accept
    competing native coordinates or values, including an already stored workbook.
    """
    markers, owners = _order_sheets(data, limits, dense_rows=True, require_visible=require_visible)
    if not require_visible or profile is None:
        return
    # Older receipts could include a second scope after a linked blank.
    # A new signature must pass today's boundary check on the original,
    # even when the recorded report considered it complete.
    with (
        _decode_errors(limits),
        closing(load_workbook(BytesIO(data), keep_links=False, rich_text=True)) as book,
    ):
        sheet = book[profile.sheet]
        _restore_link_blanks(sheet, markers[sheet.title])
        rows = _source_rows(sheet, profile, owners[sheet.title])
        if rows:
            caches = _formula_caches(sheet, data, rows, owners[sheet.title], markers[sheet.title])
            _, trailing = _table_rows(sheet, rows, min(rows) + 1, profile, caches)
            if trailing:
                raise ValueError("unexpected scope band")


def check_worksheet_work(
    data: bytes, limits: ArchiveLimits, *, dense_rows=False, order=False
) -> None:
    """Bound native decoding and sparse-grid work before loading any worksheet."""
    with _decode_errors(limits):
        _preflight(data, limits, dense_rows=dense_rows, order=order)


def _complete_date(raw):
    # openpyxl accepts a prefix and an optional separator even with no time.
    if not raw.isascii():
        return False
    if match := ISO_REGEX.fullmatch(raw):
        return bool(match["date"] and match["time"]) == ("T" in raw)
    return ISO_DURATION.fullmatch(raw) is not None


def _check_range_owner(item, groups):
    # The editable reader keeps only the last collection, matches its children
    # by local name and can replace a ref attribute with a nested element.
    parent = item.getparent()
    if parent is None:
        return
    if item.tag in _RANGE_GROUPS:
        if item.tag in groups or parent.getparent() is not None:
            raise ValueError("ambiguous worksheet range collection")
        groups[item.tag] = set()
    elif item.tag in _RANGE_MEMBERS or parent.tag in _RANGE_GROUPS:
        if _RANGE_GROUPS.get(parent.tag) != item.tag or not item.get("ref"):
            raise ValueError("invalid worksheet range member")
    elif parent.tag in _RANGE_MEMBERS:
        raise ValueError("nested worksheet range property")


def _preflight(data, limits, *, dense_rows, order):
    owners = {}
    reader = ExcelReader(BytesIO(data), read_only=True, keep_links=False)
    with reader.archive as archive:
        work = 0
        for sheet, target in worksheet_parts(reader, limits):
            formulas = FormulaCells()
            rows = set()
            columns = set()
            link_bounds = None
            groups = {}
            row_index = column_index = last_row = 0
            grid_seen = False
            with _decode_errors(limits, target), archive.open(target) as stream:
                elements = etree.iterparse(
                    stream, events=("start", "end"), resolve_entities=False, no_network=True
                )
                for event, item in elements:
                    tag = item.tag
                    if event == "start":
                        if item.getparent() is None and tag != _NS + "worksheet":
                            raise ArchiveGuardError("INVALID_XLSX", limits, target)
                        if order:
                            _check_range_owner(item, groups)
                        if tag == _NS + "sheetData":
                            # The scalar reader can concatenate rows from two independent
                            # grids. A source coordinate must belong to exactly one grid.
                            if grid_seen or item.getparent().getparent() is not None:
                                raise ArchiveGuardError("INVALID_XLSX", limits, target)
                            grid_seen = True
                        if tag == _NS + "row":
                            if item.getparent().tag != _NS + "sheetData":
                                raise ArchiveGuardError("INVALID_XLSX", limits, target)
                            row_index = int(item.get("r", row_index + 1))
                            if order and not 1 <= row_index <= 1048576:
                                raise ArchiveGuardError("INVALID_XLSX", limits, target)
                            last_row = max(last_row, row_index)
                            column_index = 0
                            work += 1
                        continue
                    if order and tag == _NS + "mergeCells" and "count" in item.attrib:
                        count = item.get("count")
                        if (
                            not count.isascii()
                            or not count.isdecimal()
                            or int(count) != len(groups[tag])
                        ):
                            raise ValueError("inconsistent merged range count")
                    elif tag == _NS + "col":
                        start, end = int(item.get("min", "0")), int(item.get("max", "0"))
                        if not 1 <= start <= end <= MAX_COLUMN:
                            raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", limits, target)
                        work += end - start + 1
                    elif tag == _NS + "c":
                        work += 1
                        if ref := item.get("r"):
                            row, column_index = coordinate_to_tuple(ref)
                        else:
                            row, column_index = row_index, column_index + 1
                        if order and (
                            item.getparent().tag != _NS + "row"
                            or row != row_index
                            or not 1 <= column_index <= MAX_COLUMN
                        ):
                            raise ArchiveGuardError("INVALID_XLSX", limits, target)
                        rows.add(row)
                        columns.add(column_index)
                        if order:
                            if item.get("t") == "d" and (raw := item.findtext(_NS + "v")):
                                if not _complete_date(raw):
                                    raise ArchiveGuardError("INVALID_XLSX", limits, target)
                            formulas.inspect(item, row, column_index)
                    elif tag in _WORK_RANGES and (ref := item.get("ref")):
                        bounds = CellRange(ref)
                        if order and tag in _RANGE_MEMBERS:
                            references = groups[item.getparent().tag]
                            if "!" in ref or bounds.bounds in references:
                                raise ValueError("nonlocal or duplicate worksheet range")
                            references.add(bounds.bounds)
                        # CellRange accepts columns through ZZZ, beyond Excel's XFD.
                        if order and bounds.max_col > MAX_COLUMN:
                            raise ArchiveGuardError("INVALID_XLSX", limits, target)
                        work += (bounds.max_row - bounds.min_row + 1) * (
                            bounds.max_col - bounds.min_col + 1
                        )
                        if tag == _NS + "hyperlink":
                            if link_bounds is None:
                                link_bounds = bounds
                            else:
                                link_bounds = link_bounds.union(bounds)
                    if work > limits.max_worksheet_cells:
                        raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", limits, target)
                    # Retain formula and scalar payloads through the enclosing cell's end event.
                    if order and item.getparent() is not None and item.getparent().tag == _NS + "c":
                        continue
                    item.clear()
                    while item.getprevious() is not None:
                        del item.getparent()[0]
                if not grid_seen:
                    raise ArchiveGuardError("INVALID_XLSX", limits, target)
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

    def formula_review(self, block: SourceBlock, *, heading: str | None = None) -> None:
        address = f"{block.locator.sheet}!{block.locator.cells[0]}"
        if block.formatting["cached_value"] is None:
            code, reason = "FORMULA_CACHE_MISSING", "no stored formula result"
        else:
            code, reason = "FORMULA_CACHE_UNVERIFIED", "stored formula result requires review"
        if heading:
            # These positions have no assertion. Carry the typed, unverified
            # result with its source through import review and draft export.
            owner = block.formatting["formula_cell"]
            kind = block.formatting["cached_data_type"]
            value = canonical_json(block.formatting["cached_value"]).decode()
            reason += f" ({heading}, formula at {owner}, stored {kind} {value})"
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


def _source_rows(sheet, profile, owners):
    # iter_rows() materializes the bounding rectangle, including distant, unauthored cells.
    # Index the native cells once before requesting blank cells in profiled rows.
    rows = defaultdict(set)
    for cell in sheet._cells.values():
        if cell.row > profile.preamble_rows and (cell.value is not None or cell.hyperlink):
            rows[cell.row].add(cell.column)
    # Match the bounded native grid, including unlinked outputs with no
    # cached value. Ordinary styled blanks still do not define fields.
    for row, column in owners:
        if row > profile.preamble_rows:
            rows[row].add(column)
    return rows


def _boundary_label(text):
    # A line break may split a word or fall beside the underscore in a
    # scope name. Ignore spacing only for whole-cell boundary detection.
    # This key must never authorize a scope, a header or a field value.
    return "".join(text.split()).casefold()


@dataclass(frozen=True)
class _BoundaryValue:
    # A custom field name may itself start with an annotated scope.
    # Keep the complete label for detecting repeated field headings.
    label: str
    is_caption: bool


def _starts_with_scope(text, scopes):
    """Treat a complete leading token as a caption only for boundary detection."""
    if "_" not in text:
        return False
    # A line break can split the token. Punctuation ends it, but a
    # letter, digit or underscore still belongs to the same word.
    leading = re.split(r"[^\w\s]", text, maxsplit=1)[0]
    prefix = ""
    for word in leading.split():
        prefix += word.casefold()
        if prefix in scopes:
            return True
        if not any(scope.startswith(prefix) for scope in scopes):
            break
    return False


def _boundary_values(sheet, row, columns, caches, scopes):
    # A cache can warn of a second table, but cannot attest continuity
    # or contradict a caption. Keep its type and value in the evidence.
    literals = []
    hints = []
    for column in columns:
        cell = sheet.cell(row, column)
        cache = caches.get(cell.coordinate)
        text = cache["cached_value"] if cache else _raw_text(cell)
        if isinstance(text, str):
            label = _boundary_label(text)
            if label not in ("", "/"):
                value = _BoundaryValue(label, _starts_with_scope(text, scopes))
                (hints if cache else literals).append(value)
    return literals, hints


def _table_rows(sheet, rows, header_row, profile, caches):
    """Stop at a second scope band. The profile describes exactly one table."""
    data_rows = sorted(row for row in rows if row > header_row)
    scopes = {_boundary_label(s) for s in get_args(StatementScope)}
    labels = {
        _boundary_label(name) for names in profile.required_headers.values() for name in names
    }
    # Grid positions retain evidence. Only authored content can join
    # adjacent records or disprove a row of scope or header labels.
    content_rows = {header_row}
    pending_caption = None
    for index, row in enumerate(data_rows):
        values, hints = _boundary_values(sheet, row, rows[row], caches, scopes)
        if values:
            content_rows.add(row)
        scope_count = sum(value.is_caption for value in values + hints)
        # A scope word can be an ordinary one-column note. A subsequent
        # multi-column record makes its scope uncertain even when the caption
        # has an annotation or the new headings differ from the first table.
        if pending_caption is not None and len(values) + len(hints) > 1:
            return data_rows[:pending_caption], data_rows[pending_caption:]
        if pending_caption is None and scope_count:
            pending_caption = index
        separate_band = all(value.is_caption for value in values) and (
            row - 1 not in content_rows or scope_count > 1
        )
        known_header = False
        if scope_count and not separate_band and row + 1 in rows:
            next_values, next_hints = _boundary_values(
                sheet, row + 1, rows[row + 1], caches, scopes
            )
            known_header = any(value.label in labels for value in next_values + next_hints)
        repeated_headers = all(value.label in labels for value in values) and (
            bool(values) or any(value.label in labels for value in hints)
        )
        if repeated_headers or (scope_count and (separate_band or known_header)):
            start_index = index
            if repeated_headers and index > 0 and data_rows[index - 1] == row - 1:
                preceding = data_rows[index - 1]
                if preceding - 1 not in content_rows:
                    start_index -= 1
            if pending_caption is not None:
                start_index = min(start_index, pending_caption)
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
    # These positions share a real caption, but have no business field
    # of their own. Identify the obscured member and block only its group.
    obscured = set()
    for col, anchor in sorted(markers.scope_extensions.items()):
        reason = (
            "hidden scope column" if col in hidden_columns else markers.marked.get((band_row, col))
        )
        if reason:
            extracted.unsupported_region(
                f"{sheet.title}!{get_column_letter(col)}{band_row}", reason
            )
            obscured.add(anchor)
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
        # Record a marked follower even when the column is also hidden.
        # Its own cell, the header and the caption have distinct locations.
        follower_reason = None
        if col != scope.column:
            follower_reason = markers.marked.get((band_row, col))
            if follower_reason:
                extracted.unsupported_region(
                    f"{sheet.title}!{get_column_letter(col)}{band_row}", follower_reason
                )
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
        if follower_reason or scope.column in obscured:
            continue
        if scope.data_type == header.data_type == "s" and not (
            _requires_format_review(scope, markers) or _requires_format_review(header, markers)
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


def _cell_block(
    cell, source, caches, extracted, markers, *, context=None, unresolved=True, heading=None
):
    """Keep native evidence even when no field can own a position."""
    metadata = dict(context) if context is not None else {"statement_scope": None}
    metadata.update(data_type=cell.data_type, row_hidden=cell.row in markers.hidden_rows)
    if cell.column in markers.hidden_columns:
        metadata["column_hidden"] = True
    if isinstance(cell.value, (ArrayFormula, DataTableFormula)):
        metadata["formula_attributes"] = dict(cell.value)
    if cell.hyperlink:
        metadata["hyperlink"] = cell.hyperlink.target or cell.hyperlink.location

    emit_values = source.parser_version == PARSER_VERSION
    report_cache = emit_values and cell.coordinate in caches
    review = {"f": "formula requires value review", "e": "spreadsheet error"}.get(cell.data_type)
    if cell.coordinate in caches:
        if report_cache:
            metadata.update(caches[cell.coordinate])
        review = "formula requires value review"
    elif emit_values and not _native_scalar(cell.value):
        review = "native value requires type review"
    if _requires_format_review(cell, markers):
        review = markers.marked.get(
            (cell.row, cell.column), "effective text requires formatting review"
        )
        metadata["format_review"] = review
    if review and not report_cache:
        extracted.unsupported_region(f"{cell.parent.title}!{cell.coordinate}", review)
    block = _data_block(cell, source, metadata, unresolved or bool(review))
    if report_cache:
        extracted.formula_review(block, heading=heading)
    return block


def _restore_link_blanks(sheet, markers, *, data_only=False):
    # Match the effective addresses before accepting anything the editable
    # reader filled in. A single link may redirect to a distant merge anchor.
    linked = {position for position, cell in sheet._cells.items() if cell.hyperlink}
    if linked != markers.linked:
        raise ValueError("hyperlink positions changed during decoding")
    for position in linked:
        if position in markers.blank_links or (data_only and position in markers.uncached_links):
            cell = sheet.cell(*position)
            cell.value = None
            if data_only:
                # Assigning None also resets the type to numeric in openpyxl.
                cell.data_type = markers.uncached_links.get(position, "n")


def _formula_caches(sheet, data, rows, owners, markers):
    """Pair each validated formula output with the cached view of the same bytes."""
    if not owners:
        return {}
    caches = {}
    with closing(load_workbook(BytesIO(data), data_only=True, keep_links=False)) as saved:
        cached_sheet = saved[sheet.title]
        _restore_link_blanks(cached_sheet, markers, data_only=True)
        for (row, column), owner in owners.items():
            if row not in rows or column not in rows[row]:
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
    for address in markers.table_regions:
        extracted.unsupported_region(f"{sheet.title}!{address}", TABLE_REVIEW)
    rows = _source_rows(sheet, profile, owners)
    if not rows:
        extracted.unsupported_region(sheet.title, "missing scope band and field headers")
        return
    band_row = min(rows)
    header_row = band_row + 1
    caches = _formula_caches(sheet, data, rows, owners, markers)
    data_rows, unresolved_rows = _table_rows(sheet, rows, header_row, profile, caches)
    if unresolved_rows:
        remainder = set.union(*(rows[r] for r in unresolved_rows))
        start = sheet.cell(unresolved_rows[0], min(remainder)).coordinate
        end = sheet.cell(unresolved_rows[-1], max(remainder)).coordinate
        extracted.unsupported_region(f"{sheet.title}!{start}:{end}", "unexpected scope band")
    band_columns = rows[band_row].difference(markers.scope_extensions)
    columns = sorted(set.union(band_columns, rows[header_row], *(rows[r] for r in data_rows)))
    if len(data_rows) * len(columns) > limits.max_worksheet_cells:
        raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", limits, sheet.title)
    emit_values = source.parser_version == PARSER_VERSION
    # Structural reports omit cache metadata and value assertions.
    # Both readers must withhold every owned cell, including followers.
    if caches and emit_values:
        # Include each owned scope and header position exactly once, even
        # when there is no data beneath it or the column cannot be mapped.
        for row, heading in ((band_row, "scope"), (header_row, "header")):
            for column in sorted(rows[row]):
                cell = sheet.cell(row, column)
                if cell.coordinate in caches:
                    extracted.blocks.append(
                        _cell_block(cell, source, caches, extracted, markers, heading=heading)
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
            and (cell.value is not None or (cell.row == 1 and cell.column in markers.title_cells))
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
            metadata = dict(context)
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
            block = _cell_block(
                cell, source, caches, extracted, markers, context=metadata, unresolved=unresolved
            )
            extracted.blocks.append(block)
            if emit_values and not unresolved:
                observations[(context["statement_scope"], context["header"])] = (block, cell.value)
            if block.effective_status == "CURRENT":
                extracted.supported.append(f"{sheet.title}!{cell.coordinate}")
        if observations:
            extracted.assertions.extend(
                _assert_row(source, sheet.title, row, observations, profile)
            )
    for row in unresolved_rows:
        if row in markers.hidden_rows:
            extracted.unsupported_region(f"{sheet.title}!{row}:{row}", "hidden data row")
        for column in sorted(rows[row]):
            cell = sheet.cell(row, column)
            extracted.blocks.append(_cell_block(cell, source, caches, extracted, markers))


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
                _restore_link_blanks(sheet, markers[sheet.title])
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
