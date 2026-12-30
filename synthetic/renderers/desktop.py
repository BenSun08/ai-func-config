"""Reproducible public Prism workbooks. Contains no answer sheets or scoring logic."""

import argparse
import hashlib
import json
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl.utils import get_column_letter

from synthetic.renderers.fixtures import fit_sheet, header, save_native, workbook, write_cell

# Preserve the D00 archive metadata even when rendering on Windows.
save_prism = partial(save_native, zip_system=3)

ROLES = {"vehicle": "车型配置", "pins": "引脚定义", "switches": "开关布局", "logic": "逻辑表"}
CASES = ("complete", "alternative", "conflict", "missing")
# Keep native order different from ID sort order. These are invented exhibit controls.
FAMILIES = (
    ("车身", "SKY", "天幕图案", "vehicle", "sky", "cloud", "star"),
    ("底盘", "RING", "轮廓标记", "pins", "ring", "amber", "ivory"),
    ("电器", "GLOW", "提示灯", "pins", "glow", "pulse", "steady"),
    ("热管理", "FAN", "风向展示", "switches", "fan", "east", "west"),
    ("三电", "PACK", "能量条", "logic", "pack", "bars", "dots"),
    ("上下客", "CALL", "呼叫显示", "switches", "call", "blink", "text"),
    ("饰件", "TRIM", "饰条色调", "vehicle", "trim", "jade", "birch"),
    ("上退电", "WAKE", "启动图标", "logic", "wake", "dawn", "sun"),
    ("通用", "FONT", "面板字形", "vehicle", "font", "round", "square"),
)
LIBRARY_HEADERS = ("系统", "功能编号", "功能名称", "配置版本", "配置说明", "适用条件", "选用")
EXPERIENCE_HEADERS = (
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


def _book(title, meta, columns, rows, *, order=False):
    book = workbook()
    sheet = book.create_sheet(title)
    sheet.append(meta)
    if order:
        sheet.append(["CURRENT_ORDER"] * 3 + ["HISTORICAL_REFERENCE"])
    top = 3 if order else 2
    for row, fields in enumerate([columns, *rows], top):
        for col, value in enumerate(fields, 1):
            cell = write_cell(sheet, row, col, value)
            if row == top:
                header(cell)
        sheet.row_dimensions[row].height = 36
    for col in range(1, len(columns) + 1):
        dimension = sheet.column_dimensions[get_column_letter(col)]
        dimension.width = max(20, dimension.width)
    sheet.freeze_panes = f"A{top + 1}"
    fit_sheet(sheet)
    return book


def library(*, template=False):
    rows = []
    for system, stem, name, _, prop, first, second in FAMILIES:
        for suffix, value in (("A", first), ("B", second)):
            rows.append(
                (
                    system,
                    f"F-{stem}",
                    name,
                    f"{stem}-{suffix}.1",
                    f"{name} · {value}",
                    f"设置 {prop} = {value}",
                    None,
                )
            )
    return _book(
        "功能配置",
        ("交付模板" if template else "功能库", "PRISM.1", "library-v1"),
        LIBRARY_HEADERS,
        rows,
    )


def experience(*, reviewed=False):
    row = (
        "CALL-GLOW",
        "1",
        "PRISM",
        "F-CALL.call = blink",
        "依赖",
        "F-GLOW",
        "GLOW-A.1",
        "CALL-A.1",
        None,
        "阻断",
        "呼叫闪烁需要脉冲提示灯",
        "示例工程师",
        "2026-01-01",
        None,
    )
    if reviewed:
        return _book(
            "经验",
            ("经验草稿", "experience-v2"),
            (*EXPERIENCE_HEADERS, "反例"),
            ((*row, "F-CALL.call = text"),),
        )
    return _book("经验", ("经验草稿", "experience-v1"), EXPERIENCE_HEADERS, (row,))


def order(role, case):
    if case not in CASES:
        raise ValueError("Unknown Prism case")
    rows = []
    for _, stem, _, source, prop, first, second in FAMILIES:
        if source != role:
            continue
        actual = second if case == "alternative" else first
        clauses = [f"功能 F-{stem} 必需", f"设置 {prop} = {actual}"]
        if stem == "TRIM" and case == "missing":
            clauses.pop()
        if stem == "FAN" and case == "conflict":
            clauses.append(f"设置 {prop} = {second}")
        for device in range(2 if stem == "SKY" else 1):
            rows.append(
                (f"F-{stem}", f"{stem}-{device + 1}", "\n".join(clauses), f"设置 {prop} = previous")
            )
    return _book(
        ROLES[role],
        (f"PRISM-{case}", "R1", f"{role}-v1", "2026-04-01"),
        ("Item", "Component ID", "要求", "历史记录"),
        rows,
        order=True,
    )


def inventory(folder):
    expected = {
        "library.xlsx": "library",
        "template.xlsx": "template",
        "experience.xlsx": "experience",
    }
    for case in CASES:
        expected.update({f"orders/{case}/{role}.xlsx": role for role in ROLES})
    paths = list(folder.rglob("*"))
    if (
        any(p.is_symlink() for p in paths)
        or {p.relative_to(folder).as_posix() for p in paths if not p.is_dir()} - {"manifest.json"}
        != expected.keys()
    ):
        raise ValueError("Unexpected input inventory")
    return {
        "schema": "prism-v1",
        "family": "prism",
        "systems": [row[0] for row in FAMILIES],
        "files": [
            {
                "path": path,
                "role": role,
                "sha256": hashlib.sha256((folder / path).read_bytes()).hexdigest(),
            }
            for path, role in sorted(expected.items())
        ],
    }


def render(output: Path, *, reviewed=False):
    """Keep D00 bytes by default. New publications require reviewed counterexamples."""
    if output.exists() or output.is_symlink():
        raise FileExistsError("Use a fresh demo directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as staging:
        folder = Path(staging) / "prism"
        folder.mkdir()
        save_prism(library(), folder / "library.xlsx")
        save_prism(library(template=True), folder / "template.xlsx")
        save_prism(experience(reviewed=reviewed), folder / "experience.xlsx")
        for case in CASES:
            dest = folder / "orders" / case
            dest.mkdir(parents=True)
            for role in ROLES:
                save_prism(order(role, case), dest / f"{role}.xlsx")
        (folder / "manifest.json").write_text(
            json.dumps(inventory(folder), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        folder.rename(output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--reviewed", action="store_true", help="Include the reviewed counterexample"
    )
    args = parser.parse_args()
    render(args.output, reviewed=args.reviewed)
    print("Prism workbooks created")
