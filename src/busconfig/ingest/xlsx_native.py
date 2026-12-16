"""Native XLSX cell identity, text and formatting before openpyxl projects a worksheet."""

import re
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from math import isfinite

from lxml import etree
from openpyxl import Workbook
from openpyxl.packaging.relationship import get_dependents, get_rels_path
from openpyxl.utils import coordinate_to_tuple, range_boundaries
from openpyxl.utils.datetime import from_ISO8601
from openpyxl.worksheet._reader import parse_richtext_string
from openpyxl.worksheet.cell_range import CellRange
from openpyxl.xml.constants import ARC_STYLE, REL_NS, SHARED_STRINGS, SHEET_MAIN_NS

from busconfig.domain.contracts import ArchiveLimits
from busconfig.domain.serialization import parse_representable_decimal
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_styles import (
    COLOR,
    DEFAULT_STYLES,
    FORMAT,
    STRIKE,
    CellStyle,
    ConditionalStyle,
    WorkbookColors,
    WorkbookDefaults,
    color_marker,
    differential_marker,
    display_key,
    display_marker,
    struck,
    style_markers,
)
from busconfig.ingest.xlsx_tables import TABLE_REVIEW, TABLE_TAGS, SheetTables, workbook_tables

_NS = f"{{{SHEET_MAIN_NS}}}"
_X14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
_XM = "{http://schemas.microsoft.com/office/excel/2006/main}"
_CONDITIONS = (_NS + "conditionalFormatting", _X14 + "conditionalFormatting")
_CELL_CHILDREN = {_NS + name for name in ("f", "v", "is", "extLst")}
_AMBIGUOUS = "ambiguous cell value"
_ESCAPED = "ambiguous escaped text"
_ESCAPE = re.compile(r"_[xX][0-9a-fA-F]{4}_")
_STRUCK = "rich text strikethrough"


def _elements(stream, *names, top_level=False):
    tags = tuple(name if name.startswith("{") else _NS + name for name in names)
    for _, item in etree.iterparse(stream, tag=tags, resolve_entities=False, no_network=True):
        if top_level and item.getparent().getparent() is not None:
            continue
        yield item
        item.clear()
        while item.getprevious() is not None:
            del item.getparent()[0]


