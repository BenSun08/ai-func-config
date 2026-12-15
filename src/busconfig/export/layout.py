"""Styles are static. Filters, labels and references work without active content."""

from datetime import UTC
from functools import lru_cache

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties

from busconfig.export.columns import COVERAGE, EVIDENCE, ISSUES, MANIFEST, RESULTS, SHEETS
from busconfig.export.text import encode, wrapped

NAVY = "16344A"
INK = "203C4E"
TEAL = "126659"
AMBER = "914313"
RED = "9F3038"
PAPER = "FFFFFF"
LIGHT = "F2F7F9"


@lru_cache(maxsize=96)
def _style(background, color, weight, size, center):
    return (
        Font(name="Calibri", size=size, bold=weight, color=color),
        PatternFill("solid", fgColor=background),
        Alignment(
            vertical="center",
            horizontal="center" if center else "left",
            wrap_text=True,
            indent=0 if center else 1,
        ),
    )


def _cell(ws, row, col, value, bg, color=INK, bold=False, size=10, center=False):
    cell = ws.cell(row, col)
    if value is not None:
        cell.value = value
        if isinstance(value, str):
            # Assignment may infer a formula or an error before formatting.
            cell.data_type = "s"
    cell.font, cell.fill, cell.alignment = _style(bg, color, bold, size, center)


def _brief(value, width):
    text = encode(str(value))
    return text if wrapped(text, width) <= 2 else text[: width // 2] + "…"


def banner(sheet, report):
    snapshot = report.snapshot
    data = snapshot.artifacts
    left = sum(w for _, _, w in sheet.fields[:2])
    right = sum(w for _, _, w in sheet.fields[2:8])
    count = len(data.decision.payload.selections)
    labels = (
        (snapshot.title, sheet.heading),
        (
            _brief(f"{data.state.order_id}   /   G{data.source.input_generation}", left),
            _brief("Revision   ·   " + data.decision.decision_revision_id, right),
        ),
        (
            f"{snapshot.request.scope}   /   {count} 项选中   /   {len(report.issues)} 项待办",
            sheet.guide,
        ),
    )
    return left, right, labels


def _banner(ws, sheet, report):
    accent = TEAL if report.snapshot.request.kind == "APPROVED" else AMBER
    left, right, labels = banner(sheet, report)
    for n, (lhs, rhs) in enumerate(labels, 1):
        ws.merge_cells(start_row=n, end_row=n, start_column=1, end_column=2)
        ws.merge_cells(start_row=n, end_row=n, start_column=3, end_column=min(len(sheet.fields), 8))
        _cell(
            ws,
            n,
            1,
            lhs,
            accent if n == 1 else "E3EDF1",
            PAPER if n == 1 else NAVY,
            True,
            13 if n == 1 else 10,
            True,
        )
        _cell(
            ws,
            n,
            3,
            rhs,
            NAVY if n == 1 else LIGHT,
            PAPER if n == 1 else INK,
            n == 1,
            15 if n == 1 else 10,
        )
        ws.row_dimensions[n].height = max(
            35 if n == 1 else 29, 18 * max(wrapped(lhs, left), wrapped(rhs, right)) + 9
        )
    for col, (key, caption, width) in enumerate(sheet.fields, 1):
        ws.column_dimensions[get_column_letter(col)].width = width
        _cell(ws, 4, col, caption, "23566B", PAPER, True, 11)
        _cell(ws, 5, col, key, "D2E5E9", NAVY, True, 9)
    ws.row_dimensions[4].height = 28
    ws.row_dimensions[5].height = 33


def _body(ws, sheet, rows):
    for n, values in enumerate(rows, 6):
        depth = 1
        for col, ((key, _, width), value) in enumerate(zip(sheet.fields, values, strict=True), 1):
            bg = LIGHT if n % 2 else PAPER
            color, bold = INK, col <= 2
            if key in (
                "candidate_status",
                "selection_state",
                "outcome",
                "severity",
                "coverage_state",
            ):
                if value in ("SELECTED", "PASS", "VERIFIED"):
                    bg, color, bold = "D9F0E7", TEAL, True
                elif value in ("FAIL", "BLOCKING", "FAILED_CHECK"):
                    bg, color, bold = "FBE8E8", RED, True
                elif value in ("UNRESOLVED", "UNKNOWN", "INCONCLUSIVE", "PARTIAL"):
                    bg, color, bold = "FFF0D9", AMBER, True
            if key == "symbol":
                color = {"●": TEAL, "?": AMBER, "×": INK}[value]
            center = key in ("selected", "symbol", "part", "parts", "link_count", "applicable")
            _cell(ws, n, col, value, bg, color, bold, 14 if key == "symbol" else 10, center)
            depth = max(depth, wrapped(value, width))
        padding = 8 if sheet == MANIFEST else 12
        ws.row_dimensions[n].height = min(400, 18 * depth + padding)


def _print_area(sheet, rows):
    """Keep comparison rows together, leaving the full index searchable on screen."""
    last = {RESULTS: "J", EVIDENCE: "J", ISSUES: "I", COVERAGE: "H", MANIFEST: "D"}[sheet]
    count = len(rows)
    if sheet == EVIDENCE:
        # Comparisons precede the pinned order and its source index.
        count = next(n for n, row in enumerate(rows) if row[0] == "ORDER")
    return f"A1:{last}{5 + count}"


def build_book(report, matrices):
    wb = Workbook()
    wb.remove(wb.active)
    timestamp = report.snapshot.artifacts.event.occurred_at.astimezone(UTC).replace(tzinfo=None)
    wb.properties.created = timestamp
    wb.properties.creator = "BusConfig"
    wb.properties.title = report.snapshot.title
    for spec, rows in zip(SHEETS, matrices, strict=True):
        ws = wb.create_sheet(spec.title)
        ws.sheet_view.showGridLines = False
        ws.sheet_view.zoomScale = 90
        ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        ws.sheet_properties.tabColor = TEAL if report.snapshot.request.kind == "APPROVED" else AMBER
        _banner(ws, spec, report)
        _body(ws, spec, rows)
        ws.freeze_panes = "C6"
        ws.auto_filter.ref = f"A5:{get_column_letter(len(spec.fields))}{5 + len(rows)}"
        ws.print_area = _print_area(spec, rows)
        ws.print_title_rows = "1:5"
        ws.print_title_cols = "A:B"
        ws.page_setup.orientation = "landscape"
        ws.page_setup.paperSize = ws.PAPERSIZE_A3
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.oddFooter.left.text = report.snapshot.title
        ws.oddFooter.center.text = "打印摘要  ·  完整证据及续文请查阅电子工作簿"
        ws.oddFooter.right.text = "&P / &N"
    return wb
