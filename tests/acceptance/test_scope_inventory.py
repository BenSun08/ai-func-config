"""Scope coordinates must resolve to the original header, including on blank cells."""

import pytest

from evals.runners import acquire
from evals.runners.comparison import measure
from tests.acceptance import test_native_clauses as native

development = native.development


@pytest.mark.parametrize(
    "arm, column, attribute, value",
    [
        ("function", 2, "scope_cell", "D4"),
        ("audit", 4, "scope_range", "A4:C4"),
        ("hybrid", 4, "scope_cell", "A4"),
        ("row", 2, "scope_range", None),
        ("function", 3, "header_cell", "D5"),
        ("function", 5, "scope_range", "E4:E4"),
    ],
)
def test_wrong_scope_or_header_on_an_unchanged_workbook(
    development, tmp_path, monkeypatch, arm, column, attribute, value
):
    folder, pins, refs = development
    name = "M32-r1"
    native._inject(
        tmp_path,
        monkeypatch,
        f"""
from busconfig.ingest import xlsx_parser
read_headers = xlsx_parser._map_headers
def misplaced(sheet, *args, **kwargs):
    mapping = read_headers(sheet, *args, **kwargs)
    if sheet.title == 'pins':
        mapping[{column}][{attribute!r}] = {value!r}
    return mapping
xlsx_parser._map_headers = misplaced
""",
    )
    receipt = acquire.capture(
        folder,
        name,
        "function" if arm == "audit" else arm,
        limit=pins[name]["k"],
        audit=arm == "audit",
    )
    assert receipt["files"] == pins[name]["files"]
    cells = [
        b
        for b in receipt["source"]["order"]["source_blocks"]
        if b["locator"]["sheet"] == "pins" and b["locator"]["cells"][0] == f"{chr(64 + column)}6"
    ]
    assert cells[0]["formatting"][attribute] == value
    with pytest.raises(ValueError, match="native header or scope"):
        measure(pins[name], receipt, arm, refs[name])
