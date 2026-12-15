"""Native style visibility checks shared by order and knowledge workbooks."""

import re
from dataclasses import dataclass
from functools import lru_cache
from itertools import chain

from lxml import etree
from openpyxl.styles.numbers import BUILTIN_FORMATS_MAX_SIZE, BUILTIN_FORMATS_REVERSE
from openpyxl.xml.constants import SHEET_MAIN_NS

_NS = f"{{{SHEET_MAIN_NS}}}"
_X14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
STRIKE = "strikethrough"
FORMAT = "number format may obscure the value"
TEXT_FORMAT = "date format may change the text"
COLOR = "font color may obscure the value"
_WHITE = ("FFFFFF", 0.0)
_BLACK = ("000000", 0.0)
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
        if rgb and re.fullmatch(r"(?:[0-9a-f]{2})?[0-9a-f]{6}", rgb, re.I):
            # Excel cell colors have no alpha channel. Writers use both 00 and FF.
            return rgb[-6:].upper(), float(node.get("tint", 0))
        return None

    def background(self, fill, *, differential=False):
        if fill is None:
            return _WHITE
        pattern = fill.find(_NS + "patternFill")
        if pattern is None:
            return None  # No single color to compare on a gradient.
        kind = pattern.get("patternType", "none")
        if differential and kind == "none" and pattern.find(_NS + "bgColor") is not None:
            return self.color(pattern.find(_NS + "bgColor"))
        if kind == "none":
            return _WHITE
        if kind == "solid":
            # openpyxl omits the default 00000000 foreground for solid black.
            foreground = pattern.find(_NS + "fgColor")
            return _BLACK if foreground is None else self.color(foreground)
        return None

    def run_colors(self, value):
        return frozenset(
            self.color(color)
            for run in value.iterchildren(_NS + "r")
            if run.findtext(_NS + "t")
            for color in run.iterfind(f"{_NS}rPr/{_NS}color")
        )


@lru_cache(maxsize=1024)
def _luminance(rgb):
    def linear(channel):
        x = channel / 255
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b = map(linear, bytes.fromhex(rgb))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def color_marker(inks, background):
    if not background:
        return None
    for ink in inks:
        if ink == background:
            return COLOR
        if ink and not (ink[1] or background[1]):
            # Local review policy for known solid pairs. Do not guess a tint.
            a, b = _luminance(ink[0]), _luminance(background[0])
            if (max(a, b) + 0.05) / (min(a, b) + 0.05) < 3:
                return COLOR
    return None


@dataclass(frozen=True, slots=True)
class CellStyle:
    marker: str | None = None
    background: tuple[str, float] | None = _WHITE
    ink: tuple[str, float] | None = _BLACK


@dataclass(frozen=True, slots=True)
class PartialColor:
    """A conditional rule supplies just one side of the pair."""

    ink: tuple[str, float] | None
    background: tuple[str, float] | None


@dataclass(frozen=True, slots=True)
class _StyleRef:
    font: int
    fill: int
    number_format: int
    base: int
    inherit_font: bool
    inherit_fill: bool

    @classmethod
    def from_xf(cls, xf):
        return cls(
            font=int(xf.get("fontId", 0)),
            fill=int(xf.get("fillId", 0)),
            number_format=int(xf.get("numFmtId", 0)),
            base=int(xf.get("xfId", 0)),
            inherit_font="fontId" not in xf.attrib or xf.get("applyFont") in _FALSE,
            inherit_fill="fillId" not in xf.attrib or xf.get("applyFill") in _FALSE,
        )


# Quoted and escaped characters cannot supply a value or separate sections.
_TOKEN = re.compile(r'"[^"]*"|\\.|_.|\*.|\[[^]]*\]|General|.', re.I | re.S)


