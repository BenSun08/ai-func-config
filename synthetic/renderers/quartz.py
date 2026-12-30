"""Invented schedules for a travelling exhibition. No catalog or answer input."""

import argparse
from pathlib import Path

from synthetic.renderers.desktop import EXPERIENCE_HEADERS
from synthetic.renderers.fixtures import fit_sheet, header, save_native, workbook, write_cell
from synthetic.renderers.quartz_word import chapters

# Each tuple describes the printed sheet, independently of the reader's field registry.
SCHEDULES = {
    "vehicle": (
        "选装清单",
        "整车项目",
        (
            ("本单", ("项目", "设备号", "选配", "数量（件）", "位置", "限定条件", "订货要求")),
            ("基础订单", ("订货要求",)),
        ),
    ),
    "pins": (
        "端子分配",
        "接线明细",
        (
            ("规划", ("对端",)),
            (
                "本单",
                (
                    "控制器",
                    "端子",
                    "方向",
                    "对端",
                    "设备号",
                    "极性",
                    "复用条件",
                    "功能编号",
                    "接线要求",
                ),
            ),
            ("基础订单", ("对端",)),
        ),
    ),
    "switches": (
        "操作面板",
        "开关明细",
        (
            ("改前", ("通道",)),
            (
                "本单",
                ("部件", "入口类型", "位置", "报文角色", "通道", "使能", "设备号", "操作要求"),
            ),
        ),
    ),
    "logic": (
        "低压控制",
        "动作明细",
        (
            (
                "本单",
                (
                    "主体",
                    "功能编号",
                    "前态",
                    "事件",
                    "守卫",
                    "动作",
                    "时窗（毫秒）",
                    "复位",
                    "例外",
                    "控制要求",
                ),
            ),
            ("原修订", ("控制要求",)),
        ),
    ),
}


def rows(role, alternative=False):
    def demand(n, first, second):
        key = f"F-Q-S{n}-08_2"
        value = second if alternative else first
        return key, f"功能 {key} 必需\n设置 pattern = {value}"

    if role == "vehicle":
        for n, device, location in (
            (1, "ART-1", "前"),
            (1, "ART-2", "后"),
            (7, "EDGE", "左"),
            (9, "FONT", "中"),
        ):
            key, text = demand(n, "sun", "sky")
            yield key, device, True, 1, location, None, text, "设置 pattern = old"
    if role == "pins":
        for n, controller in ((2, "MAIN"), (3, "AUX")):
            key, text = demand(n, "wave", "dot")
            yield (
                "未来",
                controller,
                "001",
                "输出",
                "首行\n次行",
                f"LIGHT-{n}",
                "高",
                "/",
                key,
                text,
                "旧灯",
            )
    if role == "switches":
        for n, position, kind in ((4, "左", "事件"), (6, "右", "反馈")):
            key, text = demand(n, "flash", "still")
            yield "00", key, "总线", position, kind, "01", True, f"KEY-{n}", text
    if role == "logic":
        for n in (5, 8):
            key, text = demand(n, "pulse", "steady")
            yield (
                f"PANEL-{n}",
                key,
                "静止",
                "首次按下",
                "门关闭",
                "提示",
                0,
                "开门",
                "再按不重复",
                text,
                "功能 F-OLD 必需",
            )


def schedule(role, *, alternative=False):
    title, name, groups = SCHEDULES[role]
    book = workbook()
    sheet = book.create_sheet(name)
    data = list(rows(role, alternative))
    sheet.append([title])
    sheet.append(
        [
            "订单号",
            "QUARTZ-2" if alternative else "QUARTZ-1",
            "修订",
            "R1",
            "生效日",
            "2026-05-01",
            "明细数",
            len(data),
        ]
    )
    band = 3 + tuple(SCHEDULES).index(role)
    column = 1
    for scope, names in groups:
        header(write_cell(sheet, band, column, scope))
        if len(names) > 1:
            sheet.merge_cells(
                start_row=band,
                end_row=band,
                start_column=column,
                end_column=column + len(names) - 1,
            )
        for label in names:
            header(write_cell(sheet, band + 1, column, label))
            column += 1
    for number, record in enumerate(data, band + 2):
        for col, value in enumerate(record, 1):
            write_cell(sheet, number, col, value)
    if role == "vehicle":
        sheet.merge_cells("A5:A6")
    sheet.freeze_panes = f"A{band + 2}"
    fit_sheet(sheet)
    book.create_sheet("填表说明")["A1"] = "合成展车示例。只核对明细区域。"
    return book


def schedules(output, *, alternative=False):
    output.mkdir(parents=True, exist_ok=False)
    for role in SCHEDULES:
        save_native(schedule(role, alternative=alternative), output / f"{role}.xlsx", zip_system=3)
    return output


def experience(*, reviewed=False):
    book = workbook()
    sheet = book.create_sheet("经验")
    sheet.append(["经验草稿", "experience-v2" if reviewed else "experience-v1"])
    sheet.append((*EXPERIENCE_HEADERS, "反例") if reviewed else EXPERIENCE_HEADERS)
    sheet.append(
        [
            "CALL-AIR",
            "1",
            "Q",
            "F-Q-S6-08_2.pattern = flash",
            "依赖",
            "F-Q-S4-08_2",
            "C-Q-S4-08_2_01.1",
            "C-Q-S6-08_2_01.1",
            None,
            "阻断",
            "呼叫灯闪烁时同步送风动画",
            "示例工程师",
            "2026-01-01",
            None,
            *(["F-Q-S6-08_2.pattern = still"] if reviewed else []),
        ]
    )
    for cell in sheet[2]:
        header(cell)
    fit_sheet(sheet)
    return book


def render(output, *, reviewed=False):
    """Write an original library, one example rule and two compatible orders."""
    output.mkdir(parents=True, exist_ok=False)
    save_native(chapters(), output / "library.docx", zip_system=3)
    save_native(experience(reviewed=reviewed), output / "experience.xlsx", zip_system=3)
    for case in ("complete", "alternative"):
        schedules(output / "orders" / case, alternative=case == "alternative")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--reviewed", action="store_true", help="Include the reviewed counterexample"
    )
    args = parser.parse_args()
    render(args.output, reviewed=args.reviewed)
    print("Quartz documents created")
