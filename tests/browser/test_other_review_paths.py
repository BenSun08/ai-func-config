"""Check retry, applicability, manual evidence and hard exclusions using only synthetic orders."""

from playwright.sync_api import expect

from tests.browser.pages import button, evidence, link, login
from tests.http_cases import start, upload


def test_lost_reply_preserves_input_and_reuses_request_identity(tab, site):
    login(tab, site)
    tab.get_by_text("新建订单", exact=True).click()
    field = tab.get_by_label("订单编号", exact=True)
    field.fill("OFFLINE")
    label = '<span data-artifact="1">原始文本 & 符号</span>'
    tab.get_by_label("订单名称", exact=True).fill(label)
    submitted = []
    create_button = button(tab, "创建订单")

    def intercept(route):
        submitted.append(route.request.headers["idempotency-key"])
        if len(submitted) == 1:
            expect(create_button).to_be_disabled()
            expect(tab.get_by_role("status")).to_contain_text("正在处理")
            evidence(tab, "busy")
            reply = route.fetch()
            assert reply.status == 201
            route.abort("connectionfailed")
        else:
            route.continue_()

    tab.route(site.url + "/orders", intercept)
    create_button.click()
    expect(tab.get_by_role("alert")).to_contain_text("连接中断")
    expect(field).to_have_value("OFFLINE")
    expect(create_button).to_be_enabled()
    evidence(tab, "lost")
    create_button.click()
    expect(tab.get_by_text(label, exact=True)).to_be_visible()
    assert tab.locator("[data-artifact]").count() == 0
    assert len(submitted) == 2 and submitted[0] == submitted[1]
    assert len(site.runner.repo.events("OFFLINE")) == 1
    assert site.get("/orders/OFFLINE")["label"] == label


def test_gap_record_requires_full_search_and_still_blocks_approval(
    tab, site, release, review_bundle
):
    start(site, release, review_bundle, "review-gap")
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 F-TAG").click()
    expect(tab.get_by_role("radio")).to_have_count(0)
    expect(tab.get_by_text("硬条件不符", exact=False).first).to_be_visible()
    tab.get_by_text("确认知识库缺口", exact=True).click()
    tab.get_by_label("缺口依据", exact=True).fill("已复核检索范围和三项硬条件差异")
    button(tab, "确认缺口").click()
    expect(tab.get_by_text("已确认知识库缺口", exact=True)).to_be_visible()
    link(tab, "全单审核").click()
    expect(button(tab, "批准此版本")).to_be_disabled()
    assert not site.get("/orders/TRIAL")["current_approval"]


def test_applicability_and_boolean_values_do_not_come_from_truthiness(
    tab, site, release, review_bundle
):
    proposal = start(site, release, review_bundle, "E01")
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 F-TAG").click()
    tab.get_by_text("确认适用范围", exact=True).click()
    tab.get_by_label("是否需要此功能").select_option("no")
    tab.get_by_label("需求依据").fill("Mica 合成签字清单")
    tab.get_by_label("确认理由").fill("未安装站牌")
    button(tab, "确认需求").click()
    expect(tab.get_by_text("已排除", exact=True).first).to_be_visible()
    current = site.get("/orders/TRIAL")["working_revision_id"]
    corrected = site.get("/decisions/" + current)
    assert corrected["selections"] == proposal["selections"]
    assert corrected["review"]["demands"][0]["required"] is False
    link(tab, "全单审核").click()
    link(tab, "审核 F-LEVEL").click()
    tab.get_by_text("补充或更正事实", exact=True).click()
    target = next(f for f in corrected["facts"] if f["property"] == "ignore_asleep")
    tab.get_by_label("需更正的字段").select_option(target["fact_id"])
    tab.get_by_label("更正值", exact=True).fill("0")
    tab.get_by_label("事实依据").fill("合成测试")
    tab.get_by_label("更正理由").fill("按实际输入纠正")
    button(tab, "保存并重新校验").click()
    expect(tab.get_by_role("alert")).to_contain_text("字段类型")
    assert current == site.get("/orders/TRIAL")["working_revision_id"]
    tab.get_by_label("更正值", exact=True).fill("false")
    button(tab, "保存并重新校验").click()
    expect(tab.get_by_role("status")).to_contain_text("已记录证据")
    final = site.get("/orders/TRIAL")["working_revision_id"]
    evidence_rows = site.get("/decisions/" + final)["review"]["facts"]
    assert evidence_rows[0]["value"] is False


