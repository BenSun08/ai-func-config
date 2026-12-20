"""Conflicting source evidence cannot be repaired with either applicability answer."""

from playwright.sync_api import expect

from tests.browser.pages import evidence, link, login
from tests.integration.test_native_profiles_http import run_sources
from tests.integration.test_scoped_claims import _rows


def test_contradictory_demand_points_to_source_repair(tab, site, release, tmp_path):
    docs = _rows(tmp_path, "功能 F-TAG 缺席\nSET connector = J7", signed=False)
    _, _, parent = run_sources(site, release, docs)
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 F-TAG").click()
    expect(tab.get_by_text("确认适用范围", exact=True)).to_have_count(0)
    expect(tab.locator('form[data-operation="demand"]')).to_have_count(0)
    remedy = link(tab, "核对并重新上传资料")
    expect(remedy).to_be_visible()
    remedy.scroll_into_view_if_needed()
    evidence(tab, "demand-conflict")
    tab.set_viewport_size({"width": 390, "height": 844})
    remedy.scroll_into_view_if_needed()
    assert tab.evaluate("document.body.scrollWidth <= innerWidth")
    evidence(tab, "demand-conflict-mobile")
    remedy.click()
    expect(tab.get_by_label("订单工作簿", exact=True)).to_be_attached()
    assert site.get("/orders/TRIAL")["working_revision_id"] == parent["decision_revision_id"]
