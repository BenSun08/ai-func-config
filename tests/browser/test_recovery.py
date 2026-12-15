"""Real session, result history and request recovery in the local browser."""

import pytest
from playwright.sync_api import expect

from tests.browser.pages import button, choose, evidence, link, login, save
from tests.http_cases import create, start, upload


def queued_run(site, release, review_bundle):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    upload(site, review_bundle)
    command = dict(
        expected_decision_revision_id=None,
        expected_generation=1,
        knowledge_snapshot_id=release.snapshot_id,
    )
    return site.post("/orders/TRIAL/runs", "begin", command, 202)["run_id"]


def test_poll_recovers_after_interruption(tab, site, release, review_bundle):
    run_id = queued_run(site, release, review_bundle)
    login(tab, site)
    poll = site.url + "/runs/" + run_id
    calls = []

    def intercept(route):
        calls.append(route.request.method)
        if len(calls) == 1:
            route.abort("connectionfailed")
        else:
            route.continue_()

    tab.route(poll, intercept)
    with tab.expect_event("requestfailed", predicate=lambda req: req.url == poll):
        tab.goto(site.url + "/app/runs/" + run_id)
    expect(tab.get_by_text("将自动重试", exact=False)).to_be_visible(timeout=2500)
    assert site.drain(run_id)["status"] == "WAITING_REVIEW"
    expect(link(tab, "查看审核结果")).to_be_visible(timeout=12500)
    assert len(calls) >= 2 and set(calls) == {"GET"}
    expect(button(tab, "取消运行")).to_have_count(0)
    expect(tab.get_by_role("alert")).to_be_hidden()
    link(tab, "查看审核结果").click()
    expect(link(tab, "审核 F-TAG")).to_be_visible()


def test_expired_session_pauses_polling_and_explains_recovery(tab, site, release, review_bundle):
    run_id = queued_run(site, release, review_bundle)
    login(tab, site)
    url = site.url + "/app/runs/" + run_id
    tab.goto(url)
    tab.context.clear_cookies()
    expect(tab.get_by_role("alert")).to_contain_text("登录已失效")
    expect(link(tab, "在新标签页登录")).to_be_visible()
    expect(tab.get_by_text("自动刷新已暂停", exact=False)).to_be_visible(timeout=2200)
    expect(tab.get_by_text("正在自动刷新", exact=False)).to_have_count(0)
    expect(link(tab, "手动刷新")).to_be_visible()
    expect(button(tab, "取消运行")).to_be_disabled()
    with tab.context.new_page() as other:
        login(other, site)
        link(tab, "手动刷新").click()
        expect(button(tab, "取消运行")).to_be_enabled()
    button(tab, "取消运行").click()
    expect(tab.get_by_text("已取消", exact=True).first).to_be_visible()
    assert site.get("/runs/" + run_id)["status"] == "CANCELLED"


def test_rotated_session_guides_cancellation_without_an_unavailable_action(
    tab, site, release, review_bundle
):
    run_id = queued_run(site, release, review_bundle)
    login(tab, site)
    tab.goto(site.url + "/app/runs/" + run_id)
    with tab.context.new_page() as other:
        # A second login replaces the shared cookie. This page has the old CSRF proof.
        tab.context.clear_cookies()
        login(other, site)
    cancel = button(tab, "取消运行")
    cancel.click()
    alert = tab.get_by_role("alert")
    expect(alert).to_contain_text("INVALID_CSRF")
    assert "手动刷新" in alert.inner_text() and "恢复当前表单" not in alert.inner_text()
    expect(button(tab, "恢复当前表单")).to_have_count(0)
    expect(cancel).to_be_disabled()
    assert site.get("/runs/" + run_id)["status"] == "QUEUED"
    link(tab, "手动刷新").click()
    cancel.click()
    expect(tab.get_by_text("已取消", exact=True).first).to_be_visible()
    assert site.get("/runs/" + run_id)["status"] == "CANCELLED"