def _sheet_items(stream, tables, *names):
    """Take every declared view into account before consuming its rows."""
    hide_zeros = seen_row = False
    items = _elements(stream, "sheetView", *TABLE_TAGS, *names)
    for item in tables.checked_items(items):
        if item.tag == _NS + "sheetView":
            if seen_row:
                raise ValueError("worksheet view after data")
            hide_zeros |= item.get("showZeros", "1") not in {"1", "true", "True"}
            continue
        if seen_row and item.tag == _NS + "col" and "style" in item.attrib:
            raise ValueError("column style after data")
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
    suffix = ""
    for part in value:
        if (part.tail or "").strip():
            return _AMBIGUOUS
        if part.tag == _NS + "t":
            if plain or runs or len(part):
                return _AMBIGUOUS
            plain = True
            text = part.text or ""
        elif part.tag == _NS + "r":
            if plain or not _valid_run(part):
                return _AMBIGUOUS
            runs = True
            text = part.findtext(_NS + "t") or ""
        elif isinstance(part.tag, str) and part.tag not in {_NS + "rPh", _NS + "phoneticPr"}:
            return _AMBIGUOUS
        else:
            continue
        # A viewer can interpret _xHHHH_ even when the scalar reader preserves it.
        # Keep only six characters across runs, including an escaped underscore.
        if _ESCAPE.search(text) or _ESCAPE.search(suffix + text[:6]):
            return _ESCAPED
        suffix = (suffix + text[-6:])[-6:]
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
            if marker not in {_AMBIGUOUS, _ESCAPED} and (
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
        return (DEFAULT_STYLES,) * count, (), WorkbookDefaults()
    with reader.archive.open(ARC_STYLE) as stream:
        # The scalar reader matches table names independently of namespace.
        # Nested extension metadata must not overwrite or truncate a root table.
        names = (
            "fonts",
            "fills",
            "numFmts",
            "cellStyleXfs",
            "cellStyles",
            "cellXfs",
            "dxfs",
            "colors",
        )
        tables = _elements(stream, *("{*}" + n for n in names), top_level=True)
        return style_markers(tables, count, colors)


@dataclass
class NativeMarkers:
    workbook: Workbook
    colors: WorkbookColors
    style_markers: tuple[tuple[CellStyle, ...], ...]
    differential_markers: tuple[str | ConditionalStyle | None, ...]
    defaults: WorkbookDefaults
    shared_markers: dict[int, str]
    shared_colors: dict[int, frozenset]
    limits: ArchiveLimits
    tables: dict[str, SheetTables]

    @classmethod
    def from_reader(cls, reader, limits, **kwargs):
        colors = WorkbookColors(reader.wb)
        cells, differential, defaults = _style_markers(reader, colors)
        shared, inks = _shared_markers(reader, colors)
        tables = workbook_tables(reader, limits)
        return cls(
            reader.wb,
            colors,
            cells,
            differential,
            defaults,
            shared,
            inks,
            limits,
            tables,
            **kwargs,
        )

    def _style(self, value):
        if value is None:
            return None
        index = _index(value, len(self.style_markers))
        if index is None:
            return "invalid style reference"
        for style in self.style_markers[index]:
            if style.marker:
                return style.marker
        return None

    @staticmethod
    def _has_format(rule):
        # A graphic carries its own formatting. Office 2010 can also
        # supply a differential style directly, including a border alone.
        prefix = _NS if rule.tag == _NS + "cfRule" else _X14
        if prefix == _X14 and rule.find(_X14 + "dxf") is not None:
            return True
        kind = rule.get("type")
        return kind in {"dataBar", "colorScale", "iconSet"} and rule.find(prefix + kind) is not None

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
            elif not self._has_format(rule):
                markers.append(self.defaults.rule)
            for marker in markers:
                if not marker:
                    continue
                if not isinstance(marker, ConditionalStyle):
                    return f"conditional {marker}"
                if pending and pending != marker:
                    return f"conditional {COLOR}"
                pending = marker
        return pending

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
            # A shared-string cell still needs a valid index. An empty
            # Boolean formula result, on the other hand, supplies no value.
            if formula_cache and value.text is None and kind != "s":
                return None
            if kind == "str" and _ESCAPE.search(value.text or ""):
                return _ESCAPED
            if kind == "n" and value.text:
                # Require the numeric decoder to preserve the source before it
                # can agree with a different DOCX value or narrow a cache.
                raw = value.text
                if not raw.isascii() or "_" in raw:
                    return "invalid numeric value"
                try:
                    if "." in raw or "e" in raw or "E" in raw:
                        parse_representable_decimal(raw)
                    else:
                        # Integer cells do not pass through a binary float.
                        if not isfinite(int(raw)):
                            return "invalid numeric value"
                except (ValueError, OverflowError):
                    return "invalid numeric value or precision"
            # The scalar decoder converts every nonzero integer to true.
            if kind == "b" and value.text not in {"0", "1"}:
                return "invalid Boolean value"
        if cell.get("t") == "s":
            index = _index(cell.findtext(_NS + "v"), string_count)
            if index is None:
                return "invalid shared string reference"
            return self.shared_markers.get(index)
        return _STRUCK if struck(cell) else None


class SheetStyles:
    """Resolve saved and conditional formats on the original, bounded grid."""

    def __init__(self, markers):
        self.markers = markers
        zero = markers.style_markers[0]
        # A cell without a style can use built-in Normal even if the first
        # cell style is explicitly General. Keep the two complete readings.
        self.unstyled = tuple(dict.fromkeys((*zero, markers.defaults.cell)))
        self.cells = {}
        self.rich = {}
        self.budget = markers.limits.max_worksheet_cells
        self.columns = {}
        self.rows = {}
        self.ranges = []

    def _readings(self, ref):
        index = _index(ref, len(self.markers.style_markers))
        # The importer reports invalid references even on overridden dimensions.
        return () if index is None else self.markers.style_markers[index]

    def column(self, positions, style):
        readings = self._readings(style) if style is not None else None
        for c in positions:
            if self.columns.setdefault(c, readings) != readings:
                raise ValueError("ambiguous column style")

    def row(self, number, row):
        ref = row.get("s")
        flag = row.get("customFormat")
        if ref is not None or flag is not None:
            self.rows[number] = (self._readings(ref) if ref is not None else None, flag)

    def defaults(self, r, c):
        """Resolve the same defaults for values and unpopulated scope cells."""
        row, flag = self.rows.get(r, (None, None))
        column = self.columns.get(c)
        zero = self.markers.style_markers[0]
        if flag in {"1", "true"}:
            if row is not None:
                return row
            # Calc applies zero to an enabled row with no s. Another
            # reader can fall through to the column, as the old reader did.
            first, other = zero, column
        elif flag in {None, "0", "false"}:
            if column is not None:
                return column
            # A saved row index remains possible when no column applies.
            first, other = self.unstyled, row
        else:
            # An unrecognized flag cannot establish either precedence.
            first, other = row or zero, column or self.unstyled
        return first + other if other and other != first else first

    def cell(self, r, c, cell):
        # Presence, including s="0", is an explicit override.
        ref = cell.get("s")
        readings = self.defaults(r, c) if ref is None else self._readings(ref)
        if not readings:
            return None
        # The reader decodes dates from the cell's own index only. A
        # conditional or inherited date style can still change a plain count.
        kind = cell.get("t", "n")
        key = display_key(
            kind, cell.findtext(_NS + "v"), self.markers.workbook, int(cell.get("s", 0))
        )
        self.cells[r, c] = readings, key
        # An identical shared run can be visible on one background and
        # vanish on another. Compare its ink at the use site.
        inks = ()
        if cell.get("t") == "s":
            shared = int(cell.findtext(_NS + "v"))
            inks = self.markers.shared_colors.get(shared, ())
        elif (inline := cell.find(_NS + "is")) is not None:
            inks = self.markers.colors.run_colors(inline)
        if inks:
            self.rich[r, c] = inks
        return self._display(readings, key, inks, inherited=ref is None)

    def blanks(self, rows, columns, occupied, overrides):
        """Check empty members of the bounded source grid without assigning a value."""
        if not (self.ranges or self.rows or self.columns or any(s.marker for s in self.unstyled)):
            return
        for row in rows:
            for col in columns:
                position = (row, col)
                if position in occupied:
                    continue
                ref = overrides.get(position)
                readings = self.defaults(row, col) if ref is None else self._readings(ref)
                if self.ranges:
                    self.cells[position] = readings, None
                # Explicit styles already passed through the native cell check.
                if ref is None:
                    for style in readings:
                        if style.marker:
                            yield position, f"inherited {style.marker}"
                            break

    def _display(self, alternatives, key, runs, change=ConditionalStyle(), *, inherited=False):
        self._charge(len(runs) * len(alternatives))
        for style in alternatives:
            if style.marker:
                return f"inherited {style.marker}" if inherited else style.marker
            if key is None:
                # Blank followers have paint, but no number section or bar.
                inks = (change.ink or style.ink, *runs)
                for paper in change.backgrounds or (None,):
                    if color_marker(inks, style.background if paper is None else paper):
                        return COLOR
            elif reason := display_marker(style, key, runs, change):
                return reason
        return None

    def _charge(self, count):
        self.budget -= count
        if self.budget < 0:
            raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", self.markers.limits)

    def linked(self, positions):
        """Keep targets inert. Check both the original and conditional backgrounds."""
        inks = self.markers.colors.link_inks()
        for position in positions:
            if position not in self.cells:
                continue
            alternatives, _ = self.cells[position]
            self._charge(len(inks) * len(alternatives))
            if any(color_marker(inks, style.background) for style in alternatives):
                yield position, f"hyperlink {COLOR}"
            # Conditional rules can replace the background at this location.
            self.rich[position] = (*self.rich.get(position, ()), *inks)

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
                alternatives, key = self.cells[position]
                runs = self.rich.get(position, ())
                # No rule evaluation or inference about stacking order.
                if observed.setdefault(position, change) != change:
                    yield position, address, COLOR
                elif reason := self._display(alternatives, key, runs, change):
                    yield position, address, reason


@dataclass
class OrderSheet:
    """Only markers on the worksheet's existing grid can affect an order."""

    hidden_rows: set[int] = field(default_factory=set)
    hidden_columns: set[int] = field(default_factory=set)
    marked: dict[tuple[int, int], str] = field(default_factory=dict)
    literal_a1: str | None = None
    title_cells: set[int] = field(default_factory=set)
    table_regions: tuple[str, ...] = ()
    scope_extensions: dict[int, int] = field(default_factory=dict)
    linked: set[tuple[int, int]] = field(default_factory=set)
    blank_links: set[tuple[int, int]] = field(default_factory=set)
    uncached_links: dict[tuple[int, int], str] = field(default_factory=dict)

    def source_grids(self, title, occupied, linked, merged, owners):
        """Separate row-local merges from columns that define order fields."""
        # A link on an otherwise empty row creates real missing fields in
        # the editable reader. Its target must never become a field value.
        # A declared output still belongs to the source grid when its
        # cache or even the physical follower cell is absent. Keep it
        # separate from populated cells for blank styling and link reset.
        positions = occupied | linked
        positions.update(owners)
        if not (self.literal_a1 and self.literal_a1.endswith(f"  ·  {title}")):
            return [({r for r, _ in positions}, {c for _, c in positions})]

        self.title_cells.update(c for r, c in positions if r == 1)
        self.title_cells.update(c for r, c in merged if r == 1)
        rows = {r for r, _ in positions if r != 1}
        grids = [({1}, self.title_cells)]
        if not rows:
            return grids

        # A merged scope can start before its first field. Exclude only
        # the caption itself when a header inherits it. Orphan captions
        # and every value or link below the band still define columns.
        band = min(rows)
        captions = {merged[band, c] for r, c in positions if r == band + 1 and (band, c) in merged}
        columns = {c for r, c in positions if r != 1 and (r, c) not in captions}
        grids.append((rows, columns))
        for (r, c), anchor in merged.items():
            if r == band and anchor[0] == band and c not in columns and anchor in positions:
                self.scope_extensions[c] = anchor[1]
        if self.scope_extensions:
            grids.append(({band}, set(self.scope_extensions)))
        return grids

    def mark_tables(self, tables, rows, columns, styles):
        if not tables.regions:
            return
        # The source grid includes a missing value under a mapped header.
        # Clip both dimensions before visiting any cells, including blanks.
        rows, columns = sorted(rows), sorted(columns)
        affected = []
        for area, address in tables.regions:
            top, end = bisect_left(rows, area.min_row), bisect_right(rows, area.max_row)
            left, stop = bisect_left(columns, area.min_col), bisect_right(columns, area.max_col)
            if top == end or left == stop:
                continue
            styles._charge((end - top) * (stop - left))
            affected.append(address)
            reason = f"{TABLE_REVIEW} at {address}"
            selected = columns[left:stop]
            for row in rows[top:end]:
                for col in selected:
                    previous = self.marked.get((row, col))
                    self.marked[row, col] = f"{previous}, {reason}" if previous else reason
        self.table_regions = tuple(dict.fromkeys((*self.table_regions, *affected)))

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
                if active:
                    self.marked[(row, col)] = marker


def _dimension_hidden(item, attribute):
    size = _dimension(item.get(attribute, 1))
    if size is None:
        raise ValueError("invalid worksheet dimension")
    return size == 0


def _check_merges(item, occupied, merged, owners):
    # The editable reader discards all but the anchor when binding a merge.
    # Its full area is charged by the worksheet preflight before this pass.
    region = CellRange(item.get("ref"))
    anchor = region.min_row, region.min_col
    for position in region.cells:
        if position in merged or (
            position != anchor and (position in occupied or position in owners)
        ):
            raise ValueError("ambiguous merged cells")
        merged[position] = anchor


def _check_links(sheet, links, merged, literal_a1):
    # The editable reader fills a blank from the first target, clips it at
    # 32,767 characters, and can then bind different metadata to the same cell.
    # Previously accepted bytes must also pass this check before a new signature.
    seen = set()
    relationships = None
    for ref, relation, length in links:
        if relation:
            if relationships is None:
                path = get_rels_path(sheet._worksheet_path)
                records = get_dependents(sheet.parent._archive, path)
                relationships = records.to_dict()
                if len(records) != len(relationships):
                    raise ValueError("ambiguous hyperlink relationship")
            length = len(relationships[relation].Target) or length
        if length > 32767:
            raise ValueError("truncated hyperlink target")
        # Preflight charges each referenced position, including overlapping ranges.
        for position in CellRange(ref).cells:
            anchor = merged.get(position, position)
            if position != anchor and ":" in ref:
                continue  # Range links skip merged followers. Single links redirect.
            if anchor in seen or (anchor == (1, 1) and not literal_a1):
                raise ValueError("ambiguous hyperlink value")
            seen.add(anchor)
    return seen


def _literal_text(cell, shared):
    if cell.find(_NS + "f") is not None:
        return None
    kind = cell.get("t")
    if kind == "s":
        return shared[int(cell.findtext(_NS + "v"))]
    if kind == "inlineStr" and (inline := cell.find(_NS + "is")) is not None:
        return _visible_text(inline)
    if kind == "str":
        return cell.findtext(_NS + "v")
    return None


@dataclass
class OrderMarkers(NativeMarkers):
    formula_owners: dict[str, dict[tuple[int, int], str]]
    _positions: int = field(default=0, init=False)

    def _review_style(self, style):
        marker = self._style(style)
        if marker and marker not in {STRIKE, FORMAT, COLOR}:
            raise ValueError(marker)
        return marker

    def _cell(self, cell, string_count, *, formula_output):
        formulas = cell.iterchildren(_NS + "f")
        formula = next(formulas, None)
        if formula is not None and (
            len(formula) or next(formulas, None) is not None or cell.get("t") == "inlineStr"
        ):
            raise ValueError("ambiguous formula")
        # A validated array or data-table follower can have a cache without <f>.
        marker = self._value_marker(cell, string_count, formula_cache=formula_output)
        if marker and marker not in {_STRUCK, COLOR}:
            raise ValueError(marker)
        # Rich and scalar inline decoders can disagree about literal source text.
        inline = cell.find(_NS + "is")
        if inline is not None and _visible_text(inline) != str(parse_richtext_string(inline)):
            raise ValueError(_AMBIGUOUS)
        raw = cell.findtext(_NS + "v")
        kind = cell.get("t", "n")
        if raw and kind == "d":
            from_ISO8601(raw)
        populated = formula is not None or inline is not None or bool(raw)
        return populated, marker, formula is not None and not raw

    def _row(
        self,
        row,
        number,
        sheet,
        result,
        occupied,
        overrides,
        styles,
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
            populated, marker, missing_cache = self._cell(
                cell,
                len(sheet._shared_strings),
                formula_output=position in self.formula_owners[sheet.title],
            )
            # Array and data-table outputs need not have their own formula node.
            if missing_cache or not populated:
                result.uncached_links[position] = cell.get("t", "n")
            if position == (1, 1):
                result.literal_a1 = _literal_text(cell, sheet._shared_strings)
            if populated:
                occupied.add(position)
                marker = marker or styles.cell(number, column, cell)
            style = cell.get("s")
            marker = self._review_style(style) or marker or _hidden_zero(cell, hide_zeros)
            # An explicit reference to style zero also overrides the row.
            if "s" in cell.attrib:
                overrides[position] = style
            if marker:
                result.marked[position] = marker

    def inspect(self, sheet, *, require_visible):
        result = OrderSheet()
        styles = SheetStyles(self)
        tables = self.tables[sheet.title]
        owners = self.formula_owners[sheet.title]
        occupied, overrides, merged = set(), {}, {}
        links = []
        explicit_widths = set()
        default_rows = default_columns = False
        defaults_seen = False
        regions = {}
        range_count = len(tables.regions)
        previous = 0
        with sheet._get_source() as stream:
            for item, hide_zeros in _sheet_items(
                stream,
                tables,
                "sheetFormatPr",
                "col",
                "row",
                "mergeCell",
                "hyperlinks",
                *_CONDITIONS,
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
                    styles.column(indexes, item.get("style"))
                    self._review_style(item.get("style"))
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
                    styles.row(number, item)
                    self._review_style(item.get("s"))
                    self._row(
                        item,
                        number,
                        sheet,
                        result,
                        occupied,
                        overrides,
                        styles,
                        require_visible=require_visible,
                        hide_zeros=hide_zeros,
                    )
                elif item.tag == _NS + "mergeCell":
                    _check_merges(item, occupied, merged, owners)
                elif item.tag == _NS + "hyperlinks":
                    for link in item:
                        if not isinstance(link.tag, str):
                            continue
                        if link.tag != _NS + "hyperlink" or not link.get("ref"):
                            raise ValueError("invalid hyperlink")
                        relation = link.get(f"{{{REL_NS}}}id") or link.get("id")
                        target = link.get("target") or link.get("location", "")
                        links.append((link.get("ref"), relation, len(target)))
                else:
                    for left, top, right, bottom, address, marker in self.conditional_ranges(item):
                        if marker == "invalid conditional style reference":
                            raise ValueError(marker)
                        range_count += 1
                        if range_count > self.limits.max_worksheet_cells:
                            raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", self.limits)
                        if isinstance(marker, ConditionalStyle):
                            styles.ranges.append((left, top, right, bottom, address, marker))
                        else:
                            regions.setdefault(marker, []).append((left, top, right, bottom))
        linked = _check_links(sheet, links, merged, result.literal_a1)
        result.linked = linked
        result.blank_links = linked - occupied
        result.uncached_links = {
            pos: kind for pos, kind in result.uncached_links.items() if pos in linked
        }
        grids = result.source_grids(sheet.title, occupied, linked, merged, owners)
        # Independently bound the actual cross product across worksheets.
        # A narrow link range can create many rows under wide headers.
        self._positions += sum(len(rs) * len(cs) for rs, cs in grids)
        if self._positions > self.limits.max_worksheet_cells:
            raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", self.limits, sheet.title)
        rows = set().union(*(rs for rs, _ in grids))
        review_columns = set().union(*(cs for _, cs in grids))
        if default_columns:
            result.hidden_columns.update(review_columns - explicit_widths)
        if default_rows:
            result.hidden_rows.update(rows)
        # Link ink can replace real text, never a missing value. Still
        # check saved and conditional styles at linked title positions.
        for position, reason in styles.linked(linked):
            result.marked.setdefault(position, reason)
        for grid_rows, grid_columns in grids:
            for position, reason in styles.blanks(grid_rows, grid_columns, occupied, overrides):
                result.marked.setdefault(position, reason)
        for position, _, reason in styles.obscured():
            result.marked[position] = f"conditional {reason}"
        for grid_rows, grid_columns in grids:
            for marker, areas in regions.items():
                result._conditions(areas, grid_rows, grid_columns, marker)
            result.mark_tables(tables, grid_rows, grid_columns, styles)
        if require_visible and (
            sheet.sheet_state != "visible"
            or result.hidden_rows & rows
            or result.hidden_columns & review_columns
            or any(r in rs and c in cs for r, c in result.marked for rs, cs in grids)
        ):
            raise ValueError("workbook visibility requires review")
        return result
