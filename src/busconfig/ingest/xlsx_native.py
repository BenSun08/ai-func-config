"""Native XLSX cell identity, text and formatting before openpyxl projects a worksheet."""

import re
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from math import isfinite

from lxml import etree
from openpyxl import Workbook
from openpyxl.utils import coordinate_to_tuple, range_boundaries
from openpyxl.utils.datetime import from_ISO8601
from openpyxl.worksheet._reader import parse_richtext_string
from openpyxl.worksheet.cell_range import CellRange
from openpyxl.xml.constants import ARC_STYLE, SHARED_STRINGS, SHEET_MAIN_NS

from busconfig.domain.contracts import ArchiveLimits
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_styles import (
    COLOR,
    FORMAT,
    STRIKE,
    TEXT_FORMAT,
    CellStyle,
    PartialColor,
    WorkbookColors,
    color_marker,
    differential_marker,
    struck,
    style_markers,
)

_NS = f"{{{SHEET_MAIN_NS}}}"
_X14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
_XM = "{http://schemas.microsoft.com/office/excel/2006/main}"
_CONDITIONS = (_NS + "conditionalFormatting", _X14 + "conditionalFormatting")
_CELL_CHILDREN = {_NS + name for name in ("f", "v", "is", "extLst")}
_AMBIGUOUS = "ambiguous cell value"
_STRUCK = "rich text strikethrough"
_TEXT_TYPES = {"inlineStr", "s", "str"}
_CONDITIONAL_TEXT = f"conditional {TEXT_FORMAT}"


def _elements(stream, *names):
    tags = tuple(name if name.startswith("{") else _NS + name for name in names)
    for _, item in etree.iterparse(stream, tag=tags, resolve_entities=False, no_network=True):
        yield item
        item.clear()
        while item.getprevious() is not None:
            del item.getparent()[0]


def _sheet_items(stream, *names):
    """Take every declared view into account before consuming its rows."""
    hide_zeros = seen_row = False
    for item in _elements(stream, "sheetView", *names):
        if item.tag == _NS + "sheetView":
            if seen_row:
                raise ValueError("worksheet view after data")
            hide_zeros |= item.get("showZeros", "1") not in {"1", "true", "True"}
            continue
        seen_row |= item.tag == _NS + "row"
        yield item, hide_zeros


def _hidden_zero(cell, hide_zeros):
    if hide_zeros and cell.get("t", "n") == "n":
        raw = cell.findtext(_NS + "v") or ""
        if re.fullmatch(r"[+-]?(?:0+(?:\.0*)?|\.0+)(?:[Ee][+-]?[0-9]+)?", raw.strip()):
            return "worksheet view may hide numeric zero"
    return None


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
    return _STRUCK if struck(value) else None


def _visible_text(value):
    return "".join(
        (part.text if part.tag == _NS + "t" else part.findtext(_NS + "t")) or ""
        for part in value.iterchildren(_NS + "t", _NS + "r")
    )


def _shared_markers(reader, colors):
    # The scalar reader can silently strip text from a shared string. Compare
    # at its original index, ignoring annotations and retaining unused entries.
    part = reader.package.find(SHARED_STRINGS)
    if part is None:
        return {}, {}
    markers = {}
    inks = {}
    with reader.archive.open(part.PartName[1:]) as stream:
        for index, text in enumerate(_elements(stream, "si")):
            marker = _text_marker(text)
            if marker != _AMBIGUOUS and (
                index >= len(reader.shared_strings)
                or _visible_text(text) != reader.shared_strings[index]
            ):
                marker = "shared text changed during decoding"
            if marker:
                markers[index] = marker
            elif runs := colors.run_colors(text):
                inks[index] = runs
    return markers, inks


def _style_markers(reader, colors):
    count = len(reader.wb._cell_styles)
    if ARC_STYLE not in reader.valid_files:
        return (CellStyle(),) * count, ()
    with reader.archive.open(ARC_STYLE) as stream:
        tables = _elements(stream, "fonts", "fills", "numFmts", "cellStyleXfs", "cellXfs", "dxfs")
        return style_markers(tables, count, colors)