@pytest.mark.parametrize("role", ["reviewer", "editor"])
def test_reauthenticate_without_changing_the_pending_base(tab, site, release, review_bundle, role):
    proposal = start(site, release, review_bundle)
    rid = proposal["decision_revision_id"]
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 F-TAG").click()
    keys = []

    def observe(req):
        if "/functions/F-TAG/selection" in req.url:
            keys.append(
                (
                    req.headers.get("idempotency-key"),
                    req.post_data_json["expected_decision_revision_id"],
                )
            )

    tab.on("request", observe)
    choose(tab, "INK.2", "经验证的原始理由")
    tab.context.clear_cookies()
    button(tab, "确认变更").click()
    expect(tab.get_by_role("alert")).to_contain_text("登录已失效")
    with tab.context.new_page() as other:
        login(other, site, role)
    recover = button(tab, "恢复当前表单")
    expect(recover).to_be_visible(timeout=2000)
    recover.click()
    expect(tab.get_by_label("变更理由", exact=True)).to_have_value("经验证的原始理由")
    expect(tab.get_by_role("radio", name="选择 INK.2", exact=True)).to_be_checked()
    assert site.get("/orders/TRIAL")["current_revision_id"] == rid
    if role == "editor":
        expect(tab.get_by_role("alert")).to_contain_text("登录身份已变更")
        assert len(keys) == 2
    else:
        expect(tab.get_by_role("status")).to_contain_text("表单已保留")
        button(tab, "预览影响").click()
        expect(tab.get_by_role("dialog")).to_contain_text("经验证的原始理由")
        save(tab, "INK.2")
        assert len(keys) == 4 and set(keys) == {(keys[0][0], rid)}
        assert len(site.get("/orders/TRIAL")["revisions"]) == 2


@pytest.mark.parametrize("mode", ["generation", "working"])
def test_run_history_shows_actual_revision(tab, site, release, review_bundle, mode):
    original = start(site, release, review_bundle)
    rid = original["decision_revision_id"]
    run = site.get("/orders/TRIAL")["runs"][0]
    if mode == "generation":
        upload(site, review_bundle, "review-missing", 1, rid)
    else:
        site.request(
            "PUT",
            "/orders/TRIAL/functions/F-TAG/selection",
            key="select",
            json=dict(
                config_revision_id="INK.2", reason="Verified", expected_decision_revision_id=rid
            ),
        )
    login(tab, site)
    tab.goto(site.url + "/app/runs/" + run["run_id"])
    expect(tab.get_by_text("资料第 1 版", exact=True)).to_be_visible(timeout=1800)
    expect(tab.get_by_text("历史运行", exact=True)).to_be_visible(timeout=1800)
    expect(link(tab, "查看历史审核结果")).to_have_attribute("href", "/app/decisions/" + rid)
    expect(link(tab, "查看审核结果")).to_have_count(0)
    expect(link(tab, "当前订单")).to_be_visible()
    if mode == "generation":
        evidence(tab, "historical-run")


@pytest.mark.parametrize("case,owner", [("review-tag", "F-LEVEL"), ("E01", "F-TAG")])
def test_no_packet_keeps_an_independent_evidence_scope(
    tab, site, release, review_bundle, case, owner
):
    original = start(site, release, review_bundle, case)
    rid = original["decision_revision_id"]
    info = site.get(f"/decisions/{rid}/functions/{owner}")
    assert info["packet"] is None and not info["candidates"]
    assert not info["requirements"]
    assert {f["subject_id"] for f in info["facts"]} <= {i["instance_id"] for i in info["instances"]}
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 " + owner).click()
    expect(tab.get_by_text("暂无规范化需求。", exact=True)).to_be_visible()
    expect(tab.get_by_text("logic · B4", exact=True)).to_have_count(0)
    if case == "review-tag":
        cells = {ref for b in info["evidence"] for ref in b["locator"]["cells"]}
        assert {"A6", "B6", "D6"} <= cells
        assert not any(f["value"] is True and f["property"] == "Fitted" for f in info["facts"])
        expect(tab.get_by_text("trim · B6", exact=True)).to_be_visible()
        expect(tab.get_by_text("trim · D6", exact=True)).to_be_visible()
        evidence(tab, "scoped")
    else:
        assert not info["evidence"] and not info["facts"]


