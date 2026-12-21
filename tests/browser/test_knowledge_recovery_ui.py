"""Use the visible recovery actions, including pages opened before a policy change."""

from playwright.sync_api import expect

from tests.browser.pages import button, evidence, link, login
from tests.http_cases import create, start
from tests.knowledge_cases import former_catalog, replacement_catalog


def test_old_approval_tab_and_unassessed_function_are_read_only(
    site, tab, review_bundle, monkeypatch, tmp_path
):
    with former_catalog(monkeypatch, review_bundle, tmp_path) as legacy:
        view = start(site, legacy, review_bundle, "complete")
        login(tab, site)
        link(tab, "打开 TRIAL").click()
        expect(button(tab, "批准此版本")).to_be_enabled()
    tab.get_by_label("审批理由").fill("核对旧版报告")
    button(tab, "批准此版本").click()
    button(tab, "确认批准").click()
    expect(tab.get_by_role("alert")).to_contain_text("KNOWLEDGE_REVIEW_REQUIRED")
    expect(button(tab, "批准此版本")).to_be_disabled()
    link(tab, "核对知识库").click()
    expect(button(tab, "开始运行")).to_be_disabled()
    expect(tab.get_by_text("请先登记可用的知识版本。", exact=False)).to_be_visible()
    expect(tab.locator("form[data-operation=upload]")).to_have_count(0)
    newer = replacement_catalog(review_bundle)
    site.runner.repo.install(newer)
    link(tab, "全单审核").click()
    expect(tab.get_by_text("此知识版本仅供追溯", exact=True)).to_be_visible()
    expect(tab.get_by_text("原报告通过。", exact=False)).to_be_visible()
    expect(button(tab, "批准此版本")).to_be_disabled()
    for owner in ("F-LEVEL", "F-TAG"):
        link(tab, "审核 " + owner).click()
        expect(tab.get_by_text("此知识版本仅供追溯", exact=True)).to_be_visible()
        expect(button(tab, "预览影响")).to_have_count(0)
        expect(tab.locator("form[data-operation=demand]")).to_have_count(0)
        link(tab, "全单审核").click()
    link(tab, "订单资料").click()
    selector = tab.locator("form[data-operation=rebind]")
    expect(selector).to_be_visible()
    selector.get_by_label("关联知识库", exact=True).select_option(newer.snapshot_id)
    selector.get_by_label("关联原因", exact=True).fill("使用复核后的资料")
    button(tab, "保存关联").click()
    expect(button(tab, "开始运行")).to_be_enabled()
    assert site.get("/decisions/" + view["decision_revision_id"])["state"] == "SUPERSEDED"


def test_empty_order_can_import_and_select_an_eligible_replacement(
    site, tab, review_bundle, monkeypatch, tmp_path
):
    with former_catalog(monkeypatch, review_bundle, tmp_path) as legacy:
        site.runner.repo.install(legacy)
        create(site, legacy.snapshot_id)
    new = replacement_catalog(review_bundle)
    site.runner.repo.install(new)
    tab.set_viewport_size({"width": 390, "height": 844})
    login(tab, site)
    tab.get_by_text("新建订单", exact=True).first.click()
    picker = tab.get_by_label("关联知识库", exact=True)
    expect(picker.locator("option")).to_have_count(2)
    assert legacy.snapshot_id not in picker.evaluate(
        "select => Array.from(select.options,o=>o.value)"
    )
    link(tab, "打开 TRIAL").click()
    expect(tab.get_by_text("此知识版本仅供追溯", exact=True)).to_be_visible()
    expect(button(tab, "开始运行")).to_be_disabled()
    expect(tab.locator("form[data-operation=rebind]")).to_have_count(0)
    pick = tab.get_by_label("替代知识库", exact=True)
    expect(pick).to_have_value("")
    pick.select_option(new.snapshot_id)
    folder = review_bundle / "orders" / "complete"
    tab.get_by_label("订单工作簿", exact=True).set_input_files(
        [folder / "logic.xlsx", folder / "trim.xlsx"]
    )
    tab.get_by_label("业务版本", exact=True).fill("Mica-full-r1")
    tab.get_by_label("换库原因", exact=True).fill("首批资料与生效知识一并核对")
    assert tab.evaluate("document.body.scrollWidth <= innerWidth")
    evidence(tab, "knowledge-recovery")
    button(tab, "导入并检查").click()
    expect(tab.get_by_text("资料解析完整", exact=True)).to_be_visible()
    expect(button(tab, "开始运行")).to_be_enabled()
    root = site.get("/orders/TRIAL")
    assert root["input_generation"] == 1 and root["knowledge_snapshot_id"] == new.snapshot_id
    assert not root["knowledge_problem"]
