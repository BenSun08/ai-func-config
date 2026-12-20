"""Validate formula ownership before the editable reader translates or drops native text."""

import re
from dataclasses import dataclass, field

from openpyxl.formula.tokenizer import TokenizerError
from openpyxl.formula.translate import Translator, TranslatorError
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.cell_range import CellRange
from openpyxl.xml.constants import SHEET_MAIN_NS

_F = f"{{{SHEET_MAIN_NS}}}f"
_Position = tuple[int, int]


@dataclass
class FormulaCells:
    """One per worksheet. All range areas have already been charged to the work budget."""

    owners: dict[_Position, str] = field(default_factory=dict)
    _masters: dict[int, Translator] = field(default_factory=dict)
    _expected: dict[_Position, str] = field(default_factory=dict)

    def inspect(self, cell, row, column):
        formula = cell.find(_F)
        if formula is None:
            return
        position = (row, column)
        address = f"{get_column_letter(column)}{row}"
        kind = formula.get("t", "normal")
        index = formula.get("si")
        ref = formula.get("ref")
        text = formula.text
        if kind == "shared":
            if (
                not cell.get("r")
                or not re.fullmatch(r"[0-9]+", index or "")
                or int(index) > 4294967295
            ):
                raise ValueError("invalid shared formula identity")
            # The reader silently replaces even an authored follower expression.
            # Check its translator while inspecting stored bytes too, without evaluation.
            try:
                # The native index is numeric, but openpyxl keys the group by literal text.
                group = int(index)
                if group in self._masters:
                    if (
                        ref is not None
                        or text is not None
                        or self._expected.pop(position, None) != index
                    ):
                        raise ValueError("ambiguous shared formula member")
                    self._masters[group].translate_formula(address)
                    return
                if not text or not text.strip():
                    raise ValueError("missing shared formula master")
                self._masters[group] = Translator("=" + text, origin=address)
            except (TokenizerError, TranslatorError) as exc:
                raise ValueError("unreadable shared formula") from exc
        elif index is not None or kind not in {"normal", "array", "dataTable"}:
            raise ValueError("unsupported formula identity")

        if kind == "dataTable":
            if text is not None:
                raise ValueError("unrepresentable data table expression")
        elif not text or not text.strip():
            raise ValueError("missing expression")
        if kind == "normal":
            if ref is not None or position in self.owners:
                raise ValueError("ambiguous formula cell")
            self.owners[position] = address
            return

        if not ref:
            raise ValueError("missing formula range")
        region = CellRange(ref)
        if region.title or region.max_col > 16384 or position != (region.min_row, region.min_col):
            raise ValueError("invalid formula anchor")
        for member in region.cells:
            if member in self.owners:
                raise ValueError("overlapping formula outputs")
            self.owners[member] = address
            if kind == "shared" and member != position:
                self._expected[member] = index

    def finish(self):
        if self._expected:
            raise ValueError("missing shared formula member")
        return self.owners
