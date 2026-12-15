"""Read native visibility alongside the guarded, read-only authoring value stream."""

from bisect import bisect_left
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO

from lxml import etree
from openpyxl import Workbook
from openpyxl.reader.excel import ExcelReader
from openpyxl.utils import coordinate_to_tuple, get_column_letter, range_boundaries
from openpyxl.xml.constants import ARC_STYLE, SHARED_STRINGS, SHEET_MAIN_NS

from busconfig.domain.contracts import ArchiveLimits, SourceDocument
from busconfig.ingest.file_guard import read_guarded_archive
from busconfig.ingest.xlsx_parser import check_worksheet_work

_NS = f"{{{SHEET_MAIN_NS}}}"


def _elements(stream, *names):
    tags = tuple(_NS + name for name in names)
    for _, item in etree.iterparse(stream, tag=tags, resolve_entities=False, no_network=True):
        yield item
        item.clear()
        while item.getprevious() is not None:
            del item.getparent()[0]


def _enabled(value):
    return value not in {"0", "false", "False"}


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
    struck_conditions: set[int]

    def _style(self, value):
        if value is None:
            return None
        index = int(value)
        if not 0 <= index < len(self.style_markers):
            return "invalid style reference"
        return self.style_markers[index]

    def _conditional_range(self, item, width, ordered_rows):
        # Never evaluate the predicate or expand a possibly full-column range.
        if not any(
            int(rule.get("dxfId", -1)) in self.struck_conditions or _struck(rule)
            for rule in item.iterchildren(_NS + "cfRule")
        ):
            return None
        for address in item.get("sqref", "").split():
            left, top, _, bottom = range_boundaries(address)
            if left is not None and left > width:
                continue
            index = bisect_left(ordered_rows, top or 1)
            if index < len(ordered_rows) and ordered_rows[index] <= (bottom or 1048576):
                return address
        return None

    def visibility(self, sheet, width, rows):
        """One native resolution target per affected row. Row 1 blocks the whole table."""
        if sheet.sheet_state != "visible":
            return {1: (sheet.title, "hidden worksheet")}
        problems = {}
        number = 0
        ordered_rows = sorted(rows)
        with sheet._get_source() as stream:
            for item in _elements(stream, "sheetFormatPr", "col", "row", "conditionalFormatting"):
                if item.tag == _NS + "sheetFormatPr":
                    if (
                        _enabled(item.get("zeroHeight", "0"))
                        or float(item.get("defaultRowHeight", 1)) == 0
                    ):
                        return {1: (sheet.title, "hidden rows by default")}
                elif item.tag == _NS + "col":
                    start, end = int(item.get("min")), int(item.get("max"))
                    if start > width:
                        continue
                    address = f"{get_column_letter(start)}:{get_column_letter(end)}"
                    if _enabled(item.get("hidden", "0")) or float(item.get("width", 1)) == 0:
                        return {1: (f"{sheet.title}!{address}", "hidden column")}
                    if marker := self._style(item.get("style")):
                        return {1: (f"{sheet.title}!{address}", f"column {marker}")}
                elif item.tag == _NS + "conditionalFormatting":
                    address = self._conditional_range(item, width, ordered_rows)
                    if address is not None:
                        return {1: (f"{sheet.title}!{address}", "conditional strikethrough")}
                else:
                    number = int(item.get("r", number + 1))
                    if number in rows:
                        problem = self._row(item, number, width)
                        if problem:
                            address, reason = problem
                            problems[number] = (f"{sheet.title}!{address}", reason)
        return problems

    def _row(self, row, number, width):
        if _enabled(row.get("hidden", "0")) or float(row.get("ht", 1)) == 0:
            return f"{number}:{number}", "hidden row"
        if marker := self._style(row.get("s")):
            return f"{number}:{number}", f"row {marker}"
        column = 0
        for cell in row.iterchildren(_NS + "c"):
            ref = cell.get("r")
            column = coordinate_to_tuple(ref)[1] if ref else column + 1
            if column > width:
                continue
            address = f"{get_column_letter(column)}{number}"
            if marker := self._style(cell.get("s", 0)):
                return address, f"cell {marker}"
            if cell.get("t") == "s":
                index = cell.findtext(_NS + "v")
                if index and int(index) < 0:
                    return address, "invalid shared string reference"
                if index and int(index) in self.struck_strings:
                    return address, "rich text strikethrough"
            elif _struck(cell):
                return address, "rich text strikethrough"
        return None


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
            {
                i
                for i, style in enumerate(reader.wb._differential_styles.styles)
                if style.font and style.font.strike
            },
        )
