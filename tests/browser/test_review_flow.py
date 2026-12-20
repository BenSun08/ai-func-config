"""Exercise PostgreSQL, HTTP, file uploads and worker recovery through Chromium."""

from concurrent.futures import ThreadPoolExecutor

from playwright.sync_api import expect

from busconfig.workflow.runner import Runner
from tests.browser.pages import button, choose, evidence, link, login, save
from tests.http_cases import create, start, upload
from tests.integration.test_worker_advice import unavailable


def test_review_replace_then_stale_submit(tab, site, release, review_bundle):
    page = tab
    proposal = start(site, release, review_bundle)
    assert proposal["state"] == "DRAFT"
    login(page, site)
    link(page, "打开 TRIAL").click()
    expect(page.get_by_text("等待选择", exact=True).first).to_be_visible()
    expect(button(page, "批准此版本")).to_be_disabled()
    evidence(page, "unresolved")
    link(page, "审核 F-TAG").click()
    group = page.get_by_role("radiogroup", name="选用配置")
    expect(group).to_be_visible()
    expect(group.get_by_role("radio")).to_have_count(2)
    expect(page.locator("input[type=radio]:checked")).to_have_count(0)
    expect(page.get_by_text("logic · B4", exact=True).first).to_be_visible()
    expect(page.get_by_text("trim · C4", exact=True).first).to_be_visible()
    expect(page.get_by_text("linear", exact=True).first).to_be_visible()
    expect(page.get_by_text("switched", exact=True).first).to_be_visible()
    evidence(page, "compare")
    choose(page, "INK.2", "已核对接口与工作方式")
    expect(button(page, "确认变更")).to_be_focused()
    page.keyboard.press("Escape")
    expect(button(page, "预览影响")).to_be_focused()
    page.keyboard.press("Enter")
    expect(button(page, "确认变更")).to_be_focused()
    save(page, "INK.2")
    new_id = site.get("/orders/TRIAL")["working_revision_id"]
    assert new_id != proposal["decision_revision_id"]
    stale = page.context.new_page()
    stale.goto(page.url)
    stale.get_by_label("变更理由", exact=True).fill("暂时清空，等待复核")
    button(stale, "清空选择").click()
    expect(stale.get_by_role("dialog")).to_contain_text("未选择")

    dialog = choose(page, "WAX.1", "复核后采用开关驱动")
    expect(dialog).to_contain_text("INK.2")
    expect(dialog).to_contain_text("F-TAG")
    evidence(page, "preview")
    save(page, "WAX.1")
    expect(page.locator("input[type=radio]:checked")).to_have_count(1)
    expect(page.get_by_role("radio", name="选择 INK.2")).not_to_be_checked()

    with stale.expect_response(lambda r: r.request.method == "PUT") as reply:
        button(stale, "确认变更").click()
    assert reply.value.status == 409
    expect(stale.get_by_role("alert")).to_contain_text("版本已更新")
    expect(stale.get_by_label("变更理由", exact=True)).to_have_value("暂时清空，等待复核")
    expect(link(stale, "读取最新版本")).to_be_visible()
    evidence(stale, "stale")
    stale.close()
    result = site.get("/orders/TRIAL")["working_revision_id"]
    assert site.get("/decisions/" + result)["selections"] == {"F-TAG": "WAX.1"}
    link(page, "全单审核").click()
    expect(button(page, "批准此版本")).to_be_enabled()
    page.get_by_label("审批理由").fill("已检查全部义务和选择")
    button(page, "批准此版本").click()
    expect(page.get_by_role("dialog", name="确认审批")).to_contain_text(result)
    button(page, "确认批准").click()
    expect(page.get_by_text("已批准", exact=True).first).to_be_visible()
    assert site.get("/orders/TRIAL")["current_approval"]["decision_revision_id"] == result
    evidence(page, "approved")
    link(page, "审核 F-TAG").click()
    page.get_by_label("变更理由", exact=True).fill("重新核对驱动")
    button(page, "清空选择").click()
    old = page.url
    button(page, "确认变更").click()
    expect(page).not_to_have_url(old)
    expect(page.locator("input[type=radio]:checked")).to_have_count(0)
    assert site.get("/orders/TRIAL")["current_approval"] is None
    assert site.get("/decisions/" + result)["approval"]["decision_revision_id"] == result
    link(page, "版本与导出").click()
    expect(page.get_by_text("历史批准", exact=True).first).to_be_visible()


