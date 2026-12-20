"""Native style visibility checks shared by order and knowledge workbooks."""

import colorsys
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from math import isclose

from lxml import etree
from openpyxl.styles.numbers import BUILTIN_FORMATS
from openpyxl.utils.datetime import from_excel, from_ISO8601, to_excel
from openpyxl.xml.constants import DRAWING_NS, SHEET_MAIN_NS

_NS = f"{{{SHEET_MAIN_NS}}}"
_X14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
STRIKE = "strikethrough"
FORMAT = "number format may obscure the value"
TEXT_FORMAT = "date format may change the text"
COLOR = "font color may obscure the value"
_WHITE = ("FFFFFF", 0.0)
_BLACK = ("000000", 0.0)
_UNRESOLVED_COLOR = ("", 0.0)
_FALSE = {"0", "false", "False"}


def _only(parent, tag=etree.Element):
    """Return one required child. Both absence and competition leave it unresolved."""
    if parent is None:
        return None
    children = parent.iterchildren(tag)
    child = next(children, None)
    return child if next(children, None) is None else None


def _theme_colors(theme):
    """Only use literal RGB or the saved system color. Never consult the host."""
    if not theme:
        return {}
    drawing = f"{{{DRAWING_NS}}}"
    root = etree.fromstring(theme, parser=etree.XMLParser(resolve_entities=False, no_network=True))
    scheme = _only(_only(root, drawing + "themeElements"), drawing + "clrScheme")
    if scheme is None:
        return {}
    slots = ("lt1", "dk1", "lt2", "dk2", *(f"accent{i}" for i in range(1, 7)), "hlink", "folHlink")
    colors = {}
    for index, slot in enumerate(slots):
        paint = _only(_only(scheme, drawing + slot))
        # A slot is one color choice. A transform can change even a literal RGB.
        if paint is None or next(paint.iterchildren(etree.Element), None) is not None:
            continue
        if paint.tag == drawing + "srgbClr":
            colors[str(index)] = paint.get("val")
        elif paint.tag == drawing + "sysClr":
            colors[str(index)] = paint.get("lastClr")
    return colors


@dataclass(frozen=True, slots=True)
class _PaletteColor:
    """A high-bit indexed entry can render as a default instead of its stored RGB."""

    saved: tuple[str, float]


_Paint = tuple[str, float] | _PaletteColor


