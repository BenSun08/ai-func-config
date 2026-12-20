"""Formatting and grouping only. The domain and HTTP commands own all decisions."""

import json
from collections import Counter, defaultdict
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone

from busconfig.domain.serialization import canonical_json

LABELS = {
    "F-TAG": "站牌照明",
    "F-LEVEL": "层架灯亮度",
    "F-BEACON": "通道与桌面信标",
    "F-CALL": "停车请求计数",
    "F-LAMP": "呼叫灯",
    "RUN": "原始资料选配",
    "REVIEW": "人工复核",
    "DRAFT": "草稿",
    "REVIEW_READY": "可审批",
    "APPROVED": "已批准",
    "SUPERSEDED": "历史版本",
    "REQUIRED": "需要",
    "NOT_REQUIRED": "不需要",
    "UNDETERMINED": "尚未确认",
    "PROPOSED": "已有选择",
    "EXCLUDED": "已排除",
    "NEEDS_EVIDENCE": "证据不足",
    "AMBIGUOUS_CHOICE": "等待选择",
    "CONFLICT": "存在冲突",
    "NO_MATCH_FOUND": "未找到匹配项",
    "LIBRARY_GAP_CONFIRMED": "已确认知识库缺口",
    "KNOWN": "有值",
    "MISSING": "缺失",
    "NOT_APPLICABLE": "不适用",
    "PASS": "通过",
    "FAIL": "未通过",
    "UNKNOWN": "未知",
    "CURRENT": "当前",
    "CURRENT_ORDER": "本单",
    "HISTORICAL": "历史",
    "HISTORICAL_REFERENCE": "仅历史参考",
    "PLANNED_USE": "规划用途",
    "BLOCKING": "阻止审批",
    "INFO": "提示",
    "INGEST": "导入资料",
    "ASSESS": "评估候选",
    "PLAN": "全单选配",
    "VALIDATE": "独立校验",
    "QUEUED": "排队中",
    "RUNNING": "运行中",
    "SUCCEEDED": "已完成",
    "WAITING_REVIEW": "待审核",
    "FAILED": "失败",
    "CANCELLED": "已取消",
    "EXPIRED": "已过期",
    "READY": "可下载",
    "REPLACE": "替换选择",
    "CLEAR": "清空选择",
    "CLARIFY": "澄清资料",
    "CONFIRM": "确认缺口",
    "PROPOSE": "生成提案",
    "CREATE": "创建",
    "CONFIRMED": "已确认",
    "UNREVIEWED": "待核实",
    "viewer": "只读用户",
    "editor": "资料编辑员",
    "reviewer": "审核员",
    "driver": "驱动方式",
    "socket": "接口",
    "while_enabled": "启用期间持续点亮",
}


_GUIDANCE = {
    "AMBIGUOUS_CHOICE": "多个方案都符合要求，请核对差异后明确选择。",
    "INCOMPLETE_SELECTION": "当前方案还不能满足整单要求，请逐项核对待审功能。",
    "MISSING_REQUIRED_SELECTION": "必需功能尚未选配，需确认一个可行配置。",
    "UNCOVERED_REQUIREMENT": "有原始需求未得到覆盖，请核对引文和对应的检查。",
    "SOURCE_CONFLICT": "来源记录相互冲突，请核实版本和适用范围。",
    "AMBIGUOUS_JOIN": "无法唯一关联设备，请核对设备和角色标识。",
    "UNPARSED_REQUIREMENT": "原文仍有未解析的要求，请核实后更新资料。",
    "BASELINE_MISSING": "找不到引用的基线版本，请核对原文并补充对应版本。",
    "CURRENT_DESCRIPTION_MISSING": "请补充本单的逻辑说明。变更标记或基线引用无法说明本单逻辑。",
    "UNMAPPED_REQUIREMENT": "请核对本行的设备标识和原文，确认应由哪个功能处理。",
    "CATALOG_UNKNOWN_REQUIREMENT": "功能不在本次知识库中，请核对原始标识与目录版本。",
    "RESIDUAL_DEMAND": "原始需求仍待处理，请核实本行资料后再次运行。",
    "UNKNOWN_REQUIRED_FIELD": "缺少必须核实的字段，请补充证据。",
    "UNSUPPORTED_BEHAVIOR_CHECK": "无法自动核验此行为，请检查可用的人工核验范围。",
    "PARSE_INCOMPLETE": "存在未完整读取的区域，请修正后重新导入。",
    "SEARCH_LIMIT_REACHED": "搜索达到上限，当前结果不能证明知识库缺项。",
    "NO_MATCH_FOUND": "未找到符合条件的版本，请核实搜索范围。",
    "LIBRARY_GAP_CONFIRMED": "知识库存在已确认的缺口，请补足定义后重新审核。",
    "DEPENDENCY_CONFLICT": "依赖条件不满足，请核对关联功能。",
    "RESOURCE_CONFLICT": "配置间存在资源冲突，请核对占用情况。",
}


