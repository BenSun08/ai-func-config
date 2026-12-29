"""Deterministic, literal-only Excel output for desktop authoring and delivery."""

from io import BytesIO
from xml.etree.ElementTree import canonicalize
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from busconfig.desktop.boundary import Fault
from busconfig.desktop.storage import MAX_SOURCE


def fits_cell(text: str) -> bool:
    """Excel permits 32,767 UTF-16 code units in a literal cell."""
    return len(text.encode("utf-16-le")) <= 65534


def book():
    workbook = Workbook()
    workbook.remove(workbook.active)
    workbook.properties.creator = "BusConfig"
    return workbook


def table(workbook, title, columns, rows, *, first=(), widths=None):
    sheet = workbook.create_sheet(title)
    sheet.sheet_view.showGridLines = False
    top = 2 if first else 1
    for n, values in enumerate(([first] if first else []) + [columns, *rows], 1):
        for c, value in enumerate(values, 1):
            if value is None:
                continue
            if not isinstance(value, str):
                raise Fault("INVALID_OUTPUT_VALUE")
            if not fits_cell(value):
                raise Fault("CELL_LIMIT")
            cell = sheet.cell(n, c)
            cell.value = value
            cell.data_type = "s"  # Excel must never infer formulas or external links.
            cell.number_format = "@"
            cell.font = Font(
                name="Microsoft YaHei UI",
                size=10,
                bold=n <= top,
                color="FFFFFF" if n == top else "163C3B",
            )
            if n == top or n % 2 == 0:
                cell.fill = PatternFill("solid", fgColor="136255" if n == top else "EEF6F4")
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.row_dimensions[n].height = 34 if n <= top else 46
    for i, header in enumerate(columns, 1):
        sheet.column_dimensions[get_column_letter(i)].width = (
            widths[i - 1] if widths else max(18, len(header) * 2 + 5)
        )
    sheet.freeze_panes = f"A{top + 1}"
    return sheet


def encoded(workbook):
    original, result = BytesIO(), BytesIO()
    workbook.save(original)
    workbook.close()
    # Strip wall-clock metadata, including openpyxl's modification time. Reopening
    # the same draft must reproduce the same pinned source and rule identities.
    with ZipFile(original) as archive, ZipFile(result, "w") as out:
        for name in sorted(archive.namelist()):
            data = archive.read(name)
            if name == "docProps/core.xml":
                dates = {
                    f"{{http://purl.org/dc/terms/}}{field}" for field in ("created", "modified")
                }
                data = canonicalize(data, exclude_tags=dates).encode()
            entry = ZipInfo(name)
            entry.create_system = 0
            out.writestr(entry, data, compress_type=ZIP_DEFLATED)
    data = result.getvalue()
    if len(data) > MAX_SOURCE:
        raise Fault("FILE_LIMIT")
    return data
