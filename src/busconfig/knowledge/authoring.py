"""Read native visibility alongside the guarded, read-only authoring value stream."""

from bisect import bisect_left
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO

from openpyxl.reader.excel import ExcelReader
from openpyxl.utils import coordinate_to_tuple, get_column_letter
from openpyxl.worksheet._reader import WorkSheetParser
from openpyxl.worksheet.cell_range import CellRange

from busconfig.domain.contracts import ArchiveLimits, SourceDocument
from busconfig.ingest.file_guard import ArchiveGuardError, read_guarded_archive
from busconfig.ingest.xlsx_native import (
    _CONDITIONS,
    _NS,
    _STRUCK,
    NativeMarkers,
    SheetStyles,
    _dimension,
    _enabled,
    _hidden_zero,
    _sheet_items,
)
from busconfig.ingest.xlsx_parser import _complete_date, _decode_errors, check_worksheet_work
from busconfig.ingest.xlsx_styles import COLOR, FORMAT, ConditionalStyle
from busconfig.ingest.xlsx_tables import TABLE_REVIEW


@dataclass
class AuthoringBook(NativeMarkers):
    document_id: str

    def _dimension_marker(self, ref):
        # Hidden dimensions, strikes and invalid references still block.
        # Contrast and number formats need a field that uses the default.
        marker = self._style(ref)
        return None if marker in {COLOR, FORMAT} else marker

    def _conditional_ranges(self, item, width, regions, problems, styles):
        try:
            for left, top, right, bottom, address, marker in self.conditional_ranges(item):
                if left <= width:
                    if len(regions) + len(styles.ranges) >= self.limits.max_worksheet_cells:
                        raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", self.limits)
                    if isinstance(marker, ConditionalStyle):
                        styles.ranges.append(
                            (left, top, min(width, right), bottom, address, marker)
                        )
                    else:
                        regions.append((top, bottom, address, marker))
        except ArchiveGuardError:
            raise
        except ValueError:
            problems[1] = ("", "invalid conditional range")

    def read_sheet(self, sheet, width):
        """Check native coordinates and visibility before accepting decoded values."""
        if sheet.sheet_state != "visible":
            return [], {1: (sheet.title, "hidden worksheet")}
        rows, links = [], set()
        tables = self.tables[sheet.title]
        regions = [
            (area.min_row, area.max_row, address, TABLE_REVIEW)
            for area, address in tables.regions
            if area.min_col <= width
        ]
        styles = SheetStyles(self)
        problems = {}
        seen = set()
        zero_width = False
        explicit_widths = set()
        number = 0
        with _decode_errors(self.limits, sheet._worksheet_path), sheet._get_source() as stream:
            # Use the same scalar decoder as read_only. Its row iterator silently
            # drops repeated coordinates, and its extension reader discards x14.
            parser = WorkSheetParser(
                stream,
                sheet._shared_strings,
                epoch=self.workbook.epoch,
                date_formats=self.workbook._date_formats,
                timedelta_formats=self.workbook._timedelta_formats,
            )
            for item, hide_zeros in _sheet_items(
                stream,
                tables,
                "sheetFormatPr",
                "col",
                "row",
                "mergeCell",
                "hyperlink",
                *_CONDITIONS,
            ):
                if item.tag == _NS + "sheetFormatPr":
                    default_width = _dimension(item.get("defaultColWidth", 1))
                    default_height = _dimension(item.get("defaultRowHeight", 1))
                    zero_width = default_width == 0
                    if default_width is None or default_height is None:
                        problems[1] = ("", "invalid default width or height")
                    elif _enabled(item.get("zeroHeight", "0")) or default_height == 0:
                        problems[1] = ("", "hidden rows by default")
                elif item.tag == _NS + "col":
                    start, end = int(item.get("min")), int(item.get("max"))
                    if start > width:
                        continue
                    address = f"{get_column_letter(start)}:{get_column_letter(end)}"
                    styles.column(range(start, min(width, end) + 1), item.get("style"))
                    size = _dimension(item.get("width", 1))
                    if size is None:
                        problems[1] = (address, "invalid column width")
                    elif _enabled(item.get("hidden", "0")) or size == 0:
                        problems[1] = (address, "hidden column")
                    elif marker := self._dimension_marker(item.get("style")):
                        problems[1] = (address, f"column {marker}")
                    if size and "width" in item.attrib:
                        explicit_widths.update(range(start, min(width, end) + 1))
                elif item.tag == _NS + "mergeCell":
                    # A read-only value stream can expose subordinate values
                    # discarded by the editable reader. Mark every active row
                    # intersecting a merge without expanding the rectangle.
                    address = item.get("ref")
                    if not address:
                        problems.setdefault(1, ("", "invalid merge"))
                        continue
                    region = CellRange(address)
                    if region.min_col <= width and region.bounds[:2] != region.bounds[2:]:
                        if len(regions) + len(styles.ranges) >= self.limits.max_worksheet_cells:
                            raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", self.limits)
                        regions.append((region.min_row, region.max_row, address, "merged cells"))
                elif item.tag == _NS + "hyperlink":
                    # The archive preflight has charged every position. Never
                    # inspect a link target to determine the content of a cell.
                    address = item.get("ref")
                    if not address:
                        problems.setdefault(1, ("", "invalid hyperlink range"))
                    else:
                        links.update(CellRange(address).cells)
                elif item.tag in _CONDITIONS:
                    self._conditional_ranges(item, width, regions, problems, styles)
                else:
                    previous = number
                    number = int(item.get("r", previous + 1))
                    if number in seen:
                        problems[number] = (f"{number}:{number}", "duplicate row")
                    elif number <= previous:
                        problems[number] = (f"{number}:{number}", "invalid row order")
                    seen.add(number)
                    values, unsafe, marker = self._row(
                        item, number, parser, problems, hide_zeros, styles
                    )
                    if number == 1 or unsafe or any(v is not None for v in values.values()):
                        rows.append((number, values, unsafe))
                        if marker:
                            problems.setdefault(number, marker)
        for (r, c), reason in styles.linked(links):
            problems.setdefault(r, (f"{get_column_letter(c)}{r}", reason))
        for (r, _), address, reason in styles.obscured():
            problems.setdefault(r, (address, f"conditional {reason}"))
        if zero_width:
            for index in range(1, width + 1):
                if index not in explicit_widths:
                    column = get_column_letter(index)
                    problems.setdefault(1, (f"{column}:{column}", "hidden column by default"))
                    break
        return rows, self.visibility(sheet, rows, regions, problems)

    @staticmethod
    def visibility(sheet, rows, regions, problems):
        """Assign a native target to each affected row. Row 1 blocks the whole table."""
        # Cell-specific displays were checked on the original populated cells.
        # Sweep the remaining row-wide markers once, even for overlapping ranges.
        ordered = sorted({number for number, _, _ in rows} | {1})
        offset = 0
        for top, bottom, address, reason in sorted(regions):
            offset = bisect_left(ordered, top, lo=offset)
            while offset < len(ordered) and ordered[offset] <= bottom:
                problems.setdefault(ordered[offset], (address, reason))
                offset += 1
        return {
            n: (f"{sheet.title}!{address}" if address else sheet.title, reason)
            for n, (address, reason) in problems.items()
        }

    def _row(self, row, number, parser, problems, hide_zeros, styles):
        styles.row(number, row)
        row_marker = None
        height = _dimension(row.get("ht", 1))
        if height is None:
            row_marker = (f"{number}:{number}", "invalid row height")
        elif _enabled(row.get("hidden", "0")) or height == 0:
            row_marker = (f"{number}:{number}", "hidden row")
        elif style := self._dimension_marker(row.get("s")):
            row_marker = (f"{number}:{number}", f"row {style}")
        column = 0
        values = {}
        marker = None
        unsafe_address = None
        for cell in row.iterchildren(_NS + "c"):
            ref = cell.get("r")
            actual, column = coordinate_to_tuple(ref) if ref else (number, column + 1)
            address = f"{get_column_letter(column)}{actual}"
            if actual != number:
                problem = (address, f"cell outside row {number}")
                problems.setdefault(number, problem)
                problems.setdefault(actual, problem)
                continue
            if column in values:
                problems.setdefault(number, (address, "duplicate cell"))
                continue
            values[column] = None
            if style := self._style(cell.get("s")):
                marker = (address, f"cell {style}")
            if hidden := _hidden_zero(cell, hide_zeros):
                marker = (address, hidden)
            if reason := self._value_marker(cell, len(parser.shared_strings)):
                if reason != _STRUCK:
                    problems.setdefault(number, (address, reason))
                    continue
                # Retain obscured values for duplicate detection in blocked drafts.
                marker = (address, reason)
            if cell.find(_NS + "f") is not None:
                unsafe_address = unsafe_address or address
                continue
            if cell.get("t") == "d" and (raw := cell.findtext(_NS + "v")):
                if not _complete_date(raw):
                    problems.setdefault(number, (address, "invalid native date"))
                    continue
            try:
                scalar = parser.parse_cell(cell)
            except (TypeError, ValueError, OverflowError):
                problems.setdefault(number, (address, "invalid cell value or style"))
                continue
            if scalar["data_type"] in {"f", "e"}:
                unsafe_address = unsafe_address or address
            values[column] = scalar["value"]
            if scalar["value"] is not None and (reason := styles.cell(number, column, cell)):
                marker = (address, reason)
        if number == 1 and unsafe_address:
            problems.setdefault(1, (unsafe_address, "formula or error in header"))
        # Inherited formatting can surface again on each cell. Keep the
        # native dimension locator when the entire row needs review.
        return values, bool(unsafe_address), row_marker or marker


@contextmanager
def authoring_book(source: SourceDocument):
    """Inspect only the same digest-verified bytes, under the existing dense worksheet budget."""
    limits = ArchiveLimits()
    data = read_guarded_archive(source, limits)
    check_worksheet_work(data, limits, dense_rows=True)
    reader = ExcelReader(BytesIO(data), read_only=True, data_only=False, keep_links=False)
    with reader.archive:
        with _decode_errors(limits):
            reader.read()
            book = AuthoringBook.from_reader(reader, limits, document_id=source.document_id)
        yield book
