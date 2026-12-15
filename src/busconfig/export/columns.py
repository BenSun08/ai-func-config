"""Caption, machine field and width for each report column, in display order."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Sheet:
    title: str
    heading: str
    guide: str
    fields: tuple[tuple[str, str, int], ...]

    @property
    def keys(self):
        return tuple(key for key, _, _ in self.fields)


RESULTS = Sheet(
    "Configuration Results",
    "01   配置结果     /     Configuration Results",
    "● 已选   × 未选   ? 待定功能无已选项    ·    以 selection_state 和 candidate_status 为准",
    (
        ("function_id", "功能", 18),
        ("config_revision_id", "配置版本", 23),
        ("demand_state", "需求", 20),
        ("selection_state", "选择状态", 21),
        ("candidate_status", "候选结论", 23),
        ("selected", "已选", 13),
        ("symbol", "标记", 12),
        ("decision_summary", "判断依据", 38),
        ("evidence_grade", "证据等级", 33),
        ("issue_keys", "待办编号", 26),
        ("critical_differences", "不符或未知的条件", 34),
        ("missing_conflicts", "缺失与冲突", 86),
        ("demand_basis", "需求依据", 45),
        ("demand_keys", "需求证据", 30),
        ("evidence_keys", "定义与检查证据", 30),
        ("review_state", "人工输入状态", 25),
        ("reviewer", "复核人", 25),
        ("review_reason", "人工依据", 48),
        ("resolution", "决策结论", 28),
        ("function_heading", "功能库标题", 38),
        ("configuration_id", "配置 ID", 23),
        ("revision", "版次", 16),
        ("document_id", "定义文档", 38),
        ("source_locator", "定义位置", 67),
        ("issue_ids", "问题完整 ID", 130),
    ),
)

EVIDENCE = Sheet(
    "Match Evidence",
    "02   比对证据     /     Match Evidence",
    "查找 E- 编号可追溯来源    ·    续文按 T- 编号和 part 顺序拼接    ·    数值列使用 JSON",
    (
        ("entry_kind", "记录类型", 24),
        ("config_revision_id", "配置版本", 23),
        ("target", "检查目标", 24),
        ("order_value", "订单值", 23),
        ("candidate_value", "候选值", 23),
        ("outcome", "结果", 19),
        ("method", "验证方法", 27),
        ("source_locator", "原始位置与范围", 42),
        ("evidence_key", "证据编号", 19),
        ("evidence_keys", "相关证据", 32),
        ("excerpt", "原文与续文", 63),
        ("reason", "依据", 48),
        ("function_id", "功能", 19),
        ("scope", "范围", 37),
        ("order_state", "订单值状态", 21),
        ("candidate_state", "候选值状态", 21),
        ("order_unit", "订单单位", 18),
        ("candidate_unit", "候选单位", 21),
        ("comparator", "比较器", 32),
        ("role", "条件类型", 28),
        ("applicable", "适用", 18),
        ("review_state", "审阅状态", 22),
        ("actor", "操作人", 31),
        ("version", "版本", 39),
        ("document_id", "来源文档", 42),
        ("record_id", "记录完整 ID", 49),
        ("subject_id", "对象 ID", 42),
        ("requirement_id", "要求 ID", 42),
        ("verification_scope", "验证范围", 43),
        ("detail", "补充信息", 54),
        ("part", "续文分段", 14),
        ("parts", "总段数", 14),
    ),
)

ISSUES = Sheet(
    "Open Issues",
    "03   待处理问题     /     Open Issues",
    "按严重性、功能或问题代码筛选    ·    问题的依据见 Match Evidence 中对应 E- 编号",
    (
        ("severity", "严重性", 17),
        ("code", "问题代码", 40),
        ("message", "待确认事项", 46),
        ("resolution_target", "处理对象", 32),
        ("evidence_keys", "证据编号", 34),
        ("link_count", "证据数", 17),
        ("origin", "问题来源", 19),
        ("function_id", "关联功能", 20),
        ("issue_key", "待办编号", 17),
        ("config_revision_ids", "关联功能的配置", 27),
        ("requirement_id", "要求 ID", 42),
        ("issue_id", "问题完整 ID", 55),
        ("scope", "范围", 42),
    ),
)

COVERAGE = Sheet(
    "Coverage",
    "04   要求覆盖     /     Coverage",
    "查看原始、派生和残留要求    ·    选中配置与已验证覆盖分别列示",
    (
        ("entry_kind", "要求来源", 19),
        ("action", "要求内容", 47),
        ("function_id", "关联功能", 18),
        ("config_revision_ids", "关联已选版本", 25),
        ("coverage_state", "覆盖结论", 22),
        ("method", "验证方法", 31),
        ("evidence_keys", "相关证据", 32),
        ("covered_revisions", "已验证版本", 24),
        ("condition", "条件", 44),
        ("timing", "时序", 22),
        ("scope", "范围", 42),
        ("extraction_status", "提取状态", 30),
        ("source_locator", "原始位置", 45),
        ("issue_keys", "关联功能待办", 28),
        ("requirement_id", "要求 ID", 49),
    ),
)

MANIFEST = Sheet(
    "Run Manifest",
    "05   版本清单     /     Run Manifest",
    "决策时间和审批时间使用 UTC    ·    对照文档 ID、版次及摘要可复核本次导出",
    (
        ("section", "类别", 21),
        ("key", "字段", 32),
        ("value", "记录值", 88),
        ("description", "说明或文档角色", 42),
    ),
)

SHEETS = (RESULTS, EVIDENCE, ISSUES, COVERAGE, MANIFEST)
