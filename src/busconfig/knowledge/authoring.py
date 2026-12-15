"""Read native visibility alongside the guarded, read-only authoring value stream."""

import re
from bisect import bisect_left
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO
from math import isfinite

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
_CELL_CHILDREN = {_NS + name for name in ("f", "v", "is", "extLst")}
_AMBIGUOUS = "ambiguous cell value"
_STRUCK = "rich text strikethrough"


def _elements(stream, *names):
    tags = tuple(name if name.startswith("{") else _NS + name for name in names)
    for _, item in etree.iterparse(stream, tag=tags, resolve_entities=False, no_network=True):
        yield item
        item.clear()
        while item.getprevious() is not None:
            del item.getparent()[0]


def _enabled(value):
    return value not in {"0", "false", "False"}


def _dimension(value):
    # Zero has its own visibility semantics, including explicit width overrides.
    if isinstance(value, str) and ("_" in value or not value.isascii()):
        return None  # Python also accepts numeric separators and non-ASCII digits.
    try:
        size = float(value)
    except ValueError:
        return None
    return size if isfinite(size) and size >= 0 else None


def _index(value, count):
    if isinstance(value, str) and not re.fullmatch(r"[+-]?[0-9]+", value.strip()):
        return None
    try:
        index = int(value)
    except (ValueError, TypeError):
        return None
    return index if 0 <= index < count else None


def _struck(text):
    return any(_enabled(mark.get("val")) for mark in text.iter(_NS + "strike"))


def _valid_run(run):
    # One text leaf per run. Styling instructions cannot supply another value.
    if (run.text or "").strip():
        return False
    found = False
    for part in run:
        if (part.tail or "").strip():
            return False
        if part.tag == _NS + "t":
            if found or len(part):
                return False
            found = True
        elif part.tag == _NS + "rPr":
            if any(text.strip() for text in part.itertext()):
                return False
        elif isinstance(part.tag, str):
            return False
    return found


def _text_marker(value):
    # Only direct t or a sequence of r/t forms the value. Phonetic annotations
    # also contain t nodes, but do not contribute to the visible string.
    if (value.text or "").strip():
        return _AMBIGUOUS
    plain = runs = False
    for part in value:
        if (part.tail or "").strip():
            return _AMBIGUOUS
        if part.tag == _NS + "t":
            if plain or runs or len(part):
                return _AMBIGUOUS
            plain = True
        elif part.tag == _NS + "r":
            if plain or not _valid_run(part):
                return _AMBIGUOUS
            runs = True
        elif isinstance(part.tag, str) and part.tag not in {_NS + "rPh", _NS + "phoneticPr"}:
            return _AMBIGUOUS
    return _STRUCK if _struck(value) else None


def _shared_markers(reader):
    # read_only flattens inline rich text even with rich_text=True. Inspect both
    # representations without changing how the original scalar is decoded.
    part = reader.package.find(SHARED_STRINGS)
    if part is None:
        return {}
    with reader.archive.open(part.PartName[1:]) as stream:
        markers = {}
        for index, text in enumerate(_elements(stream, "si")):
            marker = _text_marker(text)
            if not marker:
                # Compare visible text only. The pinned reader can strip characters
                # even across run boundaries and change a review state or a name.
                original = text.findtext(_NS + "t", "") + "".join(
                    run.findtext(_NS + "t", "") for run in text.iterchildren(_NS + "r")
                )
                if index >= len(reader.shared_strings) or original != reader.shared_strings[index]:
                    marker = "shared text changed during decoding"
            if marker:
                markers[index] = marker
        return markers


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
    shared_markers: dict[int, str]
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
                    size = _dimension(item.get("width", 1))
                    if size is None:
                        problems[1] = (address, "invalid column width")
                    elif _enabled(item.get("hidden", "0")) or size == 0:
                        problems[1] = (address, "hidden column")
                    elif marker := self._style(item.get("style")):
                        problems[1] = (address, f"column {marker}")
                    if size and "width" in item.attrib:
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
                    problems.setdefault(1, (f"{column}:{column}", "hidden column by default"))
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

    def _value_marker(self, cell, string_count):
        if (cell.text or "").strip() or any(
            (part.tail or "").strip()
            or isinstance(part.tag, str)
            and part.tag not in _CELL_CHILDREN
            for part in cell
        ):
            return _AMBIGUOUS
        kind = cell.get("t", "n")
        if kind not in {"n", "d", "s", "str", "inlineStr", "b", "e"}:
            return "invalid cell type"
        payloads = cell.iterchildren(_NS + "v", _NS + "is")
        value = next(payloads, None)
        if next(payloads, None) is not None:
            return _AMBIGUOUS
        if value is not None:
            if value.tag == _NS + "is":
                return _text_marker(value) if cell.get("t") == "inlineStr" else _AMBIGUOUS
            if kind == "inlineStr" or len(value):
                return _AMBIGUOUS
            # The scalar decoder converts every nonzero integer to true.
            if kind == "b" and value.text not in {"0", "1"}:
                return "invalid Boolean value"
        if cell.get("t") == "s":
            index = _index(cell.findtext(_NS + "v"), string_count)
            if index is None:
                return "invalid shared string reference"
            return self.shared_markers.get(index)
        return _STRUCK if _struck(cell) else None

    def _row(self, row, number, parser, problems):
        marker = None
        height = _dimension(row.get("ht", 1))
        if height is None:
            marker = (f"{number}:{number}", "invalid row height")
        elif _enabled(row.get("hidden", "0")) or height == 0:
            marker = (f"{number}:{number}", "hidden row")
        elif style := self._style(row.get("s")):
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
            if style := self._style(cell.get("s", 0)):
                marker = (address, f"cell {style}")
            if reason := self._value_marker(cell, len(parser.shared_strings)):
                if reason != _STRUCK:
                    problems.setdefault(number, (address, reason))
                    continue
                # Retain struck values for duplicate detection in blocked drafts.
                marker = (address, reason)
            if cell.find(_NS + "f") is not None:
                unsafe_address = unsafe_address or address
                continue
            try:
                scalar = parser.parse_cell(cell)
            except (TypeError, ValueError, OverflowError):
                problems.setdefault(number, (address, "invalid cell value or style"))
                continue
            if scalar["data_type"] in {"f", "e"}:
                unsafe_address = unsafe_address or address
            values[column] = scalar["value"]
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
        yield AuthoringBook(
            reader.wb,
            source.document_id,
            _style_markers(reader),
            _shared_markers(reader),
            limits,
        )