@dataclass
class NativeMarkers:
    workbook: Workbook
    colors: WorkbookColors
    style_markers: tuple[CellStyle, ...]
    differential_markers: tuple[str | PartialColor | None, ...]
    shared_markers: dict[int, str]
    shared_colors: dict[int, frozenset]
    limits: ArchiveLimits

    @classmethod
    def from_reader(cls, reader, limits, **kwargs):
        colors = WorkbookColors(reader.wb)
        cells, differential = _style_markers(reader, colors)
        shared, inks = _shared_markers(reader, colors)
        return cls(reader.wb, colors, cells, differential, shared, inks, limits, **kwargs)

    def _style(self, value, kind=None):
        if value is None:
            return None
        index = _index(value, len(self.style_markers))
        if index is None:
            return "invalid style reference"
        marker = self.style_markers[index].marker
        if marker == TEXT_FORMAT and kind is not None and kind not in _TEXT_TYPES:
            return None
        return marker

    def _conditional_marker(self, item):
        # Inspect native standard and Office 2010 rules without evaluating any predicate.
        pending = None
        for rule in item.iterchildren(_NS + "cfRule", _X14 + "cfRule"):
            markers = [differential_marker(rule, self.colors)]
            if "dxfId" in rule.attrib:
                index = _index(rule.get("dxfId"), len(self.differential_markers))
                if index is None:
                    return "invalid conditional style reference"
                markers.append(self.differential_markers[index])
            for marker in markers:
                if not marker:
                    continue
                if marker != TEXT_FORMAT and not isinstance(marker, PartialColor):
                    return f"conditional {marker}"
                if pending and pending != marker:
                    return f"conditional {COLOR}"
                pending = marker
        return _CONDITIONAL_TEXT if pending == TEXT_FORMAT else pending

    @staticmethod
    def _addresses(item):
        if item.tag == _CONDITIONS[0]:
            references = (item.get("sqref"),)
        else:
            # An extension may carry several target lists. None may disappear.
            references = (node.text for node in item.iterchildren(_XM + "sqref"))
        seen = False
        for refs in references:
            if not refs or not refs.strip():
                raise ValueError("invalid conditional range")
            seen = True
            for match in re.finditer(r"\S+", refs):
                yield match.group()
        if not seen:
            raise ValueError("missing conditional range")

    def conditional_ranges(self, item):
        marker = self._conditional_marker(item)
        if not marker:
            return
        for address in self._addresses(item):
            left, top, right, bottom = range_boundaries(address)
            if left is None and top is None:
                raise ValueError("invalid conditional range")
            if left is None:
                left, right = 1, 16384
            if top is None:
                top, bottom = 1, 1048576
            if not (1 <= left <= right <= 16384 and 1 <= top <= bottom <= 1048576):
                raise ValueError("invalid conditional range")
            yield left, top, right, bottom, address, marker

    def _value_marker(self, cell, string_count, *, formula_cache=False):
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
                if kind != "inlineStr":
                    return _AMBIGUOUS
                return _text_marker(value)
            if kind == "inlineStr" or len(value):
                return _AMBIGUOUS
            if formula_cache and value.text is None:
                return None  # Absent formula cache, including a typed Boolean.
            # The scalar decoder converts every nonzero integer to true.
            if kind == "b" and value.text not in {"0", "1"}:
                return "invalid Boolean value"
        if cell.get("t") == "s":
            index = _index(cell.findtext(_NS + "v"), string_count)
            if index is None:
                return "invalid shared string reference"
            return self.shared_markers.get(index)
        return _STRUCK if struck(cell) else None


class SheetColors:
    """Resolve single-sided conditional formats on the original, bounded grid."""

    def __init__(self, markers):
        self.markers = markers
        self.cells = {}
        self.rich = {}
        self.budget = markers.limits.max_worksheet_cells
        self.columns = {}
        self.ranges = []

    def column(self, positions, style):
        if style is not None:
            self.columns.update(dict.fromkeys(positions, style))

    def cell(self, r, c, row, cell):
        ref = cell.get("s", row.get("s", self.columns.get(c, 0)))
        index = _index(ref, len(self.markers.style_markers))
        if index is None:
            return None  # An invalid reference has its own blocking marker.
        self.cells[r, c] = index
        # An identical shared run can be visible on one background and
        # vanish on another. Compare its ink at the use site.
        if cell.get("t") == "s":
            key = int(cell.findtext(_NS + "v"))
            inks = self.markers.shared_colors.get(key)
        elif (inline := cell.find(_NS + "is")) is not None:
            inks = self.markers.colors.run_colors(inline)
        else:
            return None
        if inks:
            self._charge(len(inks))
            self.rich[r, c] = inks
            return color_marker(inks, self.markers.style_markers[index].background)
        return None

    def _charge(self, count):
        self.budget -= count
        if self.budget < 0:
            raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", self.markers.limits)

    def obscured(self):
        if not self.ranges:
            return
        # Charge each visited position, including failed column matches.
        # A collection of full-column overlays must not multiply the grid budget.
        positions = sorted(self.cells)
        observed = {}
        for left, top, right, bottom, address, change in self.ranges:
            offset = bisect_left(positions, (top,))
            while offset < len(positions) and positions[offset][0] <= bottom:
                self._charge(1)
                position = positions[offset]
                offset += 1
                if not left <= position[1] <= right:
                    continue
                base = self.markers.style_markers[self.cells[position]]
                runs = self.rich.get(position, ())
                self._charge(len(runs))
                # No rule evaluation or inference about stacking order.
                if observed.setdefault(position, change) != change or color_marker(
                    (change.ink or base.ink, *runs), change.background or base.background
                ):
                    yield position, address