class WorkbookColors:
    """Compare saved cell colors, not arbitrary appearance or revision status."""

    def __init__(self, workbook):
        self.indexed = workbook._colors
        self.theme = _theme_colors(workbook.loaded_theme)

    def color(self, node, *, active=True):
        if node is None:
            return None
        # Do not let the XML reader and the scalar reader choose different
        # channels. In particular, openpyxl prioritizes indexed over theme.
        if (
            set(node.attrib) - {"tint"} not in ({"rgb"}, {"theme"}, {"indexed"}, {"auto"})
            or next(node.iterchildren(etree.Element), None) is not None
        ):
            return _UNRESOLVED_COLOR
        if not active:
            return None
        rgb = node.get("rgb")
        if "theme" in node.attrib:
            rgb = self.theme.get(node.get("theme"))
        elif "indexed" in node.attrib:
            index = int(node.get("indexed"))
            rgb = self.indexed[index] if 0 <= index < min(64, len(self.indexed)) else None
            # Calc can replace palette entries 80xxxxxx through FFxxxxxx
            # with black ink or white paper. A direct RGB has no such cutoff.
            if rgb and len(rgb) == 8 and rgb[0] in "89ABCDEFabcdef":
                saved = self._rgb(rgb, node.get("tint", 0))
                if saved == _UNRESOLVED_COLOR or saved[1]:
                    return _UNRESOLVED_COLOR
                return _PaletteColor(saved)
        return self._rgb(rgb, node.get("tint", 0))

    @staticmethod
    def _rgb(rgb, tint=0):
        if rgb and re.fullmatch(r"(?:[0-9a-f]{2})?[0-9a-f]{6}", rgb, re.I):
            # Direct cell colors can have either an 00 or an FF prefix.
            tint = float(tint)
            if -1 <= tint <= 1:
                return rgb[-6:].upper(), tint
        return _UNRESOLVED_COLOR

    def link_inks(self):
        # A viewer can substitute either of the saved link inks for a cell
        # font. Also check the dark blue seen on the local Calc rendition.
        return (
            ("000080", 0.0),
            *(self._rgb(self.theme.get(slot)) for slot in ("10", "11")),
        )

    def saved_color(self, parent, *path, active=True):
        # A missing optional color inherits its normal default. A second
        # declaration cannot disappear into that default or a reader's last
        # value. The scalar reader also recognizes children by local name.
        for field in path:
            if field in parent.attrib:
                return _UNRESOLVED_COLOR
            nodes = parent.iterchildren("{*}" + field)
            parent = next(nodes, None)
            if parent is None:
                return None
            if parent.tag != _NS + field or next(nodes, None) is not None:
                return _UNRESOLVED_COLOR
        return self.color(parent, active=active)

    def papers(self, fill, *, differential=False):
        pattern = _only(fill)
        if pattern is None or pattern.tag != _NS + "patternFill":
            return (_UNRESOLVED_COLOR,)  # No single pattern or a competing gradient.
        # The reader also accepts constructor aliases such as start_color
        # that could replace a valid fgColor before anyone sees the cell.
        if set(pattern.attrib) - {"patternType"} or any(
            child.tag not in {_NS + "fgColor", _NS + "bgColor"}
            for child in pattern.iterchildren(etree.Element)
        ):
            return (_UNRESOLVED_COLOR,)
        kind = pattern.get("patternType", "none")
        # Require unique declarations even for unused fields. A single
        # unused system background need not resolve to a literal RGB.
        front = self.saved_color(pattern, "fgColor", active=differential or kind != "none")
        back = self.saved_color(
            pattern, "bgColor", active=differential or kind not in {"none", "solid"}
        )
        if _UNRESOLVED_COLOR in (front, back):
            return (_UNRESOLVED_COLOR,)
        if kind not in {"none", "solid"}:
            # Only a constant pattern has a single known background for every run.
            return (front if front and front == back else _UNRESOLVED_COLOR,)
        # openpyxl omits the default 00000000 foreground for solid black.
        primary = (front or _BLACK) if kind == "solid" else _WHITE
        if not differential:
            return (primary,)

        # Differential fills can display either saved color. An empty solid
        # or a bare foreground without a pattern can also leave the original
        # paper in place. Resolve that alternative at the cell using the style.
        paints = [back if kind == "none" and back else primary]
        if any(isinstance(c, _PaletteColor) for c in (front, back)) or (
            back is None and (kind != "solid" or front is None)
        ):
            paints.append(None)
        paints.extend(color for color in (front, back) if color is not None)
        return tuple(dict.fromkeys(paints))

    def run_colors(self, value):
        return frozenset(
            ink
            for run in value.iterchildren(_NS + "r")
            if run.findtext(_NS + "t") and (ink := self.saved_color(run, "rPr", "color"))
        )


@lru_cache(maxsize=1024)
def _channels(color):
    rgb, tint = color
    channels = tuple(x / 255 for x in bytes.fromhex(rgb))
    if tint:
        # Apply the saved tint to HLS lightness before measuring contrast.
        h, lightness, s = colorsys.rgb_to_hls(*channels)
        lightness += tint * (lightness if tint < 0 else 1 - lightness)
        channels = colorsys.hls_to_rgb(h, lightness, s)
    return channels


