"""Review actions follow current source conflicts, not speculative choices."""

from playwright.sync_api import expect

from tests.browser.pages import button, link, login
from tests.integration.test_native_profiles_http import run_sources
from tests.integration.test_negative_activation import ABSENT, _relay
from tests.integration.test_rejected_dependency import rejected_indicator


def test_rejected_guard_allows_consistent_demand_answer(site, tab, tmp_path, native_bundle):
    rid, issue = rejected_indicator(site, tmp_path, native_bundle, signed=False)
    login(tab, site)
    tab.goto(site.url + "/app/decisions/" + rid)
    card = tab.locator("#issue-" + issue.issue_id)
    for drill_down in (False, True):
        if drill_down:
            tab.set_viewport_size({"width": 390, "height": 844})
            link(tab, "审核 F-LAMP").click()
        expect(card).to_contain_text("已拒绝的搜索分支")
        assert "INK.2" in card.inner_text() and "阻止审批" in card.inner_text()
        expect(link(card, "查看原始行")).to_have_count(2)
        card.locator("summary").click()
        assert issue.message in card.inner_text()
        assert tab.evaluate("document.body.scrollWidth <= innerWidth")
    expect(link(tab, "核对并重新上传资料")).to_have_count(0)
    tab.get_by_text("确认适用范围", exact=True).click()
    tab.get_by_label("是否需要此功能").select_option("no")
    tab.get_by_label("需求依据").fill("合成资料中的明确缺席声明")
    tab.get_by_label("确认理由").fill("本单不装呼叫灯")
    button(tab, "确认需求").click()
    expect(tab.get_by_text("已排除", exact=True).first).to_be_visible()
    current = site.get("/orders/TRIAL")["working_revision_id"]
    result = site.get("/decisions/" + current)
    assert current != rid and result["input_generation"] == 2
    assert result["review"]["demands"][0]["required"] is False
    assert not result["can_approve"]


def test_required_participant_still_needs_source_repair(site, tab, tmp_path, release):
    _, _, info = run_sources(site, release, _relay(tmp_path, ABSENT, "v1"))
    [issue] = [i for i in info["issues"] if i["code"] == "DEPENDENCY_CONFLICT"]
    login(tab, site)
    tab.goto(site.url + "/app/decisions/" + info["decision_revision_id"])
    link(tab, "审核 F-LAMP").click()
    expect(tab.locator("#issue-" + issue["issue_id"])).not_to_contain_text("已拒绝的搜索分支")
    expect(tab.locator('form[data-operation="demand"]')).to_have_count(0)
    expect(link(tab, "核对并重新上传资料")).to_be_visible()
