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
    _CONDITIONAL_TEXT,
    _CONDITIONS,
    _NS,
    _STRUCK,
    _TEXT_TYPES,
    NativeMarkers,
    SheetColors,
    _dimension,
    _enabled,
    _hidden_zero,
    _sheet_items,
)
from busconfig.ingest.xlsx_parser import _complete_date, check_worksheet_work
from busconfig.ingest.xlsx_styles import COLOR, TEXT_FORMAT, PartialColor


@dataclass
class AuthoringBook(NativeMarkers):
    document_id: str

    def _conditional_ranges(self, item, width, regions, problems, colors):
        try:
            for left, top, right, bottom, address, marker in self.conditional_ranges(item):
                if left <= width:
                    if len(regions) + len(colors.ranges) >= self.limits.max_worksheet_cells:
                        raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", self.limits)
                    if isinstance(marker, PartialColor):
                        colors.ranges.append(
                            (left, top, min(width, right), bottom, address, marker)
                        )
                    else:
                        regions.append((top, bottom, address, marker, left, min(width, right)))
        except ArchiveGuardError:
            raise
        except ValueError:
            problems[1] = ("", "invalid conditional range")

    def read_sheet(self, sheet, width):
        """Check native coordinates and visibility before accepting decoded values."""
        if sheet.sheet_state != "visible":
            return [], {1: (sheet.title, "hidden worksheet")}
        rows, regions = [], []
        colors = SheetColors(self)
        problems = {}
        seen = set()
        zero_width = False
        explicit_widths = set()
        mixed_columns = set()
        number = 0
        with sheet._get_source() as stream:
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
                stream, "sheetFormatPr", "col", "row", "mergeCell", *_CONDITIONS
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
                    colors.column(range(start, min(width, end) + 1), item.get("style"))
                    size = _dimension(item.get("width", 1))
                    if size is None:
                        problems[1] = (address, "invalid column width")
                    elif _enabled(item.get("hidden", "0")) or size == 0:
                        problems[1] = (address, "hidden column")
                    elif marker := self._style(item.get("style")):
                        if marker == TEXT_FORMAT:
                            mixed_columns.update(range(start, min(width, end) + 1))
                        else:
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
                        if len(regions) + len(colors.ranges) >= self.limits.max_worksheet_cells:
                            raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", self.limits)
                        regions.append((region.min_row, region.max_row, address, "merged cells"))
                elif item.tag in _CONDITIONS:
                    self._conditional_ranges(item, width, regions, problems, colors)
                else:
                    previous = number
                    number = int(item.get("r", previous + 1))
                    if number in seen:
                        problems[number] = (f"{number}:{number}", "duplicate row")
                    elif number <= previous:
                        problems[number] = (f"{number}:{number}", "invalid row order")
                    seen.add(number)
                    values, unsafe, marker = self._row(
                        item, number, parser, problems, hide_zeros, mixed_columns, colors
                    )
                    if number == 1 or unsafe or any(v is not None for v in values.values()):
                        rows.append((number, values, unsafe))
                        if marker:
                            problems.setdefault(number, marker)
        for (r, _), address in colors.obscured():
            problems.setdefault(r, (address, f"conditional {COLOR}"))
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
        # Sweep active rows once. For mixed date formats only, sweep the text
        # cells in each targeted authoring column, never a full worksheet range.
        targets = {None: sorted({number for number, _, _ in rows} | {1})}
        offsets = {}
        for top, bottom, address, reason, *columns in sorted(regions):
            if reason == _CONDITIONAL_TEXT:
                left, right = columns
                affected = range(left, right + 1)
            else:
                affected = (None,)
            for col in affected:
                if col not in targets:
                    targets[col] = sorted(
                        n for n, values, _ in rows if isinstance(values.get(col), str)
                    )
                ordered = targets[col]
                offset = bisect_left(ordered, top, lo=offsets.get(col, 0))
                while offset < len(ordered) and ordered[offset] <= bottom:
                    problems.setdefault(ordered[offset], (address, reason))
                    offset += 1
                offsets[col] = offset
        return {
            n: (f"{sheet.title}!{address}" if address else sheet.title, reason)
            for n, (address, reason) in problems.items()
        }

    def _row(self, row, number, parser, problems, hide_zeros, mixed_columns, colors):
        marker = None
        mixed_row = False
        height = _dimension(row.get("ht", 1))
        if height is None:
            marker = (f"{number}:{number}", "invalid row height")
        elif _enabled(row.get("hidden", "0")) or height == 0:
            marker = (f"{number}:{number}", "hidden row")
        elif style := self._style(row.get("s")):
            if style == TEXT_FORMAT:
                mixed_row = True
            else:
                marker = (f"{number}:{number}", f"row {style}")
        column = 0
        values = {}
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
            kind = cell.get("t", "n")
            if style := self._style(cell.get("s", 0), kind):
                marker = (address, f"cell {style}")
            elif (
                "s" not in cell.attrib
                and kind in _TEXT_TYPES
                and (mixed_row or column in mixed_columns)
            ):
                marker = (address, f"inherited {TEXT_FORMAT}")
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
            if scalar["value"] is not None and colors.cell(number, column, row, cell):
                marker = (address, COLOR)
        if number == 1 and unsafe_address:
            problems.setdefault(1, (unsafe_address, "formula or error in header"))
        return values, bool(unsafe_address), marker


@contextmanager
def authoring_book(source: SourceDocument):
    """Inspect only the same digest-verified bytes, under the existing dense worksheet budget."""
    limits = ArchiveLimits()
    data = read_guarded_archive(source, limits)
    check_worksheet_work(data, limits, dense_rows=True)
    reader = ExcelReader(BytesIO(data), read_only=True, data_only=False, keep_links=False)
    with reader.archive:
        reader.read()
        yield AuthoringBook.from_reader(reader, limits, document_id=source.document_id)