@pytest.mark.parametrize("action", ["choose", "approve", "reauth"])
def test_lost_reply_followed_by_busy_keeps_one_confirmation(
    tab, site, release, review_bundle, action
):
    original = start(
        site, release, review_bundle, "review-tag" if action == "choose" else "complete"
    )
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    if action == "choose":
        link(tab, "审核 F-TAG").click()
        choose(tab, "INK.2", "已核对")
        path = "**/functions/F-TAG/selection"
        confirm = "确认变更"
    else:
        tab.get_by_label("审批理由", exact=True).fill("已核对全部证据")
        button(tab, "批准此版本").click()
        path = "**/approvals"
        confirm = "确认批准"
    sent = []

    def intercept(route):
        sent.append((route.request.headers["idempotency-key"], route.request.post_data))
        if len(sent) == 1:
            assert route.fetch().status == 200
            route.abort("connectionfailed")
        elif len(sent) == 2 and action != "reauth":
            route.fulfill(status=503, json={"code": "BUSY"})
        else:
            route.continue_()

    tab.route(path, intercept)
    button(tab, confirm).click()
    expect(tab.get_by_role("alert")).to_contain_text("连接中断")
    retry = button(tab, "重试已确认的操作")
    if action == "reauth":
        assert (
            site.get("/orders/TRIAL")["current_approval"]["decision_revision_id"]
            == (original["decision_revision_id"])
        )
        tab.context.clear_cookies()
        retry.click()
        alert = tab.get_by_role("alert")
        expect(alert).to_contain_text("登录已失效")
        with tab.context.new_page() as other:
            login(other, site, "editor")
            resume = button(tab, "恢复当前表单")
            resume.click()
            expect(alert).to_contain_text("登录身份已变更")
            assert "尚未提交任何变更" not in alert.inner_text()
            expect(alert).to_contain_text("先前操作")
            tab.context.clear_cookies()
            login(other, site, "reviewer")
            resume.click()
            expect(tab.get_by_role("status")).to_contain_text("表单已保留")
            expect(tab.get_by_label("审批理由")).to_have_value("已核对全部证据")
            assert len(sent) == 2
    else:
        retry.click()
        expect(tab.get_by_role("alert")).to_contain_text("BUSY")
    expect(retry).to_be_visible(timeout=1800)
    retry.click()
    expect(
        tab.get_by_text("选择已保存" if action == "choose" else "审批已记录", exact=True)
    ).to_be_visible()
    assert len(sent) == 3 and len(set(sent)) == 1
    state = site.get("/orders/TRIAL")
    if action == "choose":
        assert len(state["revisions"]) == 2
    else:
        assert state["current_approval"]["decision_revision_id"] == original["decision_revision_id"]
        assert (
            len([e for e in site.runner.repo.events("TRIAL") if e.request.action == "APPROVE"]) == 1
        )


