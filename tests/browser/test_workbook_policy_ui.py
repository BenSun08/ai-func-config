"""Recovery for previously reviewed documents under a newer input policy."""

from playwright.sync_api import expect

from tests.browser.pages import button, link, login
from tests.integration.test_workbook_policy import former_policy, old_approval, old_knowledge


def test_retired_workbook_closes_first_approval(site, tab, review_bundle, release, monkeypatch):
    with former_policy(monkeypatch):
        old_approval(site, release, review_bundle)
        login(tab, site)
        link(tab, "打开 TRIAL").click()
        expect(button(tab, "批准此版本")).to_be_enabled()
    tab.get_by_label("审批理由").fill("复核旧资料")
    button(tab, "批准此版本").click()
    button(tab, "确认批准").click()
    expect(tab.get_by_role("alert")).to_contain_text("WORKBOOK_POLICY_CHANGED")
    expect(tab.get_by_role("alert")).to_contain_text("隐藏内容和删除线")
    expect(tab.get_by_role("alert")).to_contain_text("公式范围和显示格式", timeout=2500)
    expect(button(tab, "批准此版本")).to_be_disabled()
    link(tab, "核对工作簿").click()
    expect(tab.get_by_text("更新订单工作簿", exact=True)).to_be_visible()


def test_policy_visible_before_approval(site, tab, review_bundle, release, monkeypatch):
    with former_policy(monkeypatch):
        path, _ = old_approval(site, release, review_bundle)
    info = site.get(path.removesuffix("/approvals"))
    assert info["approval_eligible"] and info["current"] and not info["can_approve"]
    assert info["state"] == "DRAFT" and info["source_problem"] == "WORKBOOK_POLICY_CHANGED"
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    expect(button(tab, "批准此版本")).to_be_disabled()
    expect(tab.get_by_text("文件类型、重复单元格、隐藏内容和删除线", exact=False)).to_be_visible()
    expect(tab.get_by_text("公式范围和显示格式", exact=False)).to_be_visible(timeout=2500)
    link(tab, "核对工作簿").click()
    expect(tab.get_by_text("更新订单工作簿", exact=True)).to_be_visible()

    tab.context.clear_cookies()
    login(tab, site, "viewer")
    link(tab, "打开 TRIAL").click()
    expect(tab.get_by_text("请联系资料编辑员或审核员", exact=False)).to_be_visible()
    link(tab, "核对工作簿").click()
    expect(tab.get_by_role("heading", name="资料映射")).to_be_visible()
    expect(tab.get_by_text("更新订单工作簿", exact=True)).to_have_count(0)


def test_old_knowledge_shows_review_and_recovery(site, tab, review_bundle, monkeypatch):
    with former_policy(monkeypatch):
        old, cmd, _ = old_knowledge(site, review_bundle, True)
    login(tab, site)
    assert tab.goto(site.url + "/app/knowledge/" + old["import_id"]).status == 200
    expect(tab.get_by_text("不符合当前校验规则", exact=False)).to_be_visible()
    expect(tab.get_by_text(cmd["reason"], exact=False)).to_be_visible()
    expect(button(tab, "发布此版本")).to_have_count(0)
