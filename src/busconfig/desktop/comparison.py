"""Optional human comparison. No H data, labels or scores enter the project store."""

from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.desktop import records, review, sheets
from busconfig.desktop.boundary import Fault
from busconfig.desktop.commands import BlankReference
from busconfig.desktop.delivery import NO, YES, cells
from busconfig.desktop.exports import directory
from busconfig.desktop.storage import (
    digest,
    hex_digest,
    local,
    publish,
    read_file,
    sync_folder,
    write_file,
)
from busconfig.desktop.workbooks import LIBRARY, read_rows, source

NAME = "独立对照"
LABELS = (*LIBRARY[:6], "人工标记", "备注")
SCORING = "strict-comparison-v2"
COLUMNS = (
    "系统",
    "功能编号",
    "功能名称",
    "人工版本",
    "实际版本",
    "严格结果",
    "原因",
    "表内位置",
    "原诊断版本 (v1)",
    "原诊断结果 (v1)",
)
STATUS = {
    "match": "版本一致",
    "extra": "多选",
    "missed": "漏选",
    "wrong": "版本不符",
    "negative": "明确不选且一致",
    "quarantined": "已隔离",
}


def header(context):
    return (
        NAME,
        "reference-v1",
        context.manifest["order"],
        context.manifest["title"],
        context.details["version"],
        context.knowledge.library,
        context.order.order_snapshot_id,
        None,
    )


def blank(context):
    book = sheets.book()
    rows = [(*cells(row), None, None) for row in context.details["rows"]]
    sheets.table(
        book, NAME, LABELS, rows, first=header(context), widths=(16, 20, 22, 28, 34, 46, 16, 34)
    )
    return sheets.encoded(book)


def human_rows(path, context):
    """The only place in the workstation that opens an H input."""
    pin = digest(read_file(path))
    document = source(path, "reference", "reference-v1", pin)
    meta, columns, *rows = read_rows(document, NAME, len(LABELS))
    if digest(read_file(path)) != pin:
        raise Fault("FILE_CHANGED")
    if meta != header(context) or columns != LABELS:
        raise Fault("REFERENCE_MISMATCH")
    return pin, rows


def group_labels(native, rows, *, legacy=False):
    """Validate complete source rows and ownership before interpreting any mark."""
    members = defaultdict(dict)
    owners = {}
    for row in native:
        function, choice = row["function"], row["choice"]
        members[function][choice] = cells(row)
        owners[choice] = function
    groups = defaultdict(list)
    bad = defaultdict(set)
    for line, row in enumerate(rows, 3):
        function, choice = row[1], row[3]
        if function not in members:
            raise Fault(f"REFERENCE_OWNER_B{line}")
        groups[function].append((line, choice, row[6]))
        if members[function].get(choice) != row[:6]:
            bad[function].add(line)
            if choice in owners:
                bad[owners[choice]].add(line)
    for function, expected in members.items():
        group = groups[function]
        keys = [choice for _, choice, _ in group]
        selected = [choice for _, choice, mark in group if mark == YES]
        lines = sorted({line for line, _, _ in group} | bad[function])
        if bad[function]:
            reason = "版本或归属不匹配"
        elif len(keys) != len(set(keys)):
            reason = "重复版本"
        elif set(keys) != set(expected):
            reason = "缺少版本行"
        elif any(mark not in (None, YES, NO) for _, _, mark in group):
            reason = "标记无效"
        elif len(selected) > 1:
            reason = "同一功能多选"
        elif (not legacy or not selected) and any(mark is None for _, _, mark in group):
            reason = "未完整标注"
        else:
            reason = None
        yield function, selected[0] if selected and not reason else None, reason, location(lines)


def location(lines):
    if not lines:
        return NAME + " · 整组缺失"
    spans = []
    start = last = lines[0]
    for line in lines[1:]:
        if line != last + 1:
            spans.append((start, last))
            start = line
        last = line
    spans.append((start, last))
    return NAME + "!" + ",".join(f"G{a}:G{b}" if a != b else f"G{a}" for a, b in spans)


def outcome(actual, label, reason):
    if reason:
        return "quarantined"
    if not label:
        return "extra" if actual else "negative"
    if not actual:
        return "missed"
    return "match" if label == actual else "wrong"


def report(context, rows, frozen, receipt, pin):
    owners = {r["function"]: r for r in context.details["rows"]}
    labels = list(group_labels(context.details["rows"], rows))
    original = {
        function: (label, reason)
        for function, label, reason, _ in group_labels(context.details["rows"], rows, legacy=True)
    }
    book = sheets.book()
    totals = {}
    for stage, (revision, values) in frozen.items():
        results = []
        counts = Counter()
        for function, label, reason, locator in labels:
            actual = values.get(function)
            kind = outcome(actual, label, reason)
            raw, diagnosis = original[function]
            counts[kind] += 1
            row = owners[function]
            results.append(
                (
                    row["system"],
                    function,
                    row["name"],
                    label,
                    actual,
                    STATUS[kind],
                    reason,
                    locator,
                    raw,
                    STATUS[outcome(actual, raw, diagnosis)],
                )
            )
        sheets.table(
            book,
            stage,
            COLUMNS,
            results,
            first=(stage, revision, context.manifest["order"], receipt, pin, SCORING),
            widths=(18, 20, 24, 28, 28, 24, 28, 32, 28, 28),
        )
        totals[stage] = {kind: counts[kind] for kind in STATUS}
    return sheets.encoded(book), totals


def output(folder, name, data, check):
    key = hex_digest(digest(data))[:32]
    final = local(folder / ("Comparison-" + key))
    if not final.exists():
        with TemporaryDirectory(dir=folder, prefix=".compare-") as root:
            stage = Path(root)
            write_file(stage / name, data)
            sync_folder(stage)
            check()
            publish(stage, final)
    if (
        not final.is_dir()
        or {p.name for p in final.iterdir()} != {name}
        or read_file(final / name) != data
    ):
        raise Fault("OUTPUT_MISMATCH")
    return {"folder": final.name, "name": name, "digest": digest(data)}


def execute(store, files, command, check):
    if command.project != store.slot:
        raise Fault("WRONG_PROJECT")
    if command.revision != store.state()["revision"]:
        raise Fault("STALE_STATE")
    context, draft, chain, receipt = review.current(store)
    folder = directory(store, files, command.destination)
    if isinstance(command, BlankReference):
        return output(folder, "人工对照空表.xlsx", blank(context), check)

    # Reconstruct the confirmed decision and R0 before acquiring H. Do not
    # pass its capability to any extraction, review, retrieval or export code.
    r0 = chain[0]["revision"]
    frozen = {
        "R0": (r0, records.assignments(store, r0)),
        "Rn": (command.revision, draft.decision.payload.selections),
    }
    check()
    pin, rows = human_rows(files.resolve(command.reference, "reference"), context)
    data, totals = report(context, rows, frozen, receipt, pin)
    return output(folder, "独立差异.xlsx", data, check) | {"counts": totals, "scoring": SCORING}
