"""Read corrective knowledge diagnostics on the recorded receipt, including historical data."""

import json
from contextlib import closing
from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import load_workbook
from openpyxl.styles import Color, Font, PatternFill
from playwright.sync_api import expect

from busconfig.workflow.files import digest
from tests.browser.pages import button, evidence, login
from tests.http_cases import knowledge_files

ANCHORS = Path(__file__).resolve().parents[1] / "fixtures/anchors"


def revised(kind):
    files = dict(data for _, data in knowledge_files(ANCHORS))
    manifest = json.loads(files["knowledge-inputs.json"])
    source = manifest[
        "attributes" if kind in {"value", "format_count", "scale", "zero"} else "experience"
    ]
    name = source["original_path"]
    with closing(load_workbook(BytesIO(files[name]))) as book:
        if kind == "value":
            cell = book["ConfigAttributes"]["G3"]
            assert cell.value is False
            cell.value = True
        elif kind == "format_count":
            cell = book["ConfigAttributes"]["G6"]
            assert cell.value == 0 and type(cell.value) is int
            cell.number_format = '0"1"'
        elif kind == "scale":
            from tests.integration.test_graphic_visibility import graphic

            sheet = book["ConfigAttributes"]
            assert sheet["G6"].value == 0
            sheet.conditional_formatting.add("G6", graphic("ink"))
        elif kind == "zero":
            sheet = book["ConfigAttributes"]
            assert sheet["G6"].value == 0
            sheet.sheet_view.showZeros = False
        elif kind == "styled_table":
            from tests.integration.test_native_tables import _table

            _table(book["Rules"], "A1:P2", header=True)
        elif kind == "conditional_ink":
            from tests.integration.test_conditional_ink import _overlay

            _overlay(book["Rules"], "O2", "omitted")
        elif kind == "hyperlink_ink":
            from tests.integration.test_native_link_colors import _mark

            _mark(book["Rules"], "O2", "internal")
        elif kind == "escape":
            book["Rules"]["P2"] = "_x0020_"
        elif kind == "partial_date":
            from datetime import date

            cell = book["Rules"]["E2"]
            cell.value = date(2025, 7, 8)
            cell.number_format = "hh:mm"
        elif kind == "tint":
            cell = book["Rules"]["O2"]
            cell.font = Font(color="000000")
            cell.fill = PatternFill("solid", fgColor=Color(theme=0, tint=-1))
        elif kind == "format_ink":
            cell = book["Rules"]["O2"]
            cell.font = Font(color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="000000")
            cell.number_format = "0;0;0;[Black]@"
        elif kind == "header-error":
            cell = book["Rules"]["O1"]
            assert cell.value == "review_state"
            cell.data_type = "e"
        elif kind == "merge":
            book["Rules"].merge_cells("N2:O2")
        elif kind == "format":
            book["Rules"]["O2"].number_format = '0;0;0;"DRAFT"'
        elif kind == "same":
            cell = book["Rules"]["O2"]
            cell.font = Font(color="252525")
            cell.fill = PatternFill("solid", fgColor="252525")
        elif kind == "hidden":
            book["Rules"].row_dimensions[2].hidden = True
        else:
            book["Rules"]["G2"] = "<i>PRIVATE-SYNTHETIC</i>"
        data = BytesIO()
        book.save(data)
    files[name] = data.getvalue()
    source["byte_hash"] = digest(files[name])
    files["knowledge-inputs.json"] = json.dumps(manifest).encode()
    return [("files", part) for part in files.items()], source


def record(site, parts):
    return site.request("POST", "/knowledge/imports", 201, key="draft", files=parts)


