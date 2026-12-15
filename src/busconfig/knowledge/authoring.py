"""Read native visibility alongside the guarded, read-only authoring value stream."""

import re
from bisect import bisect_left
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO

from lxml import etree
from openpyxl import Workbook
from openpyxl.reader.excel import ExcelReader
from openpyxl.utils import coordinate_to_tuple, get_column_letter, range_boundaries
from openpyxl.worksheet._reader import WorkSheetParser
from openpyxl.xml.constants import ARC_STYLE, SHARED_STRINGS, SHEET_MAIN_NS

from busconfig.domain.contracts import ArchiveLimits, SourceDocument
from busconfig.ingest.file_guard import ArchiveGuardError, read_guarded_archive
from busconfig.ingest.xlsx_parser import check_worksheet_work

_NS = f"{{{SHEET_MAIN_NS}}}"
_X14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
_XM = "{http://schemas.microsoft.com/office/excel/2006/main}"
_CONDITIONS = (_NS + "conditionalFormatting", _X14 + "conditionalFormatting")


def _elements(stream, *names):
    tags = tuple(name if name.startswith("{") else _NS + name for name in names)
    for _, item in etree.iterparse(stream, tag=tags, resolve_entities=False, no_network=True):
        yield item
        item.clear()
        while item.getprevious() is not None:
            del item.getparent()[0]


def _enabled(value):
    return value not in {"0", "false", "False"}


def _index(value, count):
    try:
        index = int(value)
    except (ValueError, TypeError):
        return None
    return index if 0 <= index < count else None


def _struck(text):
    return any(_enabled(mark.get("val")) for mark in text.iter(_NS + "strike"))


def _struck_strings(reader):
    # read_only flattens inline rich text even with rich_text=True. Inspect both
    # representations without changing how the original scalar is decoded.
    part = reader.package.find(SHARED_STRINGS)
    if part is None:
        return set()
    with reader.archive.open(part.PartName[1:]) as stream:
        return {i for i, text in enumerate(_elements(stream, "si")) if _struck(text)}


def _style_markers(reader):
    # A cell XF can reference a base style XF. Named style positions in openpyxl
    # need not correspond to native xfId indexes, so keep the original order.
    fonts = reader.wb._fonts

    def font_marker(index):
        if not 0 <= index < len(fonts):
            return "invalid font reference"
        return "strikethrough" if fonts[index].strike else None

    bases = []
    if ARC_STYLE in reader.valid_files:
        with reader.archive.open(ARC_STYLE) as stream:
            for xf in _elements(stream, "xf"):
                parent = xf.getparent()
                if parent is not None and parent.tag == _NS + "cellStyleXfs":
                    bases.append(font_marker(int(xf.get("fontId", 0))))
    markers = []
    for style in reader.wb._cell_styles:
        inherited = None
        if bases or style.xfId:
            if not 0 <= style.xfId < len(bases):
                inherited = "invalid base style reference"
            else:
                inherited = bases[style.xfId]
        markers.append(font_marker(style.fontId) or inherited)
    return tuple(markers)


