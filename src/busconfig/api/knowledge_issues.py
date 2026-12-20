"""Corrective knowledge diagnostics. Keep native IDs, never exception or cell text."""

from busconfig.domain.contracts import Issue
from busconfig.knowledge.snapshots import KnowledgeInputs

_GUIDANCE = {
    "ATTRIBUTE_BODY_CONFLICT": "属性值与配置正文不一致。请核对引用段落、值和单位，纠正原表。",
    "ATTRIBUTE_REVIEW_REQUIRED": "属性仍有冲突或未确认。请核实取值和审核状态。",
    "DUPLICATE_ATTRIBUTE": "同一范围内有重复属性。请逐项核对原表并消除重复。",
    "INVALID_ATTRIBUTE_ROW": "属性行无法读取。请核对字段类型、单位、适用范围和原始值。",
    "LIBRARY_SOURCE_MISMATCH": "引用与功能库不符。请核对原文编号、版本和文件指纹。",
    "CONFIG_OWNER_OR_REVISION_INVALID": "配置版本无法对应功能。请核对功能标识和所属版本。",
    "RULE_INVALID": "规则内容无法通过检查。请核对条件、动作、引用和审核记录。",
    "RULE_CARDINALITY_CONFLICT": "规则要求同一功能使用多个配置。请核对依赖和排斥关系。",
    "DEPENDENCY_CONFLICT": "规则要求启用该功能，同时排除了全部可选版本。请核对生效范围和例外。",
    "COMPOSITION_INVALID": "组合定义无效。请核对参与功能、接口和审核记录。",
    "SOURCE_ID_COLLISION": "来源标识重复。请对照导入清单核实原始编号和引用。",
    "INVALID_HEADERS": "表头与声明的格式不一致。请核对列名、重复列和多余列。",
    "INVALID_XLSX": "工作簿结构无法确认。请核对工作表、样式、主题引用和数字精度，再重新导入。",
    "INVALID_SHEET": "缺少必要的数据工作表。请对照模板核对表名，确认没有用图表页替代数据表。",
    "EMPTY_SHEET": "未找到有效数据行。请补充经过审核的原始记录。",
    "XLSX_WORKSHEET_LIMIT": "工作表超过读取上限。请核对数据范围和多余的整行或整列格式。",
    "LIBRARY_INVALID": "功能库不完整或版本不一致。请核对正文、修订策略和准入版本清单。",
    "ENGINEERING_REVIEW_INVALID": "工程核验记录无效。请核对配置版本、来源和适用条件。",
}


def _document(issue, inputs, library_issues):
    target = issue.resolution_target
    if issue.code == "SOURCE_ID_COLLISION":
        return None
    if issue.code in {"DEPENDENCY_CONFLICT", "RULE_CARDINALITY_CONFLICT", "RULE_INVALID"}:
        return inputs.experience
    if issue.issue_id in library_issues:
        return inputs.library
    if issue.code in {
        "ATTRIBUTE_IMPORT_INVALID",
        "ATTRIBUTE_PROFILE_INVALID",
        "LIBRARY_UNRESOLVED",
    }:
        return inputs.attributes
    # A legal basename can start with 'Rules!' or look like another sheet.
    for doc in (inputs.library, inputs.attributes, inputs.experience, inputs.compositions):
        if target == doc.original_path:
            return doc
    table = target.partition("!")[0]
    if table in {"ConfigAttributes", "AttributeDefinitions"}:
        return inputs.attributes
    if table == "Rules":
        return inputs.experience
    if target == inputs.attributes.document_id:
        return inputs.attributes
    return None


def _workbook_guidance(issue):
    # Read only the fixed diagnostic that follows the exact target. Neither
    # raw cell content nor exception messages belong in the response.
    reason = issue.message.removeprefix(f"{issue.resolution_target}: ").partition(". ")[0]
    if reason == "table style requires review":
        action = "请移除表格样式或转换为普通区域，逐项核对表头和原始值。"
    elif reason.startswith("hyperlink "):
        action = "请移除超链接或调整链接和已访问链接的字体颜色，确保文字与底色有足够对比度。"
    elif reason.endswith("font color may obscure the value"):
        action = "请调整字体颜色与底色的对比度，并检查色阶、数据条和条件格式。"
    elif reason.endswith(
        ("number format may obscure the value", "date format may change the text")
    ):
        action = "请核对显示格式。避免舍入和缩放，保留年月日、时间精度和完整文字。"
    elif reason in {"invalid numeric value", "invalid numeric value or precision"}:
        action = "请核对数字的原始值和精度。不要用舍入后的数值替代原件。"
    elif reason in {
        "data bar hides the value",
        "icon set hides the value",
        "conditional data bar hides the value",
        "conditional icon set hides the value",
    }:
        action = "请在数据条或图标集的显示设置中保留单元格数值。"
    elif reason == "worksheet view may hide numeric zero":
        action = "请在工作表的显示设置中开启“显示零值”，并核对该单元格的数值。"
    elif reason == "ambiguous escaped text":
        action = "请核对原文中的转义字符，确认表格显示的文字与实际保存的内容一致。"
    elif reason == "merged cells":
        action = "请拆分数据区的合并单元格，逐行核对原始值。"
    elif reason.startswith("hidden "):
        action = "请取消隐藏工作表和行列，检查行高列宽，再核对原始值。"
    elif reason.endswith("strikethrough"):
        action = "请核对删除线标记，只保留确认仍有效的内容。"
    else:
        action = "请核对表头、公式、日期、错误值、重复坐标和冲突值，并检查工作表的显示格式。"
    return action + "核实后请重新导入。"


def review_issue(issue: Issue, inputs: KnowledgeInputs, library_issues: set[str]) -> dict:
    """Only structured native targets and curated explanations cross this boundary."""
    source = _document(issue, inputs, library_issues)
    message = _GUIDANCE.get(issue.public_code)
    if not message and source is inputs.library:
        message = "无法确认原文内容。请核对功能库中对应位置的结构、修订和完整性。"
    elif issue.code == "PARSE_INCOMPLETE":
        message = _workbook_guidance(issue)
    return dict(
        code=issue.code,
        public_code=issue.public_code,
        severity=issue.severity,
        scope=issue.scope,
        evidence_ids=issue.evidence_ids,
        document_id=source.document_id if source else None,
        resolution_target=issue.resolution_target,
        message=message or "此处资料未通过检查。请对照原件核实标识、版本和内容。",
    )
