"""Create two literal workbooks from a single confirmed revision and verify their contents."""

from dataclasses import dataclass
from io import BytesIO

from openpyxl import load_workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from busconfig.desktop import records, sheets
from busconfig.desktop.boundary import Fault
from busconfig.desktop.library import SHEET, read_library
from busconfig.desktop.storage import hex_digest
from busconfig.desktop.workbooks import LIBRARY
from busconfig.domain.contracts import CandidateSource
from busconfig.domain.invariants import validate_selection_rows
from busconfig.domain.serialization import canonical_json
from busconfig.pipeline import Draft

AUDIT = "审核明细.xlsx"
DELIVERY = "交付配置.xlsx"
DETAIL = "配置明细"
YES = "是"
NO = "否"


def cells(row):
    return tuple(
        row[key] for key in ("system", "function", "name", "choice", "description", "condition")
    )


def key(row):
    return row["function"], row["choice"]


def layout(library, template):
    original = library["rows"]
    if template is None:
        return original
    expected = {key(r): cells(r) for r in original}
    rows = template["rows"]
    keys = [key(r) for r in rows]
    if (
        library["version"] != template["version"]
        or len(expected) != len(original)
        or len(keys) != len(set(keys))
        or set(keys) != set(expected)
        or any(cells(r) != expected[key(r)] for r in rows)
    ):
        raise Fault("TEMPLATE_MISMATCH")
    return rows


@dataclass(frozen=True)
class Pair:
    title: str
    receipt: str
    revision: str
    version: str
    library: str
    template: str
    native: list
    delivery: list
    draft: Draft
    history: list
    chapters: list
    layouts: str | None
    sources: tuple[CandidateSource, ...]

    @property
    def audit_schema(self):
        return 3 if self.layouts or self.chapters else 2

    @property
    def selected(self):
        return self.draft.decision.payload.selections

    def flagged(self, row):
        return self.selected.get(row["function"]) == row["choice"]


def resolve(store, checked, title, template_key):
    context, draft, chain, receipt = checked
    title = title if title is not None else context.manifest["title"]
    if ILLEGAL_CHARACTERS_RE.search(title) or any(c in title for c in ("\ufffe", "\uffff")):
        raise Fault("INVALID_TITLE")
    template = None
    pin = context.knowledge.library
    if template_key:
        pin = template_key
        store.get(pin)
        template = read_library(store.objects / hex_digest(pin), key=pin, template=True)
    rows = layout(context.details, template)
    if not set(draft.plan.selections.items()) <= {key(r) for r in rows}:
        raise Fault("UNMAPPED_SELECTION")
    history = []
    review = draft.order.context.review
    active = {f.source_revision_id: f.request_hash for f in review.facts} if review else {}
    for head in chain:
        proof = store.load(head["change"]) if head["change"] else {}
        update = proof.get("change", {})
        extra = ()
        if context.manifest["version"] == 2:
            # Keep the submitted value on every revision. A superseded
            # correction no longer authorizes checks on the confirmed draft.
            extra = (
                canonical_json(update["value"]).decode() if update else None,
                active.get(head["parent"]),
            )
        history.append(
            (
                head["run"],
                head["revision"],
                head["parent"],
                update.get("action", "R0"),
                update.get("target"),
                update.get("reason"),
                proof.get("actor", store.state()["actor"]),
                head["payload"],
                head["report"],
                head["manifest"],
                context.knowledge.experience,
                receipt if head["revision"] == chain[-1]["revision"] else None,
                *extra,
            )
        )
    return Pair(
        title,
        receipt,
        chain[-1]["revision"],
        context.details["version"],
        context.knowledge.library,
        pin,
        context.details["rows"],
        rows,
        draft,
        history,
        context.details["blocks"] if "library_source" in context.manifest else [],
        context.manifest.get("layouts"),
        context.knowledge.sources,
    )


def header(pair, label):
    return (label, pair.version, "library-v1", pair.title)