@pytest.mark.parametrize("lost", [False, True])
def test_competing_approvals_point_to_the_committed_record(tab, site, release, review_bundle, lost):
    initial = start(site, release, review_bundle, "complete")
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    other = tab.context.new_page()
    other.goto(tab.url)
    for page, reason in [(tab, "先核验"), (other, "另一标签尚未提交的理由")]:
        page.get_by_label("审批理由").fill(reason)
        button(page, "批准此版本").click()
    sent = []
    retry = button(other, "重试已确认的操作")
    if lost:

        def drop_first(route):
            sent.append(route.request.headers["idempotency-key"])
            if len(sent) == 1:
                route.abort("connectionfailed")
            else:
                route.continue_()

        other.route("**/approvals", drop_first)
        button(other, "确认批准").click()
        expect(retry).to_be_visible()
    button(tab, "确认批准").click()
    expect(tab.get_by_text("当前批准", exact=True)).to_be_visible()
    if lost:
        button(other, "批准此版本").click()
    button(other, "确认批准").click()
    alert = other.get_by_role("alert")
    expect(alert).to_contain_text("ALREADY_APPROVED")
    expect(alert).to_contain_text("此版本已获批准", timeout=1800)
    expect(other.get_by_label("审批理由")).to_have_value("另一标签尚未提交的理由")
    expect(button(other, "批准此版本")).to_be_disabled()
    expect(other.get_by_text("可审批", exact=True)).to_have_count(0)
    if lost:
        assert len(sent) == 2 and len(set(sent)) == 1
        assert not retry.is_visible()
    else:
        evidence(other, "approval-race")
    link(other, "读取最新版本").click()
    expect(other.get_by_text("当前批准", exact=True)).to_be_visible()
    assert (
        site.get("/orders/TRIAL")["current_approval"]["decision_revision_id"]
        == initial["decision_revision_id"]
    )
    assert len([e for e in site.runner.repo.events("TRIAL") if e.request.action == "APPROVE"]) == 1
    other.close()


def test_superseded_validation_is_historical_in_both_export_views(
    tab, site, release, review_bundle
):
    from tests.integration.test_export_api import export_request

    current = start(site, release, review_bundle, "complete")
    rid = current["decision_revision_id"]
    url = "/decisions/" + rid + "/exports"
    first = site.post(url, "old", export_request(current), 202)
    export = "/exports/" + first["export_id"]
    assert site.get(export)["current"]
    repo = site.runner.repo
    report = repo.report(rid).model_copy(
        update=dict(report_id="follow-up", report_hash=None, approval_eligible=False)
    )
    repo.attach_report("TRIAL", report)
    assert not site.get(export)["current"]
    assert site.get("/decisions/" + rid)["validation_hash"] == report.report_hash
    other = site.post(
        url, "new", dict(export_request(current), validation_hash=report.report_hash), 202
    )
    assert other["current"]
    login(tab, site)
    tab.goto(site.url + "/app/orders/TRIAL/history")
    jobs = tab.locator("article.item")
    old = jobs.filter(has_text=first["export_id"])
    new = jobs.filter(has_text=other["export_id"])
    assert "历史版本" not in new.inner_text()
    assert "历史版本" in old.inner_text()
    recent = {e["export_id"]: e for e in site.get("/orders/TRIAL")["exports"]}
    assert recent[other["export_id"]]["current"] is True
    assert recent[first["export_id"]]["current"] is False


def test_late_cancel_cannot_reopen_paused_session(tab, site, release, review_bundle):
    run = queued_run(site, release, review_bundle)
    login(tab, site)
    held = []
    url = site.url + "/runs/" + run + "/cancel"

    def delay(route):
        held.append((route, route.fetch()))

    tab.route(url, delay)
    tab.goto(site.url + "/app/runs/" + run)
    tab.context.clear_cookies()
    cancel = button(tab, "取消运行")
    with tab.expect_request(url):
        cancel.click()
    expect(tab.get_by_text("自动刷新已暂停", exact=False)).to_be_visible()
    expect(cancel).to_be_disabled()
    [(route, response)] = held
    assert response.status == 401
    route.fulfill(response=response)
    expect(tab.locator('form[data-operation="cancel"]')).not_to_have_attribute("aria-busy", "true")
    expect(tab.get_by_role("alert")).to_contain_text("UNAUTHORIZED")
    assert site.get("/runs/" + run)["status"] == "QUEUED"
    expect(cancel).to_be_disabled()
    tab.unroute(url, delay)
    with tab.context.new_page() as other:
        login(other, site)
    link(tab, "手动刷新").click()
    expect(cancel).to_be_enabled()
    cancel.click()
    expect(tab.get_by_text("已取消", exact=True).first).to_be_visible()
    assert site.get("/runs/" + run)["status"] == "CANCELLED"
