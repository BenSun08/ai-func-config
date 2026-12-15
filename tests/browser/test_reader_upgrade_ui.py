"""Offer a re-import path when the installed reader changed."""

from playwright.sync_api import expect

from tests.browser.pages import button, evidence, link, login
from tests.http_cases import start
from tests.integration.test_reader_upgrade import prior_reader


def test_reader_upgrade_requires_fresh_inputs_on_open_and_loaded_approval(
    site, tab, review_bundle, release, monkeypatch
):
    with prior_reader(monkeypatch, legacy=True):
        start(site, release, review_bundle, "complete")
        login(tab, site)
        link(tab, "打开 TRIAL").click()
        expect(button(tab, "批准此版本")).to_be_enabled()
    tab.get_by_label("审批理由").fill("核对资料")
    button(tab, "批准此版本").click()
    button(tab, "确认批准").click()
    expect(tab.get_by_role("alert")).to_contain_text("WORKBOOK_READER_CHANGED")
    expect(button(tab, "批准此版本")).to_be_disabled()
    expect(link(tab, "核对工作簿")).to_be_visible()
    tab.reload()
    expect(button(tab, "批准此版本")).to_be_disabled()
    expect(tab.get_by_text("请重新上传全部订单工作簿", exact=False)).to_be_visible()
    evidence(tab, "reader-upgrade")
    link(tab, "核对工作簿").click()
    expect(tab.get_by_text("更新订单工作簿", exact=True)).to_be_visible()