def test_model_outage_keeps_existing_results_readable(tab, site, release, review_bundle):
    base = site.runner
    with unavailable() as (settings, calls, entered, respond):
        runner = Runner(base.repo, base.store, settings=settings)
        site.app.state.runner = runner
        site.runner = runner
        site.runner.repo.install(release)
        create(site, release.snapshot_id)
        upload(site, review_bundle, "complete")
        data = dict(
            expected_decision_revision_id=None,
            expected_generation=1,
            knowledge_snapshot_id=release.snapshot_id,
        )
        run = site.post("/orders/TRIAL/runs", "model-run", data, 202)
        respond.set()
        first = site.drain(run["run_id"])
        assert first["status"] == "SUCCEEDED" and first["model_error_code"] == "MODEL_UNAVAILABLE"
        rid = first["result_revision_id"]
        login(tab, site)
        tab.goto(site.url + "/app/runs/" + first["run_id"])
        expect(tab.get_by_text("模型不可用，已保留确定性结果", exact=True)).to_be_visible()
        evidence(tab, "outage")
        link(tab, "查看审核结果").click()
        expect(tab.get_by_text("LEVEL-A.1", exact=True).first).to_be_visible()
        other = site.post(
            "/orders/TRIAL/runs", "retry", {**data, "expected_decision_revision_id": rid}, 202
        )
        entered.clear()
        respond.clear()
        assert runner.run_once()
        with ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(runner.run_once)
            try:
                assert entered.wait(timeout=10)
                link(tab, "审核 F-LEVEL").click()
                expect(tab.get_by_role("radio", name="选择 LEVEL-A.1")).to_be_checked()
                assert site.get("/decisions/" + rid)["current"]
            finally:
                respond.set()
            assert task.result(timeout=15)
        result = site.drain(other["run_id"])
        assert result["status"] == "SUCCEEDED" and len(calls) == 2
        tab.reload()
        expect(tab.get_by_text("历史版本", exact=True).first).to_be_visible()
        expect(tab.get_by_role("radio", name="选择 LEVEL-A.1")).to_be_disabled()
        site.app.state.runner = base
        site.runner = base


def test_browser_from_empty_through_release_upload_clarification_and_export(
    tab, site, review_bundle, release
):
    from tests.http_cases import knowledge_files

    page = tab
    login(page, site)
    expect(page.get_by_text("还没有订单", exact=True)).to_be_visible()
    evidence(page, "empty")
    link(page, "知识库").click()
    files = [
        str(review_bundle / "knowledge" / record[1][0]) for record in knowledge_files(review_bundle)
    ]
    page.get_by_label("知识库文件", exact=True).set_input_files(files)
    button(page, "检查并导入").click()
    expect(page.get_by_text(release.snapshot_id, exact=True).first).to_be_visible()
    expect(page.get_by_text("INK.2", exact=True).first).to_be_visible()
    page.get_by_label("发布依据", exact=True).fill("已核对合成定义和属性")
    button(page, "发布此版本").click()
    expect(page.get_by_text("知识库已发布", exact=True)).to_be_visible()
    assert site.runner.repo.knowledge(release.snapshot_id) == release
    evidence(page, "knowledge")
    reviewed = page.url
    link(page, "知识库").click()
    page.get_by_label("知识库文件", exact=True).set_input_files(files)
    button(page, "检查并导入").click()
    expect(page.get_by_text("同内容已发布", exact=True)).to_be_visible()
    expect(button(page, "发布此版本")).to_have_count(0)
    link(page, "查看获批的导入记录").click()
    expect(page).to_have_url(reviewed)
    link(page, "订单工作台").click()
    page.get_by_text("新建订单", exact=True).first.click()
    page.get_by_label("订单编号", exact=True).fill("FLOW-01")
    label = "合成样例 · 站牌照明与接口复核（前后装置共用同一功能配置）" * 4
    page.get_by_label("订单名称", exact=True).fill(label)
    picker = page.get_by_label("关联知识库", exact=True)
    expect(picker).to_have_accessible_description(
        "关联沿用发布时核准的内容。软件升级后，请复核旧版知识原件。若原件未通过当前检查，请改用重新核准的版本。"
    )
    picker.select_option(release.snapshot_id)
    button(page, "创建订单").click()
    expect(page.get_by_role("heading", name="订单资料", exact=True)).to_be_visible()
    folder = review_bundle / "orders" / "review-missing"
    page.get_by_label("订单工作簿", exact=True).set_input_files(
        [str(folder / "logic.xlsx"), str(folder / "trim.xlsx")]
    )
    page.get_by_label("业务版本", exact=True).fill("Mica-review-missing-R1")
    button(page, "导入并检查").click()
    expect(page.get_by_text("资料解析完整", exact=True)).to_be_visible()
    expect(page.get_by_text("更改知识库", exact=True)).to_have_count(0)
    evidence(page, "mapping")
    button(page, "开始运行").click()
    expect(page.get_by_text("排队中", exact=True).first).to_be_visible()
    run = site.get("/orders/FLOW-01")["runs"][0]
    assert site.runner.run_once()
    expect(page.get_by_text("导入资料", exact=True).first).to_be_visible()
    assert site.drain(run["run_id"])["status"] == "WAITING_REVIEW"
    link(page, "查看审核结果").click()
    link(page, "审核 F-TAG").click()
    expect(page.get_by_text("证据不足", exact=True).first).to_be_visible()
    expect(button(page, "预览影响")).to_be_disabled()
    evidence(page, "missing")
    page.get_by_text("补充或更正事实", exact=True).click()
    page.get_by_label("需更正的字段", exact=True).select_option(label="Socket · 缺失")
    page.get_by_label("更正值", exact=True).fill("slate")
    page.get_by_label("事实依据", exact=True).fill("现场合成数据核验")
    page.get_by_label("更正理由", exact=True).fill("已确认通用接口")
    button(page, "保存并重新校验").click()
    expect(page.get_by_role("radio", name="选择 INK.1")).to_be_checked()
    link(page, "全单审核").click()
    expect(button(page, "批准此版本")).to_be_enabled()
    for width in (320, 768, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 920})
        overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
        assert overflow <= 1, (width, overflow)
        if width == 320:
            evidence(page, "mobile-long")
    button(page, "导出草稿").click()
    expect(page.get_by_text("导出已排队", exact=True)).to_be_visible()
    jobs = site.get("/orders/FLOW-01")["exports"]
    assert len(jobs) == 1 and jobs[0]["kind"] == "DRAFT"
    assert not site.get("/orders/FLOW-01")["current_approval"]


