"""Read the strict single-sheet desktop profiles using the native OOXML guards."""

import re
from pathlib import Path

from busconfig.desktop.boundary import Fault
from busconfig.desktop.storage import digest, read_file
from busconfig.domain.contracts import SourceDocument
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import PARSER_VERSION
from busconfig.knowledge.authoring import authoring_book

LIBRARY = ("系统", "功能编号", "功能名称", "配置版本", "配置说明", "适用条件", "选用")
EXPERIENCE = (
    "编号",
    "版本",
    "范围",
    "触发证据",
    "作用",
    "目标功能",
    "目标版本",
    "前提版本",
    "例外",
    "证据缺失",
    "依据",
    "作者",
    "生效日期",
    "截止日期",
)
EXTENDED_EXPERIENCE = (*EXPERIENCE, "反例")
ROLES = {"vehicle": "车型配置", "pins": "引脚定义", "switches": "开关布局", "logic": "逻辑表"}
HEADERS = ("Item", "Component ID", "要求", "历史记录")
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")


def source(path: Path, role: str, profile: str, key=None):
    key = key or digest(read_file(path))
    return SourceDocument(
        document_id=f"BOOK-{role}-{key[7:]}",
        role=role,
        original_path=str(path),
        layout_profile=profile,
        parser_version=PARSER_VERSION,
        business_revision="pending",
        byte_hash=key,
    )


def stable(document, version):
    return document.model_copy(
        update={"business_revision": version, "original_path": f"{document.role}.xlsx"}
    )


def read_rows(document, sheet, width, *, order=False):
    """Read metadata as original literals. Detail uncertainty stays with the order parser."""
    try:
        with authoring_book(document) as native:
            book = native.workbook
            if book.sheetnames != [sheet] or len(book.worksheets) != 1:
                raise Fault("WRONG_WORKSHEET")
            rows, problems = native.read_sheet(book.worksheets[0], width)
    except ArchiveGuardError as exc:
        raise Fault(exc.code) from exc
    except Fault:
        raise
    except (ValueError, TypeError, KeyError, IndexError, OverflowError) as exc:
        raise Fault("INVALID_WORKBOOK") from exc
    first = 4 if order else 3
    if not rows or len(rows) < first or len(rows) > 10002:
        raise Fault("ROW_COUNT")
    errors = [r for r in problems if not order or r < first]
    if errors:
        raise Fault(f"UNSAFE_ROW_{min(errors)}")
    result = []
    for expected, (row, values, unsafe) in enumerate(rows, 1):
        if row != expected or max(values, default=0) > width:
            raise Fault("UNEXPECTED_LAYOUT")
        data = tuple(values.get(index) for index in range(1, width + 1))
        if not order or row < first:
            if unsafe:
                raise Fault(f"NON_LITERAL_ROW_{row}")
            if any(v is not None and (type(v) is not str or len(v) > 2048) for v in data):
                raise Fault(f"INVALID_CELL_ROW_{row}")
        result.append(data)
    return result
