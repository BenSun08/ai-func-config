"""Native style visibility checks shared by order and knowledge workbooks."""

import re
from itertools import chain

from openpyxl.styles.numbers import BUILTIN_FORMATS_MAX_SIZE, BUILTIN_FORMATS_REVERSE
from openpyxl.xml.constants import SHEET_MAIN_NS

_NS = f"{{{SHEET_MAIN_NS}}}"
_X14 = "{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}"
STRIKE = "strikethrough"
FORMAT = "number format may obscure the value"

# Quoted and escaped characters cannot supply a value or separate sections.
_TOKEN = re.compile(r'"[^"]*"|\\.|_.|\*.|\[[^]]*\]|General|.', re.I | re.S)


def _obscures(code):
    """Require a value placeholder in each section. Never evaluate conditions."""
    if not code:
        return True
    if code in BUILTIN_FORMATS_REVERSE:
        return False
    section = 1
    optional = []
    conditional = False
    numeric = date = text = literal = required = False
    tokens = (match.group() for match in _TOKEN.finditer(code))
    for token in chain(tokens, (";",)):
        if token == ";":
            # A fourth section must preserve text. Some ordinary date formats
            # end in @, such as yy/mm/dd@, without declaring a text section.
            if section > 4 or (section == 4 and (not text or numeric or date)):
                return True
            if not (numeric or date or text) or (text and not date and (literal or numeric)):
                return True
            # An optional digit can disappear at zero. A text placeholder
            # in the numeric zero section can also render a blank cell.
            optional.append(not (required or date) and (numeric or section == 3))
            section += 1
            numeric = date = text = literal = required = False
        elif token.casefold() in {"general", "@"}:
            if text:
                return True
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
            return True
        elif re.fullmatch(r"\[\s*(?:white|color\s*\d+)\s*\]", token, re.I):
            # White can erase a value on a normal sheet. Color indexes
            # depend on a workbook palette that this profile does not resolve.
            return True
        elif re.fullmatch(r"\[(?:black|blue|cyan|green|magenta|red|yellow)\]", token, re.I):
            continue
        elif not token.startswith("_") and token.strip():
            # A currency tag can add a visible prefix or suffix to text.
            literal = True
    # With one or two sections zero uses the first. Otherwise it uses
    # the third. A conditional format can divert it to any numeric section.
    return any(optional[:3]) if conditional else optional[2 if len(optional) >= 3 else 0]


def struck(node):
    # Repeated strike declarations must not collapse to the last decoded flag.
    return any(
        mark.get("val") not in {"0", "false", "False"}
        for mark in node.iter(_NS + "strike", _X14 + "strike")
    )


def differential_marker(node):
    if struck(node):
        return STRIKE
    if any(_obscures(fmt.get("formatCode")) for fmt in node.iter(_NS + "numFmt", _X14 + "numFmt")):
        return FORMAT
    return None


def style_markers(tables, count):
    """Keep native indexes. The library rebases format IDs and merges named styles."""
    formats = {}
    fonts = []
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
                formats[index] = index in formats or _obscures(fmt.get("formatCode"))
        elif table.tag == _NS + "fonts":
            fonts.extend(struck(font) for font in table.iterchildren(_NS + "font"))
        elif table.tag == _NS + "dxfs":
            differential.extend(differential_marker(dxf) for dxf in table.iterchildren(_NS + "dxf"))
        else:
            target = bases if table.tag == _NS + "cellStyleXfs" else cells
            for xf in table.iterchildren(_NS + "xf"):
                target.append(tuple(int(xf.get(key, 0)) for key in ("fontId", "numFmtId", "xfId")))

    def marker(style):
        font, fmt, _ = style
        if not 0 <= font < len(fonts):
            return "invalid font reference"
        if fonts[font]:
            return STRIKE
        if formats.get(fmt, not 0 <= fmt < BUILTIN_FORMATS_MAX_SIZE):
            return FORMAT
        return None

    if not cells:
        # A workbook without a style table uses the reader's default style.
        return (None,) * count, tuple(differential)
    if len(cells) != count:
        raise ValueError("ambiguous workbook style references")
    inherited = [marker(base) for base in bases]
    markers = []
    for cell in cells:
        base = cell[2]
        parent = None
        if inherited or base:
            if not 0 <= base < len(inherited):
                parent = "invalid base style reference"
            else:
                parent = inherited[base]
        markers.append(marker(cell) or parent)
    return tuple(markers), tuple(differential)