@dataclass
class OrderSheet:
    """Only markers on the worksheet's existing grid can affect an order."""

    hidden_rows: set[int] = field(default_factory=set)
    hidden_columns: set[int] = field(default_factory=set)
    marked: dict[tuple[int, int], str] = field(default_factory=dict)
    text: set[tuple[int, int]] = field(default_factory=set)

    def _conditions(self, regions, rows, columns, marker):
        # Sweep the union on the sparse source grid already bounded by preflight.
        # Even overlapping whole-sheet rules visit each grid position once per marker.
        if not regions:
            return
        cols = sorted(columns)
        events = []
        for left, top, right, bottom in regions:
            start, stop = bisect_left(cols, left), bisect_right(cols, right)
            if start != stop:
                events.append((top, start, stop, 1))
                events.append((bottom + 1, start, stop, -1))
        events.sort(reverse=True)
        delta = [0] * (len(cols) + 1)
        for row in sorted(rows):
            while events and events[-1][0] <= row:
                _, start, stop, change = events.pop()
                delta[start] += change
                delta[stop] -= change
            active = 0
            for index, col in enumerate(cols):
                active += delta[index]
                if active and (marker != _CONDITIONAL_TEXT or (row, col) in self.text):
                    self.marked[(row, col)] = marker


def _dimension_hidden(item, attribute):
    size = _dimension(item.get(attribute, 1))
    if size is None:
        raise ValueError("invalid worksheet dimension")
    return size == 0


def _check_merges(item, occupied, merged):
    # The editable reader discards all but the anchor when binding a merge.
    # Its full area is charged by the worksheet preflight before this pass.
    region = CellRange(item.get("ref"))
    anchor = region.min_row, region.min_col
    for position in region.cells:
        if position in merged or (position != anchor and position in occupied):
            raise ValueError("ambiguous merged cells")
        merged.add(position)


