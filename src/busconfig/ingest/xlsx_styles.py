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
from openpyxl.xml.constants import SHEET_MAIN_NS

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


def _theme_colors(theme):
    """Only use literal RGB or the saved system color. Never consult the host."""
    if not theme:
        return {}
    drawing = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    root = etree.fromstring(theme, parser=etree.XMLParser(resolve_entities=False, no_network=True))
    scheme = root.find(f"{drawing}themeElements/{drawing}clrScheme")
    if scheme is None:
        return {}
    slots = ("lt1", "dk1", "lt2", "dk2", *(f"accent{i}" for i in range(1, 7)), "hlink", "folHlink")
    colors = {}
    for index, slot in enumerate(slots):
        rgb = scheme.find(f"{drawing}{slot}/{drawing}srgbClr")
        system = scheme.find(f"{drawing}{slot}/{drawing}sysClr")
        if rgb is not None:
            colors[str(index)] = rgb.get("val")
        elif system is not None:
            colors[str(index)] = system.get("lastClr")
    return colors


class WorkbookColors:
    """Compare saved cell colors, not arbitrary appearance or revision status."""

    def __init__(self, workbook):
        self.indexed = workbook._colors
        self.theme = _theme_colors(workbook.loaded_theme)

    def color(self, node):
        if node is None:
            return None
        rgb = node.get("rgb")
        if "theme" in node.attrib:
            rgb = self.theme.get(node.get("theme"))
        elif "indexed" in node.attrib:
            index = int(node.get("indexed"))
            rgb = self.indexed[index] if 0 <= index < len(self.indexed) else None
        return self._rgb(rgb, node.get("tint", 0))

    @staticmethod
    def _rgb(rgb, tint=0):
        if rgb and re.fullmatch(r"(?:[0-9a-f]{2})?[0-9a-f]{6}", rgb, re.I):
            # Excel cell colors have no alpha channel. Writers use both 00 and FF.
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

    def background(self, fill, *, differential=False):
        if fill is None:
            return _WHITE
        pattern = fill.find(_NS + "patternFill")
        if pattern is None:
            return _UNRESOLVED_COLOR  # No single paper color for a gradient.
        kind = pattern.get("patternType", "none")
        if differential and kind == "none" and pattern.find(_NS + "bgColor") is not None:
            return self.color(pattern.find(_NS + "bgColor"))
        if kind == "none":
            return _WHITE
        if kind == "solid":
            # openpyxl omits the default 00000000 foreground for solid black.
            foreground = pattern.find(_NS + "fgColor")
            return _BLACK if foreground is None else self.color(foreground)
        # Only a constant pattern has a single known background for every run.
        front = self.color(pattern.find(_NS + "fgColor"))
        back = self.color(pattern.find(_NS + "bgColor"))
        return front if front and front == back else _UNRESOLVED_COLOR

    def conditional_papers(self, fill):
        # A differential fill can display its background color even when
        # marked solid. Check each saved possibility separately. They are
        # alternative paints, not a scale interpolating between them.
        primary = self.background(fill, differential=True)
        pattern = fill.find(_NS + "patternFill")
        if pattern is None or pattern.get("patternType", "none") not in {"none", "solid"}:
            return (primary,)
        paints = [primary]
        # A differential can apply its font while leaving the original
        # paper in place. A solid without any saved paint and a bare
        # foreground with no pattern both do this in the offline viewer.
        # Resolve this alternative at each use of the shared style.
        if pattern.find(_NS + "bgColor") is None and (
            pattern.get("patternType") != "solid" or pattern.find(_NS + "fgColor") is None
        ):
            paints.append(None)
        for name in ("fgColor", "bgColor"):
            nodes = pattern.findall(_NS + name)
            if len(nodes) > 1:
                return (_UNRESOLVED_COLOR,)
            if nodes:
                paints.append(self.color(nodes[0]))
        return tuple(dict.fromkeys(paints))

    def run_colors(self, value):
        return frozenset(
            self.color(color)
            for run in value.iterchildren(_NS + "r")
            if run.findtext(_NS + "t")
            for color in run.iterfind(f"{_NS}rPr/{_NS}color")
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


def color_marker(inks, background, graphic=()):
    if not background or _UNRESOLVED_COLOR in (background, *graphic):
        return COLOR
    low, high = _paper_bounds((background, *graphic))
    for ink in inks:
        if ink == _UNRESOLVED_COLOR:
            return COLOR
        if ink:
            a = _brightness(_channels(ink))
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
    background: tuple[str, float] | None = _WHITE
    ink: tuple[str, float] | None = _BLACK
    sections: tuple[Display, ...] = _DEFAULT_FORMAT


@dataclass(frozen=True, slots=True)
class ConditionalStyle:
    """Any conditional override needs the original cell, including its rich text."""

    ink: tuple[str, float] | None = None
    backgrounds: tuple[tuple[str, float] | None, ...] = ()
    sections: tuple[Display, ...] | None = None
    graphic: tuple[tuple[str, float], ...] = ()


@dataclass(frozen=True, slots=True)
class _StyleRef:
    font: int
    fill: int
    number_format: int
    base: int
    inherit_font: bool
    inherit_fill: bool
    inherit_format: bool

    @classmethod
    def from_xf(cls, xf):
        return cls(
            font=int(xf.get("fontId", 0)),
            fill=int(xf.get("fillId", 0)),
            number_format=int(xf.get("numFmtId", 0)),
            base=int(xf.get("xfId", 0)),
            inherit_font="fontId" not in xf.attrib or xf.get("applyFont") in _FALSE,
            inherit_fill="fillId" not in xf.attrib or xf.get("applyFill") in _FALSE,
            inherit_format="numFmtId" not in xf.attrib or xf.get("applyNumberFormat") in _FALSE,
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
        if sections is not None:
            return FORMAT
        sections = _format_marker(fmt.get("formatCode"))
        if sections == _INVALID_FORMAT:
            return FORMAT
    for style in node.iter(_NS + "dxf", _X14 + "dxf"):
        if ink or papers:
            return COLOR
        ink = colors.color(style.find(f"{_NS}font/{_NS}color"))
        fills = style.findall(_NS + "fill")
        if len(fills) > 1:
            return COLOR
        if fills:
            papers = colors.conditional_papers(fills[0])
    paints = _graphic_colors(node, colors)
    if ink or papers or sections is not None or paints:
        return ConditionalStyle(ink, papers, sections, paints)
    return None


def style_markers(tables, count, colors):
    """Keep native indexes. The library rebases format IDs and merges named styles."""
    formats = {}
    fonts = []
    fills = []
    bases = []
    cells = []
    differential = []
    seen = set()
    for table in tables:
        if table.getparent().tag != _NS + "styleSheet":
            continue
        if table.tag in seen:
            raise ValueError("ambiguous workbook style table")
        seen.add(table.tag)
        if table.tag == _NS + "numFmts":
            for fmt in table.iterchildren(_NS + "numFmt"):
                index = int(fmt.get("numFmtId"))
                formats[index] = (
                    _INVALID_FORMAT if index in formats else _format_marker(fmt.get("formatCode"))
                )
        elif table.tag == _NS + "fonts":
            for font in table.iterchildren(_NS + "font"):
                native = font.find(_NS + "color")
                ink = _BLACK if native is None else colors.color(native)
                fonts.append((struck(font), ink))
        elif table.tag == _NS + "fills":
            fills.extend(colors.background(fill) for fill in table.iterchildren(_NS + "fill"))
        elif table.tag == _NS + "dxfs":
            for dxf in table.iterchildren(_NS + "dxf"):
                differential.append(differential_marker(dxf, colors))
        else:
            target = bases if table.tag == _NS + "cellStyleXfs" else cells
            target.extend(_StyleRef.from_xf(xf) for xf in table.iterchildren(_NS + "xf"))

    def marker(style):
        if not 0 <= style.font < len(fonts):
            return "invalid font reference"
        if (style.fill or fills) and not 0 <= style.fill < len(fills):
            return "invalid fill reference"
        if fonts[style.font][0]:
            return STRIKE
        return None

    if not cells:
        # A workbook without a style table uses the reader's default style.
        return (CellStyle(),) * count, tuple(differential)
    if len(cells) != count:
        raise ValueError("ambiguous workbook style references")
    inherited = [marker(base) for base in bases]
    markers = []
    for cell in cells:
        font, fill, base = cell.font, cell.fill, cell.base
        fmt = cell.number_format
        parent = None
        if inherited or base:
            if not 0 <= base < len(inherited):
                parent = "invalid base style reference"
            else:
                parent = inherited[base]
                if cell.inherit_font:
                    font = bases[base].font
                if cell.inherit_fill:
                    fill = bases[base].fill
                if cell.inherit_format:
                    fmt = bases[base].number_format
        reason = marker(cell) or parent
        if reason:
            markers.append(CellStyle(reason))
        else:
            background = fills[fill] if fills else _WHITE
            reason = color_marker((fonts[font][1],), background)
            sections = formats.get(fmt, _BUILTINS.get(fmt, _INVALID_FORMAT))
            # Fully obscured styles also apply to unpopulated parts of a
            # merged scope band. No cell payload exists to inspect there.
            if sections == _INVALID_FORMAT:
                reason = FORMAT
            markers.append(CellStyle(reason, background, fonts[font][1], sections))
    return tuple(markers), tuple(differential)
