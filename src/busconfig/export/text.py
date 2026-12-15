"""Lossless cell storage within Excel's character and row height limits."""

import json
import re
from unicodedata import east_asian_width

from busconfig.export.columns import EVIDENCE, SHEETS
from busconfig.export.report import Report
from busconfig.persistence.records import Conflict

# Protect XML-incompatible controls and Excel escape sequences. User text
# cannot pose as a continuation pointer or as encoded text.
_UNSAFE = re.compile(r"[\x00-\x09\x0b-\x1f\ufffe\uffff]|_x[0-9a-f]{4}_|~J~|\[T-", re.I)
_START = 0x10000


def encode(text):
    # At least 15 breaks already exceed a display cell. With short
    # lines the height limit would multiply rows across the whole sheet.
    # The same reversible JSON encoding preserves every line break.
    breaks = text.count("\n")
    dense = breaks >= 15 and breaks * 8 >= len(text)
    if not text or dense or _UNSAFE.search(text):
        value = json.dumps(text, ensure_ascii=False)
        for char in ("_", "\ufffe", "\uffff"):
            value = value.replace(char, f"\\u{ord(char):04x}")
        return "~J~" + value
    return text


def units(char):
    if ord(char) >= _START or east_asian_width(char) in ("W", "F"):
        return 2
    return 1


def wrapped(value, width):
    if not isinstance(value, str):
        return 1
    space = max(5, int((width - 2) * 0.83))
    return sum(max(1, (sum(map(units, line)) + space - 1) // space) for line in value.split("\n"))


def chunks(text):
    """Split at Unicode character boundaries, also bounding explicit newlines."""
    start = size = 0
    for n, char in enumerate(text):
        cost = 50 if char == "\n" else units(char)
        if size + cost > 490:
            yield text[start:n]
            start, size = n, 0
        size += cost
    if start < len(text):
        yield text[start:]


def physical(report: Report):
    """Materialize one complete cell matrix before styles or publication."""
    tails = []
    matrices = []
    pointers = {}
    for sheet, rows in zip(SHEETS, report.tables, strict=True):
        body = []
        for record in rows:
            if record.keys() - set(sheet.keys):
                raise Conflict("UNKNOWN_COLUMN")
            values = []
            for name, _, width in sheet.fields:
                value = record.get(name)
                if isinstance(value, str):
                    origin = (sheet.title, name, value)
                    if origin in pointers:
                        values.append(pointers[origin])
                        continue
                    value = encode(str(value))
                    if wrapped(value, width) > 15:
                        key = f"T-{len(pointers) + 1:04d}"
                        parts = list(chunks(value))
                        for part, excerpt in enumerate(parts, 1):
                            tails.append(
                                dict(
                                    entry_kind="TEXT",
                                    record_id=key,
                                    target=name,
                                    scope=sheet.title,
                                    excerpt=excerpt,
                                    part=part,
                                    parts=len(parts),
                                )
                            )
                        value = value[: int(width * 1.3)].split("\n")[0] + "… [" + key + "]"
                        pointers[origin] = value
                values.append(value)
            body.append(tuple(values))
        matrices.append(body)
    matrices[SHEETS.index(EVIDENCE)].extend(
        tuple(row.get(key) for key in EVIDENCE.keys) for row in tails
    )
    if any(len(rows) > 1048571 for rows in matrices):
        raise Conflict("WORKBOOK_LIMIT")
    return matrices


def decode(value, continuations):
    if not isinstance(value, str):
        return value
    marker = re.search(r"… \[(T-\d+)\]$", value)
    if marker:
        value = continuations[marker[1]]
    return json.loads(value[3:]) if value.startswith("~J~") else value