def guidance(issue):
    # Stored import receipts carry JSON objects, live reports carry typed issues.
    if isinstance(issue, Mapping):
        return _GUIDANCE.get(issue["code"], issue["message"])
    return _GUIDANCE.get(issue.code, issue.message)


def label(key):
    return LABELS.get(key, key)


def short(key):
    if not key:
        return "无"
    return key if len(key) <= 24 else key[:12] + "…" + key[-7:]


def display(value, state=None):
    if state and state != "KNOWN":
        return label(state)
    if value is None:
        return "未提供"
    if type(value) is bool:
        return "是 · true" if value else "否 · false"
    if type(value) in {int, float}:
        return f"{value} · 数值"
    if isinstance(value, str):
        return value if value.strip() else "空白文本"
    return canonical_json(value).decode("utf-8")


def local_time(instant):
    if isinstance(instant, str):
        instant = datetime.fromisoformat(instant)
    return instant.astimezone(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")


def inventory(data):
    def rank(a):
        if a["function_id"] in data["selections"]:
            return 1
        return 2 if a["resolution"] == "EXCLUDED" else 0

    return sorted(data["assessments"], key=rank)


def allocation_instances(decision):
    """Identify the same device in the finding and in the correction menu."""
    facts = {f["fact_id"]: f for f in decision["facts"]}
    counts = Counter(f["property"] for f in facts.values())
    labels = {}
    labelled_facts = set()
    for issue in decision["issues"]:
        if issue.code != "ALLOCATION_FIELD_CONFLICT":
            continue
        matched = [facts[ref] for ref in issue.evidence_ids if ref in facts]
        if len(matched) == 1 and counts[matched[0]["property"]] > 1:
            labels[issue.issue_id] = matched[0]["subject_id"]
            # A conflict can share its field with a different function.
            # The correction menu only sees the local editable subset.
            labelled_facts.add(matched[0]["fact_id"])
    return labels, labelled_facts


def issue_sources(rows):
    """Link each finding to all its native rows and show the cells it cites."""
    links = defaultdict(list)
    for row in rows:
        blocks = {b.block_id: b for b in row["blocks"]}
        for entry in row["clauses"]:
            clause = entry["clause"]
            for issue_id in entry["issue_ids"]:
                links[issue_id].append(
                    (clause.clause_id, [blocks[clause.source_span.block_id]], [clause])
                )
        for finding in row["source_issues"]:
            cells = [b for b in row["blocks"] if b.block_id in finding["block_ids"]]
            links[finding["issue_id"]].append(
                (row["blocks"][0].block_id, cells, finding["clauses"])
            )
    return links


def _differences(candidates):
    # Show literal key/value pairs only for the simple two-line Mica table layout.
    # Retain the original block text and all formal checks independently.
    rows = {}
    for c in candidates:
        text = c["definition"].behavior.strip("\n").split("\n")
        if len(text) % 2 or text[0] != "config_id" or len(set(text[::2])) != len(text) // 2:
            continue
        for key, value in zip(text[2::2], text[3::2], strict=True):
            rows.setdefault(key, {})[c["config_revision_id"]] = value
    return [(name, cells, len(set(cells.values())) > 1) for name, cells in rows.items()]


def correction_fields(detail):
    packet = detail["packet"]
    if not packet:
        return []
    conditions = {s.target: s for s in packet.context.conditions}
    targets = detail["correctable_facts"]
    return [
        (fact, conditions[targets[fact.fact_id]])
        for fact in detail["facts"]
        if fact.fact_id in targets
    ]


def _evidence_key(block):
    # Put the main requirement and selection facts first. The recorded
    # ledger order and exact spans are preserved outside this view.
    field = block.formatting.get("header")
    priority = {"Control description": 0, "Socket": 1, "Current connection": 1, "Fitted": 2}
    locator = block.locator
    return (
        not bool(block.raw_text.strip()),
        priority.get(field, 3),
        locator.sheet if locator.kind == "xlsx" else "",
        locator.cells if locator.kind == "xlsx" else (str(locator.block_index),),
    )


def comparison(detail):
    fields = correction_fields(detail)
    candidates = detail["candidates"]
    docs = {d.document_id: d for d in detail["documents"]}
    selected = detail["selected"]
    return dict(
        corrections=fields,
        duplicates=Counter(f.property for f, _ in fields),
        attributes=_differences(candidates),
        eligible=any(c["eligible"] and c["config_revision_id"] != selected for c in candidates),
        manual=[chk for chk in detail["differences"] if chk["manual_available"]],
        docs=docs,
        sources=sorted(detail["evidence"], key=_evidence_key),
        # Coverage failures can target either the owner or an original requirement.
        requirement_targets={
            detail["function_id"],
            *(r.requirement_id for r in detail["requirements"]),
        },
        demand_reviewed=bool(
            detail["review"]
            and any(x.function_id == detail["function_id"] for x in detail["review"].demands)
        ),
    )


def raw_json(obj):
    return json.dumps(json.loads(canonical_json(obj)), ensure_ascii=False, indent=2)
