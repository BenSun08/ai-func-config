"""Additional native development inputs only. No expected answers or runtime matching."""

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from synthetic.renderers.fixtures import order_table, save_native

EXTRA = {
    "fit": ("M51-r1", "F-LEVEL", "Please equip this order with the F-LEVEL shelf dial."),
    "vague": ("M52-r1", "F-LEVEL", "Maybe something like last time, if the designer agrees."),
    "forward": ("M53-r1", "Tag panel", "This note concerns the forward tag panel at the front."),
    "unlocated": ("M54-r1", "Tag panel", "This note concerns one of the two tag panels."),
}
NOTE_HEADERS = ("Item", "Control description")
POSITION_HEADERS = ("Device", "Location", "Current connection")


def _emit(folder, revision, role, headers, rows):
    letters = [get_column_letter(i) for i in range(1, len(headers) + 1)]
    columns = {
        col: {"scope": "CURRENT_ORDER", "header": field}
        for col, field in zip(letters, headers, strict=True)
    }
    records = {
        str(i): {"row": i, "cells": dict(zip(letters, row, strict=True))}
        for i, row in enumerate(rows, 4)
    }
    book, _ = order_table(revision, role, columns, records)
    save_native(book, folder / (role + ".xlsx"))


def render_extra(root, level_source):
    for name, (revision, label, note) in EXTRA.items():
        folder = root / revision
        folder.mkdir(parents=True)
        _emit(folder, revision, "logic", NOTE_HEADERS, [(label, note)])
        if name in {"forward", "unlocated"}:
            _emit(
                folder,
                revision,
                "pins",
                POSITION_HEADERS,
                [
                    (label, "front", "MOSS/P3.4"),
                    (label, "rear", "REED/P3.4"),
                ],
            )
    folder = root / "tail"
    folder.mkdir()
    book = load_workbook(level_source)
    book.active["B4"].value += (
        "\n" + "qualifier " * 1000 + "EXCEPTION: during calibration keep all outputs off."
    )
    save_native(book, folder / "logic.xlsx")