class OrderMarkers(NativeMarkers):
    def _review_style(self, style, kind=None):
        marker = self._style(style, kind)
        if marker and marker not in {STRIKE, FORMAT, COLOR, TEXT_FORMAT}:
            raise ValueError(marker)
        return marker

    def _cell(self, cell, string_count):
        formulas = cell.iterchildren(_NS + "f")
        formula = next(formulas, None)
        if formula is not None and (
            len(formula) or next(formulas, None) is not None or cell.get("t") == "inlineStr"
        ):
            raise ValueError("ambiguous formula")
        marker = self._value_marker(cell, string_count, formula_cache=formula is not None)
        if marker and marker not in {_STRUCK, COLOR}:
            raise ValueError(marker)
        # Rich and scalar inline decoders can disagree about literal source text.
        inline = cell.find(_NS + "is")
        if inline is not None and _visible_text(inline) != str(parse_richtext_string(inline)):
            raise ValueError(_AMBIGUOUS)
        raw = cell.findtext(_NS + "v")
        kind = cell.get("t", "n")
        if raw and kind == "n":
            if "_" in raw or not raw.isascii() or not isfinite(float(raw)):
                raise ValueError("invalid numeric value")
        elif raw and kind == "d":
            from_ISO8601(raw)
        populated = formula is not None or inline is not None or bool(raw)
        return populated, marker

    def _row(
        self,
        row,
        number,
        sheet,
        result,
        occupied,
        overrides,
        colors,
        *,
        require_visible,
        hide_zeros,
    ):
        if row.getparent().tag != _NS + "sheetData":
            raise ValueError("invalid row placement")
        if _dimension_hidden(row, "ht") or _enabled(row.get("hidden", "0")):
            result.hidden_rows.add(number)
        column = 0
        seen = set()
        for cell in row:
            if not isinstance(cell.tag, str):
                continue
            if cell.tag != _NS + "c":
                raise ValueError("invalid row child")
            ref = cell.get("r")
            if ref is not None and not re.fullmatch(r"[A-Za-z]{1,3}[1-9][0-9]{0,6}", ref):
                raise ValueError("invalid cell reference")
            actual, column = coordinate_to_tuple(ref) if ref else (number, column + 1)
            if actual != number or column in seen or not 1 <= column <= 16384:
                raise ValueError("ambiguous cell reference")
            seen.add(column)
            position = (number, column)
            if require_visible and cell.get("t") == "e":
                raise ValueError("spreadsheet error in stored workbook")
            populated, marker = self._cell(cell, len(sheet._shared_strings))
            kind = cell.get("t", "n")
            if populated:
                occupied.add(position)
                marker = marker or colors.cell(number, column, row, cell)
                if kind in _TEXT_TYPES:
                    result.text.add(position)
            style = cell.get("s", 0)
            marker = self._review_style(style, kind) or marker or _hidden_zero(cell, hide_zeros)
            if "s" in cell.attrib and any(self.workbook._cell_styles[int(style)]):
                overrides.add(position)
            if marker:
                result.marked[position] = marker

    def inspect(self, sheet, *, require_visible):
        result = OrderSheet()
        colors = SheetColors(self)
        occupied, overrides, merged = set(), set(), set()
        explicit_widths, marked_columns, marked_rows = set(), {}, {}
        default_rows = default_columns = False
        defaults_seen = False
        regions = {}
        range_count = 0
        previous = 0
        with sheet._get_source() as stream:
            for item, hide_zeros in _sheet_items(
                stream, "sheetFormatPr", "col", "row", "mergeCell", *_CONDITIONS
            ):
                if item.tag == _NS + "sheetFormatPr":
                    if defaults_seen:
                        raise ValueError("ambiguous sheet defaults")
                    defaults_seen = True
                    default_columns = _dimension_hidden(item, "defaultColWidth")
                    default_rows = _dimension_hidden(item, "defaultRowHeight") or _enabled(
                        item.get("zeroHeight", "0")
                    )
                elif item.tag == _NS + "col":
                    indexes = range(int(item.get("min")), int(item.get("max")) + 1)
                    if _dimension_hidden(item, "width") or _enabled(item.get("hidden", "0")):
                        result.hidden_columns.update(indexes)
                    elif "width" in item.attrib:
                        explicit_widths.update(indexes)
                    colors.column(indexes, item.get("style"))
                    if marker := self._review_style(item.get("style")):
                        marked_columns.update(dict.fromkeys(indexes, marker))
                elif item.tag == _NS + "row":
                    if merged:
                        raise ValueError("row after merged ranges")
                    text = item.get("r")
                    if text is not None and not re.fullmatch(r"[1-9][0-9]{0,6}", text):
                        raise ValueError("invalid row number")
                    number = int(text) if text else previous + 1
                    if not previous < number <= 1048576:
                        raise ValueError("duplicate or misplaced row")
                    previous = number
                    if marker := self._review_style(item.get("s")):
                        marked_rows[number] = marker
                    self._row(
                        item,
                        number,
                        sheet,
                        result,
                        occupied,
                        overrides,
                        colors,
                        require_visible=require_visible,
                        hide_zeros=hide_zeros,
                    )
                elif item.tag == _NS + "mergeCell":
                    _check_merges(item, occupied, merged)
                else:
                    for left, top, right, bottom, address, marker in self.conditional_ranges(item):
                        if marker == "invalid conditional style reference":
                            raise ValueError(marker)
                        range_count += 1
                        if range_count > self.limits.max_worksheet_cells:
                            raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", self.limits)
                        if isinstance(marker, PartialColor):
                            colors.ranges.append((left, top, right, bottom, address, marker))
                        else:
                            regions.setdefault(marker, []).append((left, top, right, bottom))
        for position, _ in colors.obscured():
            result.marked[position] = f"conditional {COLOR}"
        rows = {r for r, _ in occupied}
        columns = {c for _, c in occupied}
        if default_columns:
            result.hidden_columns.update(columns - explicit_widths)
        if default_rows:
            result.hidden_rows.update(rows)
        # An explicit cell style overrides an inherited row/column style on orders.
        if marked_rows or marked_columns:
            affected_columns = columns & marked_columns.keys()
            for row in rows:
                for col in columns if row in marked_rows else affected_columns:
                    if (row, col) not in overrides:
                        marker = marked_rows.get(row)
                        if marker == TEXT_FORMAT and (row, col) not in result.text:
                            marker = None
                        marker = marker or marked_columns.get(col)
                        if marker and (marker != TEXT_FORMAT or (row, col) in result.text):
                            result.marked[(row, col)] = f"inherited {marker}"
        for marker, areas in regions.items():
            result._conditions(areas, rows, columns, marker)
        if require_visible and (
            sheet.sheet_state != "visible"
            or result.hidden_rows & rows
            or result.hidden_columns & columns
            or any(r in rows and c in columns for r, c in result.marked)
        ):
            raise ValueError("workbook visibility requires review")
        return result