@dataclass
class AuthoringBook:
    workbook: Workbook
    document_id: str
    style_markers: tuple[str | None, ...]
    struck_strings: set[int]
    limits: ArchiveLimits

    def _style(self, value):
        if value is None:
            return None
        index = _index(value, len(self.style_markers))
        if index is None:
            return "invalid style reference"
        return self.style_markers[index]

    def _conditional_marker(self, item):
        # Inspect native standard and Office 2010 rules without evaluating any predicate.
        styles = self.workbook._differential_styles.styles
        for rule in item.iterchildren(_NS + "cfRule", _X14 + "cfRule"):
            if _struck(rule):
                return "conditional strikethrough"
            if "dxfId" in rule.attrib:
                index = _index(rule.get("dxfId"), len(styles))
                if index is None:
                    return "invalid conditional style reference"
                font = styles[index].font
                if font and font.strike:
                    return "conditional strikethrough"
        return None

    def _conditional_ranges(self, item, width, regions, problems):
        marker = self._conditional_marker(item)
        if not marker:
            return
        refs = item.get("sqref") if item.tag == _CONDITIONS[0] else item.findtext(_XM + "sqref")
        if not refs or not refs.strip():
            problems[1] = ("", "invalid conditional range")
            return
        for match in re.finditer(r"\S+", refs):
            address = match.group()
            try:
                left, top, right, bottom = range_boundaries(address)
                if left is None and top is None:
                    raise ValueError
                if left is None:
                    left, right = 1, 16384
                if top is None:
                    top, bottom = 1, 1048576
                if not (1 <= left <= right <= 16384 and 1 <= top <= bottom <= 1048576):
                    raise ValueError
            except ValueError:
                problems[1] = ("", "invalid conditional range")
                return
            if left <= width:
                if len(regions) >= self.limits.max_worksheet_cells:
                    raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", self.limits)
                regions.append((top, bottom, address, marker))

    def read_sheet(self, sheet, width):
        """Check native coordinates and visibility before accepting decoded values."""
        if sheet.sheet_state != "visible":
            return [], {1: (sheet.title, "hidden worksheet")}
        rows, regions = [], []
        problems = {}
        seen = set()
        zero_width = False
        explicit_widths = set()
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
            for item in _elements(stream, "sheetFormatPr", "col", "row", *_CONDITIONS):
                if item.tag == _NS + "sheetFormatPr":
                    zero_width = float(item.get("defaultColWidth", 1)) == 0
                    if (
                        _enabled(item.get("zeroHeight", "0"))
                        or float(item.get("defaultRowHeight", 1)) == 0
                    ):
                        problems[1] = ("", "hidden rows by default")
                elif item.tag == _NS + "col":
                    start, end = int(item.get("min")), int(item.get("max"))
                    if start > width:
                        continue
                    address = f"{get_column_letter(start)}:{get_column_letter(end)}"
                    if _enabled(item.get("hidden", "0")) or float(item.get("width", 1)) == 0:
                        problems[1] = (address, "hidden column")
                    elif marker := self._style(item.get("style")):
                        problems[1] = (address, f"column {marker}")
                    if "width" in item.attrib:
                        explicit_widths.update(range(start, min(width, end) + 1))
                elif item.tag in _CONDITIONS:
                    self._conditional_ranges(item, width, regions, problems)
                else:
                    previous = number
                    number = int(item.get("r", previous + 1))
                    if number in seen:
                        problems[number] = (f"{number}:{number}", "duplicate row")
                    elif number <= previous:
                        problems[number] = (f"{number}:{number}", "invalid row order")
                    seen.add(number)
                    values, unsafe, marker = self._row(item, number, parser, problems)
                    if number == 1 or unsafe or any(v is not None for v in values.values()):
                        rows.append((number, values, unsafe))
                        if marker:
                            problems.setdefault(number, marker)
        if zero_width:
            for index in range(1, width + 1):
                if index not in explicit_widths:
                    column = get_column_letter(index)
                    problems[1] = (f"{column}:{column}", "hidden column by default")
                    break
        return rows, self.visibility(sheet, rows, regions, problems)

    @staticmethod
    def visibility(sheet, rows, regions, problems):
        """Assign a native target to each affected row. Row 1 blocks the whole table."""
        # Visit each active row at most once, even for overlapping full columns.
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

    def _row(self, row, number, parser, problems):
        marker = None
        if _enabled(row.get("hidden", "0")) or float(row.get("ht", 1)) == 0:
            marker = (f"{number}:{number}", "hidden row")
        elif style := self._style(row.get("s")):
            marker = (f"{number}:{number}", f"row {style}")
        column = 0
        values = {}
        unsafe = False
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
            if style := self._style(cell.get("s", 0)):
                marker = (address, f"cell {style}")
            payloads = cell.iterchildren(_NS + "v", _NS + "is")
            first = next(payloads, None)
            if next(payloads, None) is not None or (
                first is not None and (first.tag == _NS + "is") != (cell.get("t") == "inlineStr")
            ):
                problems.setdefault(number, (address, "ambiguous cell value"))
                continue
            if cell.get("t") == "s":
                index = _index(cell.findtext(_NS + "v"), len(parser.shared_strings))
                if index is None:
                    problems.setdefault(number, (address, "invalid shared string reference"))
                    continue
                if index in self.struck_strings:
                    marker = (address, "rich text strikethrough")
            elif _struck(cell):
                marker = (address, "rich text strikethrough")
            if cell.find(_NS + "f") is not None:
                unsafe = True
                continue
            try:
                scalar = parser.parse_cell(cell)
            except (TypeError, ValueError, OverflowError):
                problems.setdefault(number, (address, "invalid cell value or style"))
                continue
            unsafe |= scalar["data_type"] in {"f", "e"}
            values[column] = scalar["value"]
        return values, unsafe, marker


@contextmanager
def authoring_book(source: SourceDocument):
    """Inspect only the same digest-verified bytes, under the existing dense worksheet budget."""
    limits = ArchiveLimits()
    data = read_guarded_archive(source, limits)
    check_worksheet_work(data, limits, dense_rows=True)
    reader = ExcelReader(BytesIO(data), read_only=True, data_only=False, keep_links=False)
    with reader.archive:
        reader.read()
        yield AuthoringBook(
            reader.wb,
            source.document_id,
            _style_markers(reader),
            _struck_strings(reader),
            limits,
        )