def _format_marker(code):
    """Require a value placeholder in each section. Never evaluate conditions."""
    if not code:
        return FORMAT
    if code in BUILTIN_FORMATS_REVERSE:
        return None
    section = 1
    optional = []
    conditional = False
    mixed_date = False
    numeric = date = text = literal = required = False
    tokens = (match.group() for match in _TOKEN.finditer(code))
    for token in chain(tokens, (";",)):
        if token == ";":
            # A date and @ in the same section can prefix a literal identifier
            # with date tokens. Keep the ordinary numeric date interpretation.
            if section > 4 or (section == 4 and (not text or numeric or date)):
                return FORMAT
            if not (numeric or date or text) or (text and not date and (literal or numeric)):
                return FORMAT
            mixed_date |= text and date
            # An optional digit can disappear at zero. A text placeholder
            # in the numeric zero section can also render a blank cell.
            optional.append(not (required or date) and (numeric or section == 3))
            section += 1
            numeric = date = text = literal = required = False
        elif token.casefold() in {"general", "@"}:
            if text:
                return FORMAT
            text = True
            required = token != "@"
        elif token in "0#?":
            numeric = True
            required |= token == "0"
        elif re.match(r"\[\s*[<>=]", token):
            conditional = True
        elif token in "ymdhsYMDHS" or re.fullmatch(r"\[([hms])\1?\]", token, re.I):
            date = True
        elif token in {'"', "[", "]", "\\", "_", "*"}:
            return FORMAT
        elif re.fullmatch(r"\[\s*(?:white|color\s*\d+)\s*\]", token, re.I):
            # White can erase a value on a normal sheet. Color indexes
            # depend on a workbook palette that this profile does not resolve.
            return FORMAT
        elif re.fullmatch(r"\[(?:black|blue|cyan|green|magenta|red|yellow)\]", token, re.I):
            continue
        elif not token.startswith("_") and token.strip():
            # A currency tag can add a visible prefix or suffix to text.
            literal = True
    # With one or two sections zero uses the first. Otherwise it uses
    # the third. A conditional format can divert it to any numeric section.
    hides_zero = any(optional[:3]) if conditional else optional[2 if len(optional) >= 3 else 0]
    if hides_zero:
        return FORMAT
    return TEXT_FORMAT if mixed_date else None


def struck(node):
    # Repeated strike declarations must not collapse to the last decoded flag.
    return any(mark.get("val") not in _FALSE for mark in node.iter(_NS + "strike", _X14 + "strike"))


def differential_marker(node, colors):
    if struck(node):
        return STRIKE
    mixed = None
    for fmt in node.iter(_NS + "numFmt", _X14 + "numFmt"):
        marker = _format_marker(fmt.get("formatCode"))
        if marker == FORMAT:
            return marker
        mixed = marker or mixed
    for tag, label in (("dataBar", "data bar"), ("iconSet", "icon set")):
        for graphic in node.iter(_NS + tag, _X14 + tag):
            if graphic.get("showValue", "1").strip().lower() in {"0", "false"}:
                return f"{label} hides the value"
    for style in node.iter(_NS + "dxf", _X14 + "dxf"):
        ink = colors.color(style.find(f"{_NS}font/{_NS}color"))
        fill = style.find(_NS + "fill")
        paper = colors.background(fill, differential=True) if fill is not None else None
        if ink and paper:
            if color_marker((ink,), paper):
                return COLOR
        elif ink or paper:
            if mixed:
                return COLOR
            mixed = PartialColor(ink, paper)
    return mixed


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
                    FORMAT if index in formats else _format_marker(fmt.get("formatCode"))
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
        fmt = style.number_format
        return formats.get(fmt, None if 0 <= fmt < BUILTIN_FORMATS_MAX_SIZE else FORMAT)

    if not cells:
        # A workbook without a style table uses the reader's default style.
        return (CellStyle(),) * count, tuple(differential)
    if len(cells) != count:
        raise ValueError("ambiguous workbook style references")
    inherited = [marker(base) for base in bases]
    markers = []
    for cell in cells:
        font, fill, base = cell.font, cell.fill, cell.base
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
        reason = marker(cell)
        if reason in {None, TEXT_FORMAT}:
            reason = parent or reason
        if reason and reason != TEXT_FORMAT:
            markers.append(CellStyle(reason))
        else:
            background = fills[fill] if fills else _WHITE
            reason = color_marker((fonts[font][1],), background) or reason
            markers.append(CellStyle(reason, background, fonts[font][1]))
    return tuple(markers), tuple(differential)