def test_keyboard_long_content_and_denied_states(tab, site, review_bundle, release):
    page = tab
    first = start(site, release, review_bundle)
    page.goto(site.url + "/")
    field = page.get_by_label("访问令牌", exact=True)
    field.fill("not-the-operator-token")
    button(page, "进入工作台").click()
    expect(page.get_by_role("alert")).to_contain_text("令牌无效")
    login(page, site, "viewer")
    page.goto(site.url + "/app/decisions/" + first["decision_revision_id"] + "/functions/F-TAG")
    page.keyboard.press("Tab")
    expect(page.locator(":focus")).to_have_text("跳到主要内容")
    evidence(page, "keyboard")
    page.keyboard.press("Enter")
    expect(page.locator(":focus")).to_have_attribute("id", "main")
    expect(page.get_by_text("只读模式", exact=True).first).to_be_visible()
    expect(page.get_by_role("radio", name="选择 INK.2")).to_be_disabled()
    assert not page.locator("input[type=checkbox]").count()
    for width in (320, 768, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 920})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        area = page.get_by_role("radiogroup", name="选用配置")
        assert area.evaluate("el => el.scrollWidth <= el.clientWidth + 1"), width
        evidence(page, "mobile-comparison" if width == 320 else f"comparison-{width}")
    button(page, "退出").click()
    expect(field).to_be_visible()
    page.goto(site.url + "/app/decisions/" + first["decision_revision_id"])
    expect(field).to_be_visible()


def test_open_external_function_without_path_aliases(tab, site, review_bundle, tmp_path):
    from tests.integration.test_workflow_evidence import revised_case

    function = "F-TAG/分支"
    rid = revised_case(site, review_bundle, tmp_path, "F-TAG", function, "review-counter")
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 " + function).click()
    expect(tab.locator("body")).to_have_attribute("data-function", function)
    assert "/app/decisions/" + rid + "/functions/~" in tab.url
    tab.reload()
    expect(tab.locator("body")).to_have_attribute("data-function", function)


def test_select_external_choice_through_browser(tab, site, review_bundle, tmp_path):
    from tests.integration.test_workflow_evidence import revised_case

    rid = revised_case(site, review_bundle, tmp_path, "WAX.1", "WAX+1", "review-tag")
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 F-TAG").click()
    choose(tab, "WAX+1", "已核对外部配置编号")
    save(tab, "WAX+1")
    child = site.get("/orders/TRIAL")["current_revision_id"]
    assert child != rid and site.get("/decisions/" + child)["selections"] == {"F-TAG": "WAX+1"}