def first_page(workbook, pair, *, audit):
    rows = pair.native if audit else pair.delivery
    data = [cells(r) + (YES if pair.flagged(r) else NO if audit else None,) for r in rows]
    sheet = sheets.table(
        workbook,
        DETAIL if audit else SHEET,
        LIBRARY,
        data,
        first=header(pair, "审核明细" if audit else "交付配置"),
        widths=(16, 18, 22, 24, 38, 42, 12),
    )
    sheet.merge_cells("D1:G1")
    sheet.row_dimensions[1].height = min(390, 42 + 18 * (len(pair.title) // 38))
    sheet.auto_filter.ref = f"A2:G{2 + len(rows)}"


def _coordinates(values):
    return ".".join(str(i + 1) for i in values) or None


def _word_rows(pair):
    choices = {i: r["choice"] for r in pair.native for i in range(r["row"] - 1, r["end"])}
    for b in pair.chapters:
        loc = b["locator"]
        index = loc["block_index"]
        meta = b["formatting"]
        yield (
            b["block_id"],
            b["document_hash"],
            f"B{index + 1}",
            choices.get(index),
            " / ".join(loc["heading_path"]) or None,
            _coordinates(loc["table_path"]),
            _coordinates(loc["cell"] or []),
            loc["xml_path"],
            meta["kind"],
            b["effective_status"],
            meta.get("revision_kind"),
            b["raw_text"] or None,
        )


def _layout_rows(pair):
    profiles = {d.document_id: d.layout_profile for d in pair.draft.order.source_documents}
    for b in pair.draft.order.source_blocks:
        f = b.formatting
        yield (
            b.block_id,
            profiles[b.document_id],
            b.locator.sheet,
            b.locator.cells[0],
            f["scope_text"],
            f["scope_cell"],
            f.get("scope_range"),
            f["label"],
            f["header_cell"],
            f.get("unit"),
            f.get("merged_range"),
            f.get("inherited_from"),
            f.get("formula_cell"),
            f.get("review"),
        )


def _origins(pair, choices):
    """Trace each checked reference using the linked revision, including reviewed facts."""
    order = pair.draft.order
    assertions = {a.assertion_id: a for a in order.assertions}
    facts = {f.fact_id: f for f in order.facts}
    review = order.context.review
    edits = {f.request_hash: f for f in review.facts} if review else {}
    active = {f.fact_id: f.request_hash for f in edits.values()}
    blocks = {b.block_id: b for b in order.source_blocks}
    for source in pair.sources:
        for block in (
            source.function_heading,
            *source.function_preamble,
            source.configuration_heading,
            *source.body,
        ):
            blocks[block.block_id] = block

    def locate(block_id):
        block = blocks.get(block_id)
        if not block:
            return block_id, None, None, None
        loc = block.locator
        if loc.kind == "xlsx":
            return block_id, block.document_hash, loc.sheet, ",".join(loc.cells)
        return block_id, block.document_hash, "Word", f"B{loc.block_index + 1}"

    refs = sorted({ref for r in choices for check in r["checks"] for ref in check["evidence_ids"]})
    for ref in refs:
        if ref in edits:
            item, kind = edits[ref], "人工补证"
        elif ref in facts:
            item, kind = facts[ref], "事实"
        elif ref in assertions:
            item, kind = assertions[ref], "断言"
        else:
            block_id = ref if ref in blocks else None
            kind = "原文" if block_id else "其他依据"
            yield ref, kind, None, None, None, None, *locate(block_id), None, None
            continue
        fact_id = None if ref in assertions else item.fact_id
        ids = item.assertion_ids if fact_id else (ref,)
        for key in ids or (None,):
            assertion = assertions.get(key)
            for block_id in assertion.source_block_ids if assertion else (None,):
                yield (
                    ref,
                    kind,
                    item.subject_id,
                    item.property,
                    key,
                    assertion.origin if assertion else None,
                    *locate(block_id),
                    fact_id,
                    active.get(fact_id),
                )


def audit_pages(pair, *, legacy=False):
    draft = pair.draft
    choices = list(records.choices(draft, {"rows": pair.native}))
    yield (
        "候选核验",
        ("功能", "版本", "可用", "核验编号", "结果", "比较方法", "证据编号"),
        [
            (
                r["function"],
                r["choice"],
                {True: YES, False: NO, None: "未核验"}[r["eligible"]],
                check.get("check_id"),
                check.get("outcome"),
                check.get("comparator"),
                ref,
            )
            for r in choices
            for check in r["checks"] or [{}]
            for ref in check.get("evidence_ids") or [None]
        ],
    )
    yield (
        "订单证据",
        (
            "证据编号",
            "文档",
            "版本摘要",
            "工作表",
            "单元格",
            "起始",
            "结束",
            "范围",
            *(() if legacy else ("状态",)),
            "原文",
        ),
        [
            (
                b.block_id,
                b.document_id,
                b.document_hash,
                b.locator.sheet,
                ",".join(b.locator.cells),
                str(b.locator.text_span.start) if b.locator.text_span else None,
                str(b.locator.text_span.end) if b.locator.text_span else None,
                *(() if legacy else (b.formatting.get("statement_scope"),)),
                b.effective_status,
                b.raw_text or None,
            )
            for b in draft.order.source_blocks
        ],
    )
    if pair.audit_schema == 3:
        yield (
            "证据关联",
            (
                "证据编号",
                "类型",
                "主体",
                "属性",
                "断言编号",
                "断言来源",
                "原文编号",
                "文档摘要",
                "工作表或文档",
                "位置",
                "事实编号",
                "生效补证摘要",
            ),
            list(_origins(pair, choices)),
        )
    if pair.layouts:
        yield (
            "版式定位",
            (
                "证据编号",
                "校准版式",
                "工作表",
                "单元格",
                "范围",
                "范围位置",
                "范围合并",
                "字段",
                "表头位置",
                "单位",
                "合并区域",
                "继承自",
                "公式位置",
                "待核原因",
            ),
            list(_layout_rows(pair)),
        )
    if pair.chapters:
        yield (
            "章节证据",
            (
                "证据编号",
                "文档摘要",
                "块号",
                "版本",
                "章节路径",
                "表格",
                "行列",
                "XML 路径",
                "类型",
                "状态",
                "修订",
                "原文",
            ),
            list(_word_rows(pair)),
        )
    yield (
        "待核项",
        ("编号", "类别", "级别", "对象", "说明", "证据编号"),
        [
            (i.issue_id, i.code, i.severity, i.resolution_target, i.message, ref)
            for i in draft.validation.issues
            for ref in i.evidence_ids or [None]
        ],
    )
    yield (
        "系统覆盖",
        ("系统", "功能", "需求", "结论", "版本", "待核问题"),
        [
            (r["system"], r["function"], r["demand"], r["status"], r["choice"], question)
            for r in records.coverage(draft, {"rows": pair.native})
            for question in r["questions"] or [None]
        ],
    )
    yield (
        "运行记录",
        (
            "运行",
            "版本",
            "上级",
            "操作",
            "对象",
            "依据",
            "工程师",
            "决策",
            "核验",
            "运行清单",
            "经验",
            "确认回执",
            *(("变更值（JSON）", "生效补证摘要") if pair.audit_schema == 3 else ()),
        ),
        pair.history,
    )


def render(pair):
    audit, delivery = sheets.book(), sheets.book()
    first_page(audit, pair, audit=True)
    first_page(delivery, pair, audit=False)
    for name, labels, rows in audit_pages(pair):
        sheets.table(audit, name, labels, rows, widths=[34] * len(labels))
    return {AUDIT: sheets.encoded(audit), DELIVERY: sheets.encoded(delivery)}


def literal(sheet):
    if (
        sheet.sheet_state != "visible"
        or any(d.hidden for d in sheet.row_dimensions.values())
        or any(d.hidden for d in sheet.column_dimensions.values())
    ):
        raise Fault("OUTPUT_MISMATCH")
    for row in sheet:
        if any(c.value is not None and (c.data_type != "s" or c.hyperlink) for c in row):
            raise Fault("OUTPUT_MISMATCH")
        yield tuple(c.value for c in row)


def reopen(data, pair, *, audit, legacy=False):
    """Independently parse every flag in source order before collapsing any selections."""
    workbook = load_workbook(BytesIO(data), data_only=False, keep_links=False)
    try:
        extra = list(audit_pages(pair, legacy=legacy)) if audit else []
        name = DETAIL if audit else SHEET
        if workbook.sheetnames != [name, *[row[0] for row in extra]]:
            raise Fault("OUTPUT_MISMATCH")
        page = list(literal(workbook[name]))
        expected = pair.native if audit else pair.delivery
        if (
            len(page) != len(expected) + 2
            or page[0] != header(pair, "审核明细" if audit else "交付配置") + (None,) * 3
            or page[1] != LIBRARY
        ):
            raise Fault("OUTPUT_MISMATCH")
        picked = []
        for row, source in zip(page[2:], expected, strict=True):
            if row[:6] != cells(source) or row[6] not in (YES, NO if audit else None):
                raise Fault("OUTPUT_MISMATCH")
            if row[6] == YES:
                picked.append({"function_id": row[1], "config_revision_id": row[3]})
        selected = validate_selection_rows(picked)
        if selected != dict(pair.selected):
            raise Fault("OUTPUT_MISMATCH")
        for title, labels, rows in extra:
            if list(literal(workbook[title])) != [labels, *rows]:
                raise Fault("OUTPUT_MISMATCH")
        return selected
    finally:
        workbook.close()
