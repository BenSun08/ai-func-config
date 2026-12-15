"""Recovery is tied to the submitted review, independent of a particular tab."""

from playwright.sync_api import expect

from tests.browser.pages import button, evidence, link, login
from tests.integration.test_resume_clarification import interrupt


def test_pending_answer_is_recoverable_without_the_original_tab(
    tab, site, release, review_bundle, monkeypatch
):
    base, _ = interrupt(site, release, review_bundle, monkeypatch)
    login(tab, site, "editor")
    link(tab, "打开 TRIAL").click()
    expect(tab.get_by_text("已保存更正，等待校验", exact=True)).to_be_visible()
    expect(button(tab, "开始运行")).to_be_disabled()
    expect(button(tab, "继续校验已保存的更正")).to_have_count(0)
    tab.context.clear_cookies()
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    expect(tab.get_by_text("已保存更正，等待校验", exact=True)).to_be_visible()
    expect(tab.get_by_text("Verified fitting", exact=False)).to_be_visible()
    expect(button(tab, "开始运行")).to_be_disabled()
    assert "lost-tab-key" not in tab.content()
    evidence(tab, "pending")
    button(tab, "继续校验已保存的更正").click()
    expect(tab.get_by_role("status")).to_contain_text("已恢复")
    expect(tab.get_by_text("INK.1", exact=True)).to_be_visible()
    after = site.get("/orders/TRIAL")
    assert (
        not after["pending_clarification"]
        and after["input_generation"] == base["expected_generation"]
    )
    assert len(after["revisions"]) == 2
    assert after["current_revision_id"] != base["expected_decision_revision_id"]