def test_manual_requires_the_displayed_check_and_scope(tab, site, release, review_bundle):
    site.runner.repo.install(release)
    site.post(
        "/orders",
        "new",
        dict(
            order_id="TRIAL",
            schema_version="1.0",
            knowledge_snapshot_id=release.snapshot_id,
            context={"signal_ids": ["BUTTON", "LAMP"]},
        ),
        201,
    )
    upload(site, review_bundle, "review-manual")
    run = site.post(
        "/orders/TRIAL/runs",
        "run",
        dict(
            expected_generation=1,
            expected_decision_revision_id=None,
            knowledge_snapshot_id=release.snapshot_id,
        ),
        202,
    )
    rid = site.drain(run["run_id"])["result_revision_id"]
    packet = site.get(f"/decisions/{rid}/functions/F-TAG")
    expected = next(
        c
        for c in packet["differences"]
        if c["config_revision_id"] == "INK.1" and c.get("reason") == "UNVERIFIED_BEHAVIOR"
    )
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 F-TAG").click()
    assert expected["public_code"] == "UNSUPPORTED_BEHAVIOR_CHECK"
    expect(tab.get_by_text("UNSUPPORTED_BEHAVIOR_CHECK", exact=True).first).to_be_visible()
    expect(tab.get_by_text("当前无法自动核验这项行为", exact=False).first).to_be_visible()
    tab.get_by_text("提交人工核验", exact=True).click()
    tab.get_by_label("待核验检查").select_option(expected["check_id"])
    tab.get_by_label("实测范围").fill("单块站牌的按钮信号")
    tab.get_by_label("实测依据").fill("已记录的合成测试")
    tab.get_by_label("核验结论").select_option("PASS")
    tab.get_by_label("核验说明").fill("仅验证该输入序列")
    button(tab, "记录核验").click()
    expect(tab.get_by_role("radio", name="选择 INK.1")).to_be_checked()
    child = site.get("/orders/TRIAL")["working_revision_id"]
    result = site.get("/decisions/" + child)
    assert result["review"]["manual"][0]["expected_check_hash"] == expected["check_hash"]
    assert result["selections"] == {"F-TAG": "INK.1"}


def test_upload_leaves_last_decision_accessible_but_not_current(tab, site, release, review_bundle):
    first = start(site, release, review_bundle)
    previous = first["decision_revision_id"]
    upload(site, review_bundle, "review-missing", 1, previous)
    state = site.get("/orders/TRIAL")
    assert (
        state["working_revision_id"] == previous
        and not site.get("/decisions/" + previous)["current"]
    )
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    expect(tab).to_have_url(site.url + "/app/orders/TRIAL/sources")
    assert state["current_revision_id"] is None
    assert site.get("/orders")["orders"][0]["current_revision_id"] is None
    expect(tab.get_by_text("资料第 2 版", exact=True)).to_be_visible()
    link(tab, "上次决策").click()
    expect(tab.get_by_text("历史版本", exact=True).first).to_be_visible()
    link(tab, "当前订单").click()
    expect(button(tab, "开始运行")).to_be_enabled()
    link(tab, "版本与导出").click()
    expect(tab.get_by_text("历史版本", exact=True).first).to_be_visible()


def test_retry_after_lost_confirmation_recovers_the_committed_child(
    tab, site, release, review_bundle
):
    from tests.browser.pages import choose

    start(site, release, review_bundle)
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 F-TAG").click()
    choose(tab, "INK.2", "审核记录")
    keys = []

    def interrupt(route):
        keys.append(route.request.headers["idempotency-key"])
        if len(keys) == 1:
            assert route.fetch().status == 200
            route.abort("connectionfailed")
        else:
            route.continue_()

    tab.route("**/functions/F-TAG/selection", interrupt)
    button(tab, "确认变更").click()
    expect(tab.get_by_role("alert")).to_contain_text("连接中断")
    committed = site.get("/orders/TRIAL")["working_revision_id"]
    retry = button(tab, "重试已确认的操作")
    assert retry.is_visible()
    retry.click()
    expect(tab.get_by_text("选择已保存", exact=True)).to_be_visible()
    assert "/decisions/" + committed + "/" in tab.url
    assert keys == [keys[0], keys[0]] and len(site.get("/orders/TRIAL")["revisions"]) == 2