def cannot_release(site, draft, code="KNOWLEDGE_PUBLICATION_BLOCKED"):
    path = "/knowledge/imports/" + draft["import_id"]
    assert site.get(path)["issues"] == draft["issues"]
    assert site.get(path + "/contents", 409)["code"] == code
    command = dict(
        import_id=draft["import_id"],
        knowledge_snapshot_id=draft["snapshot_id"],
        reason="Attempted publication of unresolved synthetic data",
    )
    assert site.post("/knowledge/releases", "blocked", command, 409)["code"] == code
    assert not site.get("/knowledge/releases")["releases"]


@pytest.mark.parametrize(
    "kind,code,public_code,target,action",
    [
        (
            "value",
            "ATTRIBUTE_BODY_DISAGREEMENT",
            "ATTRIBUTE_BODY_CONFLICT",
            "ConfigAttributes!3",
            "正文",
        ),
        ("zero", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "ConfigAttributes!G6", "显示零值"),
        ("escape", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!P2", "转义"),
        ("hidden", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!2:2", "隐藏"),
        ("format", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!O2", "显示格式"),
        ("format_count", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "ConfigAttributes!G6", "舍入"),
        ("scale", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "ConfigAttributes!G6", "色阶"),
        ("partial_date", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!E2", "年月日"),
        ("styled_table", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!A1:P2", "表格样式"),
        ("hyperlink_ink", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!O2", "已访问链接"),
        ("tint", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!O2", "字体颜色"),
        ("format_ink", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!O2", "字体颜色"),
        ("conditional_ink", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!O2", "字体颜色"),
        ("same", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!O2", "字体颜色"),
        ("merge", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!N2:O2", "合并单元格"),
        ("header-error", "PARSE_INCOMPLETE", "PARSE_INCOMPLETE", "Rules!O1", "表头"),
        ("bad-rule", "RULE_INVALID", "RULE_INVALID", "Rules!2", "规则"),
    ],
)
def test_review_target_and_original_evidence(site, tab, kind, code, public_code, target, action):
    parts, source = revised(kind)
    draft = record(site, parts)
    assert not draft["releasable"]
    assert record(site, parts) == draft
    cannot_release(site, draft)
    issue = next(i for i in draft["issues"] if i["code"] == code)
    assert issue["severity"] == "BLOCKING"
    assert issue["public_code"] == public_code
    assert issue["scope"] == "knowledge"
    assert issue["resolution_target"] == target
    assert issue["document_id"] == source["document_id"]
    assert issue["evidence_ids"] and action in issue["message"]
    if kind == "header-error":
        assert "重复坐标" in issue["message"] and "冲突值" in issue["message"]
    if kind in {
        "scale",
        "partial_date",
        "format_count",
        "tint",
        "hidden",
        "merge",
        "zero",
        "escape",
        "hyperlink_ink",
        "conditional_ink",
    }:
        assert len(issue["message"]) <= 76
        assert "表头" not in issue["message"]
    assert "PRIVATE-SYNTHETIC" not in str(draft) and str(site.runner.store.root) not in str(draft)
    login(tab, site)
    path = site.url + "/app/knowledge/" + draft["import_id"]
    assert tab.goto(path).status == 200
    item = tab.locator("article.issue").filter(has_text=target).first
    for part in (target, code, public_code, action, source["document_id"], "重新导入"):
        expect(item).to_contain_text(part)
    expect(item).to_be_visible()
    expect(button(tab, "发布此版本")).to_have_count(0)
    assert "PRIVATE-SYNTHETIC" not in tab.content()
    assert str(site.runner.store.root) not in tab.content()
    item.scroll_into_view_if_needed()
    evidence(tab, "knowledge-" + kind)
    tab.set_viewport_size({"width": 390, "height": 844})
    assert tab.reload().status == 200
    expect(item).to_contain_text(target)
    assert tab.evaluate("document.body.scrollWidth <= innerWidth")
    item.scroll_into_view_if_needed()
    evidence(tab, "knowledge-mobile-" + kind)


def test_historic_eligible_receipt_must_pass_current_visibility(site, tab, monkeypatch):
    from busconfig.knowledge.authoring import AuthoringBook

    parts, _ = revised("hidden")
    with monkeypatch.context() as old:
        old.setattr(AuthoringBook, "visibility", lambda *_: {})
        original = record(site, parts)
        assert original["releasable"] and not original["issues"]
    assert record(site, parts) == original
    cannot_release(site, original, "KNOWLEDGE_CONTENT_CONFLICT")
    login(tab, site)
    assert tab.goto(site.url + "/app/knowledge/" + original["import_id"]).status == 200
    expect(tab.get_by_text("原始文件不符合当前校验规则", exact=False)).to_be_visible()
    expect(button(tab, "发布此版本")).to_have_count(0)
    revised_record = site.request("POST", "/knowledge/imports", 201, key="new", files=parts)
    assert not revised_record["releasable"]
    assert revised_record["snapshot_id"] != original["snapshot_id"]


def test_legacy_blocker_keeps_its_original_terse_receipt(site, tab, monkeypatch):
    from busconfig.api import knowledge

    parts, _ = revised("value")
    with monkeypatch.context() as old:
        old.setattr(
            knowledge,
            "review_issue",
            lambda issue, *_: dict(
                code=issue.code, severity=issue.severity, evidence_ids=issue.evidence_ids
            ),
        )
        original = record(site, parts)
    assert original == record(site, parts)
    cannot_release(site, original)
    login(tab, site, "viewer")
    assert tab.goto(site.url + "/app/knowledge/" + original["import_id"]).status == 200
    expect(tab.get_by_text("旧版回执", exact=False)).to_be_visible()
    expect(tab.get_by_text("ATTRIBUTE_BODY_DISAGREEMENT", exact=True)).to_be_visible()
    expect(button(tab, "发布此版本")).to_have_count(0)


@pytest.mark.parametrize("kind", ["conflict-text", "duplicate", "owner", "source-name"])
def test_semantic_diagnostics_use_the_actual_source(site, tab, kind):
    files = dict(data for _, data in knowledge_files(ANCHORS))
    manifest = json.loads(files["knowledge-inputs.json"])
    if kind == "source-name":
        source = manifest["compositions"]
        new_name = "Rules!composition.yaml"
        files[new_name] = files.pop(source["original_path"])
        source["original_path"] = new_name
        source["layout_profile"] = "wrong-layout"
        targets = {new_name}
    else:
        source = manifest["experience"]
        name = source["original_path"]
        with closing(load_workbook(BytesIO(files[name]))) as book:
            rules = book["Rules"]
            if kind == "duplicate":
                rules.append([cell.value for cell in rules[2]])
                targets = {"Rules!2", "Rules!9"}
            elif kind == "owner":
                rules["I3"] = '{"function_id":"F-CALL","config_revision_id":"PULSE.1"}'
                targets = {"Rules!3"}
            else:
                rules["H2"] = '{"op":"eq","path":"RULE_CARDINALITY_CONFLICT","value":true}'
                targets = {"Rules!2"}
            data = BytesIO()
            book.save(data)
        files[name] = data.getvalue()
        source["byte_hash"] = digest(files[name])
    files["knowledge-inputs.json"] = json.dumps(manifest).encode()
    draft = record(site, [("files", part) for part in files.items()])
    cannot_release(site, draft)
    login(tab, site, "viewer")
    assert tab.goto(site.url + "/app/knowledge/" + draft["import_id"]).status == 200
    issues = tab.locator("article.issue")
    expect(issues).to_have_count(len(targets))
    for target in targets:
        item = issues.filter(has_text=target)
        expect(item).to_contain_text(source["document_id"])
        expect(item).to_contain_text(
            "COMPOSITION_INVALID" if kind == "source-name" else "RULE_INVALID"
        )
        if kind != "source-name":
            expect(item).not_to_contain_text("未提供")
        expect(item).not_to_contain_text("RULE_CARDINALITY_CONFLICT")
    expect(button(tab, "发布此版本")).to_have_count(0)
