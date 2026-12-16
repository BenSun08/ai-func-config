"""Render unassigned cells and retire changed source authority in the real browser."""

from playwright.sync_api import expect

from tests.browser.pages import button, evidence, link, login
from tests.integration.test_native_profiles_http import run_sources
from tests.integration.test_review_source_context import changed_registry, source_pair
from tests.integration.test_unassigned_rows import _sources


def test_alias_upgrade_requires_explicit_replacement_before_review(
    site, release, tmp_path, tab, monkeypatch
):
    docs = source_pair(tmp_path, explicit=True)
    _, _, decision = run_sources(site, release, docs)
    login(tab, site)
    path = site.url + "/app/decisions/" + decision["decision_revision_id"]
    tab.goto(path)
    expect(button(tab, "批准此版本")).to_be_enabled()
    tab.get_by_label("审批理由").fill("核对旧版别名")
    button(tab, "批准此版本").click()
    with changed_registry(monkeypatch, move=True):
        button(tab, "确认批准").click()
        expect(tab.get_by_role("alert")).to_contain_text("REPORT_REPLAY_MISMATCH")
        expect(tab.get_by_role("alert")).to_contain_text("以本次上传的文件替换全部资料")
        tab.reload()
        assert button(tab, "批准此版本").is_disabled()
        expect(tab.get_by_text("以本次上传的文件替换全部资料", exact=False)).to_be_visible()
        link(tab, "审核 F-LEVEL").click()
        expect(tab.get_by_role("radio", name="选择 LEVEL-A.1")).to_be_disabled()
        expect(button(tab, "清空选择")).to_have_count(0)
        expect(tab.locator('form[data-operation="fact"]')).to_have_count(0)
        expect(tab.get_by_text("以本次上传的文件替换全部资料", exact=False)).to_be_visible()
        evidence(tab, "alias-upgrade")
        link(tab, "核对工作簿").click()
        assert site.get("/orders/TRIAL")["input_generation"] == 1
        tab.get_by_text("更新订单工作簿", exact=True).click()
        tab.get_by_label("订单工作簿", exact=True).set_input_files([d.original_path for d in docs])
        tab.get_by_label("业务版本", exact=True).fill(docs[0].business_revision)
        tab.get_by_label("更新范围", exact=True).select_option("true")
        tab.get_by_label("更新原因", exact=True).fill("按新别名重新核对归属")
        button(tab, "导入并检查").click()
        expect(tab.get_by_text("资料第 2 版", exact=True)).to_be_visible()
        assert site.get("/orders/TRIAL")["input_generation"] == 2
        new = site.get("/orders/TRIAL/imports/IN-2")
        assert {"F-LEVEL", "F-TAG"} <= {
            i["resolution_target"] for i in new["issues"] if i["code"] == "SOURCE_CONFLICT"
        }


def test_duplicate_residual_labels_stay_separate_and_literal(site, release, tmp_path, tab):
    label = "<b>Pond-Nozzle</b>"
    docs = _sources(tmp_path, label, mixed=True, current="SHELF-X7", duplicate=True)
    _, _, decision = run_sources(site, release, docs)
    login(tab, site, "viewer")
    tab.goto(site.url + "/app/decisions/" + decision["decision_revision_id"])
    rows = tab.locator("article.residual")
    assert rows.count() == 2
    for number in ("4", "5"):
        row = rows.filter(has=tab.get_by_text("pins · A" + number, exact=True))
        expect(row).to_have_count(1)
        expect(row).to_contain_text(label)
        expect(row.get_by_text("pins · B" + number, exact=True)).to_be_visible()
        expect(row).to_contain_text("SHELF-X7")
        expect(row).not_to_contain_text("BEFORE")
        expect(row).not_to_contain_text("LATER")
        expect(row.get_by_text("Pond-Nozzle", exact=True)).to_have_count(0)
    expect(button(tab, "批准此版本")).to_be_disabled()
    link(tab, "查看原始行").first.click()
    expect(rows.locator(":target")).to_have_count(1)
    tab.set_viewport_size({"width": 390, "height": 844})
    rows.first.scroll_into_view_if_needed()
    assert tab.evaluate("document.body.scrollWidth <= innerWidth")
    evidence(tab, "residual-rows")