def _brightness(channels):
    def linear(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b = map(linear, channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@lru_cache(maxsize=1024)
def _paper_bounds(colors):
    # Enclose every intermediate RGB color, without evaluating thresholds.
    # Checking only the stops misses ink hidden in the middle of a ramp.
    channels = list(zip(*map(_channels, colors), strict=True))
    return _brightness(map(min, channels)), _brightness(map(max, channels))


def _readings(color, fallback):
    if isinstance(color, _PaletteColor):
        return (color.saved, fallback)
    return (color,)


def color_marker(inks, background, graphic=()):
    if not background or _UNRESOLVED_COLOR in (background, *graphic):
        return COLOR
    # A numeric bar or scale has no single foreground or paper fallback.
    if any(isinstance(stop, _PaletteColor) for stop in graphic):
        return COLOR
    for paper in _readings(background, _WHITE):
        low, high = _paper_bounds((paper, *graphic))
        for ink in inks:
            if ink == _UNRESOLVED_COLOR:
                return COLOR
            if not ink:
                continue
            for paint in _readings(ink, _BLACK):
                a = _brightness(_channels(paint))
                b = min(max(a, low), high)
                if (max(a, b) + 0.05) / (min(a, b) + 0.05) < 3:
                    return COLOR
    return None


@dataclass(frozen=True, slots=True)
class Display:
    """One applicable section. A finite precision must retain all significant decimals."""

    marker: str | None = None
    ink: tuple[str, float] | None = None
    places: int | None = None
    temporal: tuple[str, int] | None = None  # value kind and smallest displayed unit in ms


_PLAIN = Display()
_UNSUPPORTED = Display(FORMAT)
_DEFAULT_FORMAT = (_PLAIN,) * 4
_INVALID_FORMAT = (_UNSUPPORTED,) * 4
_NAMED_INKS = {
    "black": _BLACK,
    "blue": ("0000FF", 0.0),
    "cyan": ("00FFFF", 0.0),
    "green": ("00FF00", 0.0),
    "magenta": ("FF00FF", 0.0),
    "red": ("FF0000", 0.0),
    "yellow": ("FFFF00", 0.0),
}


@dataclass(frozen=True, slots=True)
class CellStyle:
    marker: str | None = None
    background: _Paint | None = _WHITE
    ink: _Paint | None = _BLACK
    sections: tuple[Display, ...] = _DEFAULT_FORMAT


DEFAULT_STYLES = (CellStyle(),)


@dataclass(frozen=True, slots=True)
class ConditionalStyle:
    """Any conditional override needs the original cell, including its rich text."""

    ink: _Paint | None = None
    backgrounds: tuple[_Paint | None, ...] = ()
    sections: tuple[Display, ...] | None = None
    graphic: tuple[_Paint, ...] = ()


@dataclass(frozen=True, slots=True)
class WorkbookDefaults:
    """Missing cell formatting and a condition without a differential use different papers."""

    cell: CellStyle = CellStyle()
    rule: str | ConditionalStyle = ConditionalStyle(ink=_BLACK, sections=_DEFAULT_FORMAT)


@dataclass(frozen=True, slots=True)
class _StyleRef:
    font: int
    fill: int
    number_format: int
    base: int
    inherit_font: bool
    inherit_fill: bool
    inherit_format: bool
    has_font: bool
    has_format: bool
    has_fill: bool

    def readings(self, parent, named, transparent):
        """Return whole readings. Never combine unrelated alternatives."""
        direct = self.font, self.fill, self.number_format
        if parent is None:
            return (direct,)
        inherited = (
            parent.font if self.inherit_font else self.font,
            parent.fill if self.inherit_fill else self.fill,
            parent.number_format if self.inherit_format else self.number_format,
        )
        if named:
            # A named style can show the saved indexes despite apply*=0.
            # Missing indexes and a transparent fill can expose the base.
            rendered = (
                self.font if self.has_font else parent.font,
                self.fill if self.has_fill and self.fill not in transparent else parent.fill,
                self.number_format if self.has_format else parent.number_format,
            )
        else:
            # A cellStyleXf without a cellStyle binding can instead fall
            # back to the default for disabled or unspecified fields.
            rendered = (
                0 if self.inherit_font else self.font,
                0 if self.inherit_fill else self.fill,
                0 if self.inherit_format else self.number_format,
            )
        return dict.fromkeys((inherited, direct, rendered))

    @classmethod
    def from_xf(cls, xf):
        # These references are attributes. A same-named child can overwrite
        # an attribute during decoding and point at an unrelated style.
        refs = xf.iterchildren("{*}fontId", "{*}fillId", "{*}numFmtId", "{*}xfId")
        if next(refs, None) is not None:
            raise ValueError("ambiguous workbook style references")

        def inherits(index, flag):
            # A missing application flag is normal for an explicit index.
            # An empty or unrecognized flag cannot rule out inheritance.
            return index not in xf.attrib or xf.get(flag) not in {None, "1", "true", "True"}

        return cls(
            font=int(xf.get("fontId", 0)),
            fill=int(xf.get("fillId", 0)),
            number_format=int(xf.get("numFmtId", 0)),
            base=int(xf.get("xfId", 0)),
            inherit_font=inherits("fontId", "applyFont"),
            inherit_fill=inherits("fillId", "applyFill"),
            inherit_format=inherits("numFmtId", "applyNumberFormat"),
            has_font="fontId" in xf.attrib,
            has_format="numFmtId" in xf.attrib,
            has_fill="fillId" in xf.attrib,
        )


# Quoted, escaped and fill characters cannot separate sections or stand for text.
_TOKEN = re.compile(r'"[^"]*"|\\.|_.|\*.|\[[^]]*\]|.', re.S)
_MIXED_DATE = re.compile(r"(?:[ymdhs /:,.-]|\[(?:h{1,2}|m{1,2}|s{1,2})\]|am/pm|a/p)+0*@")
_DECIMAL = re.compile(r"[0#]+(?:,[0#]{3})*(?:\.[0#]+)?")

# A weekday cannot stand in for the day number, nor a month initial for
# the month. Restrict minutes to the clock part, separate from months.
_SEP = r'(?:[ ./-]|\\[ ./-]|"[ ./-]")'
_MONTH = rf"{_SEP}m{{1,4}}{_SEP}"
_CALENDAR = (
    r"(?:dddd?,? )?(?:"
    rf"(?:yyyy|yy){_MONTH}dd?"
    rf"|dd?{_MONTH}(?:yyyy|yy)"
    rf"|m{{1,4}}{_SEP}dd?,?{_SEP}(?:yyyy|yy)"
    r"|(?:yyyy|yy)mmdd|(?:mmdd|ddmm)(?:yyyy|yy)"
    r'|(?:yyyy|yy)(?:年|"年")mm?(?:月|"月")dd?(?:日|"日")'
    r")(?: dddd?)?"
)
_FRACTION = r"(?:\.0{1,3})?"
_SECONDS = rf"(?::ss?{_FRACTION})?"
_CLOCK = rf"hh?:mm?{_SECONDS}(?: ?(?:am/pm|a/p))?"
_ELAPSED = rf"(?:\[hh?\](?::mm?{_SECONDS})?|\[mm?\]{_SECONDS}|\[ss?\]{_FRACTION})"
_TEMPORAL = re.compile(
    rf"(?P<calendar>{_CALENDAR})(?: (?P<clock>{_CLOCK}))?"
    rf"|(?P<time>{_CLOCK})|(?P<elapsed>{_ELAPSED})"
)


def _temporal_format(match):
    if match["calendar"] and not match["clock"]:
        return "calendar", 86_400_000
    kind = "calendar" if match["calendar"] else "time" if match["time"] else "elapsed"
    clock = match["clock"] or match["time"] or match["elapsed"]
    if "s" in clock:
        places = clock.partition(".")[2].count("0")
        return kind, 10 ** (3 - places)
    return kind, 60_000 if "m" in clock else 3_600_000


def _number_section(body, ink, *, explicit_negative=False, zero=False):
    # One section automatically supplies a minus. A separate negative
    # section prints the magnitude, so it must supply its own minus.
    if explicit_negative:
        if not body.startswith("-"):
            return _UNSUPPORTED
        body = body[1:]
    if body == "general":
        return Display(ink=ink)
    if match := _TEMPORAL.fullmatch(body):
        return Display(ink=ink, temporal=_temporal_format(match))
    if _MIXED_DATE.fullmatch(body) and re.search("[ymdhs]", body):
        # In one mixed section the serial itself is displayed. A plain
        # number can survive, but a native date needs a calendar display.
        return Display(ink=ink)
    if body in {"# ?/?", "# ??/??"}:
        # Standard fractions preserve integers, but can approximate decimals.
        return Display(ink=ink, places=0)
    if not _DECIMAL.fullmatch(body) or (zero and "0" not in body):
        return _UNSUPPORTED
    return Display(ink=ink, places=len(body.partition(".")[2]))


def _format_marker(code):
    """Compile once per format, retaining only constant-size checks for each value type."""
    if not code:
        return _INVALID_FORMAT
    parts = []
    start = 0
    ink = None
    text = conditional = False
    for match in _TOKEN.finditer(code):
        token = match.group()
        if token == ";":
            if len(parts) == 3:
                return _INVALID_FORMAT
            parts.append((code[start : match.start()].lower(), ink, text))
            start, ink, text = match.end(), None, False
        elif token == "@":
            text = True
        elif token in {'"', "[", "]", "\\", "_", "*"}:
            return _INVALID_FORMAT
        elif token.startswith("["):
            directive = token[1:-1].strip().lower()
            if directive in _NAMED_INKS:
                if match.start() != start or ink:
                    return _INVALID_FORMAT
                ink = _NAMED_INKS[directive]
                start = match.end()
            elif directive.startswith(("<", ">", "=")):
                conditional = True
            elif directive == "white" or directive.startswith("color"):
                return _INVALID_FORMAT
    parts.append((code[start:].lower(), ink, text))

    # Ordinary numeric sections do not modify text. The fourth section
    # always governs text. A single @ is also a common text-only format.
    literal = _PLAIN
    if len(parts) == 4 or parts[-1][2]:
        body, ink, _ = parts[-1]
        if body in {"@", "general"}:
            literal = Display(ink=ink)
        elif _MIXED_DATE.fullmatch(body):
            literal = Display(TEXT_FORMAT)
        else:
            literal = _UNSUPPORTED
    if parts[0][2] and len(parts) > 1:
        return _INVALID_FORMAT
    if conditional:
        # Never evaluate predicates or guess which numeric section wins.
        return (_UNSUPPORTED,) * 3 + (literal,)
    if len(parts) == 1 and parts[0][0] == "@":
        return (_PLAIN,) * 3 + (literal,)

    positive = _number_section(*parts[0][:2])
    negative = positive
    if len(parts) > 1 and not (len(parts) == 2 and parts[1][0] == "@"):
        negative = _number_section(*parts[1][:2], explicit_negative=True)
    zero = _number_section(*parts[2 if len(parts) >= 3 else 0][:2], zero=True)
    return positive, negative, zero, literal


_BUILTINS = {index: _format_marker(code) for index, code in BUILTIN_FORMATS.items()}


@dataclass(frozen=True, slots=True)
class _TemporalValue:
    kind: str
    milliseconds: int
    also_text: bool = False


_INVALID_DATE = _TemporalValue("invalid", 0)


def _temporal_key(kind, raw, workbook, index):
    """Use the same epoch, time and elapsed-time decoding as the scalar reader."""
    try:
        if kind == "d":
            value = from_ISO8601(raw)
            serial = to_excel(value, workbook.epoch)
            # Calc drops fractional seconds on ISO timestamps even with
            # a millisecond display. The original scalar stays in the draft.
            if isinstance(value, datetime) and value.microsecond:
                return 0, 0, _INVALID_DATE
        else:
            serial = float(raw)
            value = from_excel(
                serial, workbook.epoch, timedelta=index in workbook._timedelta_formats
            )
            # The reader rounds to milliseconds. Only tolerate the decimal
            # round-trip of a stored floating-point day, not hidden precision.
            if not isclose(serial, to_excel(value, workbook.epoch), rel_tol=1e-15):
                return 0, 0, _INVALID_DATE
    except (ValueError, OverflowError):
        return 0, 0, _INVALID_DATE
    if serial < 0:
        return 1, 0, _INVALID_DATE
    # An ISO clock or duration without a date can render as literal text.
    also_text = kind == "d" and not isinstance(value, date)
    if isinstance(value, timedelta):
        temporal = _TemporalValue("elapsed", value // timedelta(milliseconds=1), also_text)
    else:
        kind = "calendar" if isinstance(value, date) else "time"
        clock = value.time() if isinstance(value, datetime) else value
        ms = 0
        if isinstance(clock, time):
            ms = ((clock.hour * 60 + clock.minute) * 60 + clock.second) * 1000
            ms += clock.microsecond // 1000
        temporal = _TemporalValue(kind, ms, also_text)
    return (0 if serial else 2), 0, temporal


def display_key(kind, raw, workbook, index):
    """Classify the native number once, before the scalar reader can round it."""
    if kind in {"s", "inlineStr", "str"}:
        return 3, 0, None
    if raw and (kind == "d" or kind == "n" and index in workbook._date_formats):
        return _temporal_key(kind, raw, workbook, index)
    if kind not in {"n", "b"} or not raw:
        return 0, 0, None
    try:
        value = Decimal(raw)
    except InvalidOperation:
        return 0, 0, None  # Invalid scalar payloads have a separate diagnostic.
    if not value.is_finite():
        return 0, 0, None
    if not value:
        return 2, 0, None
    sign, digits, exponent = value.as_tuple()
    # Ignore only insignificant trailing zeroes. Decimal.normalize() can
    # round the stored digits to the ambient decimal context precision.
    for digit in reversed(digits):
        if digit or exponent >= 0:
            break
        exponent += 1
    return sign, max(0, -exponent), None


def display_marker(style, key, runs, change=ConditionalStyle()):
    section, places, temporal = key
    sections = change.sections or style.sections
    display = sections[section]
    literal = sections[3] if temporal and temporal.also_text else _PLAIN
    if display.marker:
        return display.marker
    if literal.marker:
        return literal.marker
    if display.temporal:
        kind, unit = display.temporal
        if not temporal or temporal.kind != kind or temporal.milliseconds % unit:
            return FORMAT
    elif temporal:
        if not temporal.also_text or display.places is not None:
            return FORMAT
    elif display.places is not None and display.places < places:
        return FORMAT
    papers = change.backgrounds or (None,)
    # Color scales and data bars cover numbers, including serial dates.
    graphic = change.graphic if section != 3 else ()
    inks = (change.ink or style.ink, display.ink, literal.ink, *runs)
    for paper in papers:
        if color_marker(inks, style.background if paper is None else paper, graphic):
            return COLOR
    return None


def struck(node):
    # Repeated strike declarations must not collapse to the last decoded flag.
    return any(mark.get("val") not in _FALSE for mark in node.iter(_NS + "strike", _X14 + "strike"))


def _graphic_colors(node, colors):
    """Keep a bounded set of possible paints for a single saved graphic."""
    paints = []
    for graphic in node.iter(
        _NS + "dataBar", _X14 + "dataBar", _NS + "colorScale", _X14 + "colorScale"
    ):
        if paints:
            return (_UNRESOLVED_COLOR,)
        if graphic.tag == _X14 + "dataBar":
            names = (_X14 + "fillColor", _X14 + "negativeFillColor")
            minimum, maximum = 1, 2
        elif graphic.tag == _NS + "dataBar":
            names = (_NS + "color",)
            minimum = maximum = 1
        else:
            names = (_NS + "color", _X14 + "color")
            minimum, maximum = 2, 3
        for child in graphic.iterchildren(*names):
            if len(paints) == maximum:
                return (_UNRESOLVED_COLOR,)
            paints.append(colors.color(child))
        if len(paints) < minimum:
            return (_UNRESOLVED_COLOR,)
    return tuple(paints)


def _competing_format_fields(fmt):
    # Like the xf references, the format definition uses attributes. The
    # scalar reader can replace either one from a same-named child.
    return next(fmt.iterchildren("{*}numFmtId", "{*}formatCode"), None) is not None


def differential_marker(node, colors):
    if struck(node):
        return STRIKE
    for tag, label in (("dataBar", "data bar"), ("iconSet", "icon set")):
        for graphic in node.iter(_NS + tag, _X14 + tag):
            if graphic.get("showValue", "1").strip().lower() in {"0", "false"}:
                return f"{label} hides the value"
    sections = ink = None
    papers = ()
    for fmt in node.iter(_NS + "numFmt", _X14 + "numFmt"):
        if sections is not None or _competing_format_fields(fmt):
            return FORMAT
        sections = _format_marker(fmt.get("formatCode"))
        if sections == _INVALID_FORMAT:
            return FORMAT
    for style in node.iter(_NS + "dxf", _X14 + "dxf"):
        if ink or papers:
            return COLOR
        ink = colors.saved_color(style, "font", "color")
        fills = style.findall("{*}fill")
        if len(fills) > 1 or (fills and fills[0].tag != _NS + "fill"):
            return COLOR
        if fills:
            papers = colors.papers(fills[0], differential=True)
    paints = _graphic_colors(node, colors)
    if ink or papers or sections is not None or paints:
        return ConditionalStyle(ink, papers, sections, paints)
    return None


def _entries(table, name):
    # Some reader collections consume every child by position, including
    # foreign entries that the native namespace filter would skip.
    for entry in table.iterchildren(etree.Element):
        if entry.tag != _NS + name:
            raise ValueError("ambiguous workbook style references")
        yield entry


def _check_palette(table):
    palettes = table.findall("{*}indexedColors")
    if not palettes:
        return
    if len(palettes) != 1 or palettes[0].tag != _NS + "indexedColors":
        raise ValueError("ambiguous workbook palette")
    for entry in _entries(palettes[0], "rgbColor"):
        if (
            set(entry.attrib) != {"rgb"}
            or next(entry.iterchildren(etree.Element), None) is not None
        ):
            raise ValueError("ambiguous workbook palette")


def style_markers(tables, count, colors):
    """Keep native indexes. The library rebases format IDs and merges named styles."""
    formats = {}
    fonts = []
    fills = []
    transparent = set()
    named = set()
    normal = []
    bases = []
    cells = []
    differential = []
    seen = set()
    for table in tables:
        if not table.tag.startswith(_NS) or table.tag in seen:
            raise ValueError("ambiguous workbook style table")
        seen.add(table.tag)
        if table.tag == _NS + "colors":
            _check_palette(table)
        elif table.tag == _NS + "numFmts":
            for fmt in _entries(table, "numFmt"):
                if _competing_format_fields(fmt):
                    raise ValueError("ambiguous workbook number format")
                index = int(fmt.get("numFmtId"))
                formats[index] = (
                    _INVALID_FORMAT if index in formats else _format_marker(fmt.get("formatCode"))
                )
        elif table.tag == _NS + "fonts":
            for font in _entries(table, "font"):
                ink = colors.saved_color(font, "color") or _BLACK
                fonts.append((struck(font), ink))
        elif table.tag == _NS + "fills":
            for fill in _entries(table, "fill"):
                pattern = fill.find(_NS + "patternFill")
                if pattern is not None and pattern.get("patternType", "none") == "none":
                    transparent.add(len(fills))
                fills.append(colors.papers(fill)[0])
        elif table.tag == _NS + "cellStyles":
            for style in _entries(table, "cellStyle"):
                if style.find("{*}xfId") is not None:
                    raise ValueError("ambiguous named style reference")
                index = int(style.get("xfId"))
                named.add(index)
                # A localized or renamed Normal style can still be built-in zero.
                if int(style.get("builtinId", -1)) == 0:
                    normal.append(index)
        elif table.tag == _NS + "dxfs":
            for dxf in _entries(table, "dxf"):
                differential.append(differential_marker(dxf, colors))
        else:
            target = bases if table.tag == _NS + "cellStyleXfs" else cells
            target.extend(_StyleRef.from_xf(xf) for xf in _entries(table, "xf"))

    def marker(style):
        if not 0 <= style.font < len(fonts):
            return "invalid font reference"
        if (style.fill or fills) and not 0 <= style.fill < len(fills):
            return "invalid fill reference"
        if fonts[style.font][0]:
            return STRIKE
        return None

    def resolve(font, fill, fmt):
        background = fills[fill] if fills else _WHITE
        ink = fonts[font][1]
        sections = formats.get(fmt, _BUILTINS.get(fmt, _INVALID_FORMAT))
        # Fully obscured styles also apply to unpopulated parts of a
        # merged scope band. No cell payload exists to inspect there.
        reason = FORMAT if sections == _INVALID_FORMAT else color_marker((ink,), background)
        return CellStyle(reason, background, ink, sections)

    def defaults():
        if not normal:
            return WorkbookDefaults()
        if len(normal) != 1 or not 0 <= normal[0] < len(bases):
            reason = "ambiguous default style"
            return WorkbookDefaults(CellStyle(reason), reason)
        base = bases[normal[0]]
        reason = marker(base)
        if not reason and ((base.inherit_font and base.font) or (base.inherit_fill and base.fill)):
            reason = COLOR
        if not reason and base.inherit_format and base.number_format:
            reason = FORMAT
        if reason:
            return WorkbookDefaults(CellStyle(reason), reason)
        style = resolve(base.font, base.fill, base.number_format)
        # A rule can use the built-in font over the existing cell paper,
        # even where an unstyled cell would start on a white background.
        papers = () if not fills or base.fill in transparent else (None, style.background)
        return WorkbookDefaults(style, ConditionalStyle(style.ink, papers, style.sections))

    if not cells:
        # A workbook without a style table uses the reader's default style.
        return (DEFAULT_STYLES,) * count, tuple(differential), defaults()
    if len(cells) != count:
        raise ValueError("ambiguous workbook style references")
    inherited = [marker(base) for base in bases]
    markers = []
    for cell in cells:
        base = cell.base
        invalid = (bases or base) and not 0 <= base < len(bases)
        if invalid:
            reason = "invalid base style reference"
        else:
            reason = marker(cell) or (inherited[base] if bases else None)
        if reason:
            markers.append((CellStyle(reason),))
            continue
        indexes = cell.readings(bases[base] if bases else None, base in named, transparent)
        markers.append(tuple(dict.fromkeys(resolve(*entry) for entry in indexes)))
    return tuple(markers), tuple(differential), defaults()
