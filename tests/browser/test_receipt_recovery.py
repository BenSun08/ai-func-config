"""Use an audit receipt after a policy change, migration or source outage."""

import pytest
from playwright.sync_api import expect

from busconfig.review.service import approve_decision
from tests.browser.pages import button, link, login
from tests.http_cases import start
from tests.integration.test_review_approval import request, upload
from tests.integration.test_workbook_policy import former_policy, old_knowledge
from tests.review_cases import start_order


def test_old_release_tab_closes_and_preserves_reason(site, tab, review_bundle, monkeypatch):
    with former_policy(monkeypatch):
        record, cmd, _ = old_knowledge(site, review_bundle, False)
        login(tab, site)
        path = "/app/knowledge/" + record["import_id"]
        assert tab.goto(site.url + path).status == 200
        expect(tab.get_by_text("INK.2", exact=True).first).to_be_visible()
        reason = tab.get_by_label("发布依据", exact=True)
        reason.fill(cmd["reason"])
    publish = button(tab, "发布此版本")
    publish.click()
    alert = tab.get_by_role("alert")
    expect(alert).to_contain_text("KNOWLEDGE_CONTENT_CONFLICT")
    assert site.get("/knowledge/releases")["releases"] == []
    expect(reason).to_have_value(cmd["reason"])
    assert "重新导入" in alert.inner_text()
    expect(publish).to_be_disabled()
    expect(tab.get_by_text("发布受阻", exact=True)).to_be_visible()
    expect(tab.get_by_text("INK.2", exact=True).first).to_be_hidden()
    link(tab, "返回版本列表").click()
    expect(button(tab, "检查并导入")).to_be_enabled()


def test_viewer_old_release_shows_reviewer_and_contact(site, tab, review_bundle, monkeypatch):
    with former_policy(monkeypatch):
        record, cmd, _ = old_knowledge(site, review_bundle, True)
    login(tab, site, "viewer")
    assert tab.goto(site.url + "/app/knowledge/" + record["import_id"]).status == 200
    expect(tab.get_by_text(cmd["reason"], exact=False)).to_be_visible()
    note = tab.get_by_text("不符合当前校验规则", exact=False).inner_text()
    assert "请联系资料编辑员或审核员" in note
    expect(button(tab, "发布此版本")).to_have_count(0)
    link(tab, "返回版本列表").click()
    expect(button(tab, "检查并导入")).to_have_count(0)


@pytest.mark.parametrize("code", ["ARTIFACT_MISMATCH", "STORAGE_UNAVAILABLE"])
def test_approval_tab_recovers_without_false_ready_badge(site, tab, review_bundle, release, code):
    decision = start(site, release, review_bundle, "complete")
    native = site.runner.store.path(decision["documents"][0]["byte_hash"])
    saved = native.read_bytes()
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    reason = tab.get_by_label("审批理由", exact=True)
    reason.fill("已核对原始文件")
    button(tab, "批准此版本").click()
    if code == "ARTIFACT_MISMATCH":
        native.write_bytes(saved[:-1])
    else:
        native.unlink()
    keys = []
    tab.on(
        "request",
        lambda r: (
            keys.append(r.headers["idempotency-key"]) if r.url.endswith("/approvals") else None
        ),
    )
    button(tab, "确认批准").click()
    expect(tab.get_by_role("alert")).to_contain_text(code)
    assert site.get("/orders/TRIAL")["current_approval"] is None
    assert not tab.get_by_text("可审批", exact=True).count()
    expect(tab.get_by_text("待恢复原件", exact=True)).to_be_visible()
    expect(tab.get_by_text("原报告通过", exact=False)).to_be_visible()
    expect(reason).to_have_value("已核对原始文件")
    native.write_bytes(saved)
    button(tab, "重试已确认的操作").click()
    expect(tab.get_by_text("当前批准", exact=True)).to_be_visible()
    assert len(keys) == 2 and len(set(keys)) == 1
    events = site.runner.repo.events("TRIAL")
    assert sum(e.request.action == "APPROVE" for e in events) == 1


def test_import_before_web_receipts_has_a_recovery_path(
    db, site, tab, release, load_case, review_bundle
):
    repo, base = start_order(db, release, load_case("complete"))
    approval = approve_decision(request(repo, base), repo)
    upload(repo, base, load_case("E01"))
    order = site.get("/orders/DRAFT")
    assert order["input_generation"] == 1 and order["current_revision_id"] is None
    assert order["import_id"] is None
    assert site.get("/orders/DRAFT/imports/IN-1", 404)["code"] == "NOT_FOUND"
    assert order["knowledge_snapshot_id"] is None
    login(tab, site, "viewer")
    link(tab, "打开 DRAFT").click()
    expect(tab.get_by_text("尚未关联知识库。请联系资料编辑员或审核员。")).to_be_visible()
    expect(button(tab, "保存关联")).to_have_count(0)
    tab.context.clear_cookies()
    login(tab, site)
    link(tab, "打开 DRAFT").click()
    expect(tab.get_by_text("尚未关联知识库。请在下方选择知识版本。")).to_be_visible()
    expect(tab.get_by_text("没有网页导入回执", exact=False)).to_be_visible()
    expect(tab.get_by_text(order["documents"][0]["byte_hash"], exact=True)).to_be_attached()
    expect(button(tab, "开始运行")).to_be_disabled()
    expect(button(tab, "保存关联")).to_be_enabled()
    expect(tab.get_by_text("请复核旧版知识原件", exact=False)).to_be_visible()
    expect(tab.locator("form[data-operation=rebind]")).to_contain_text("人工更正仅保留在历史记录中")
    tab.get_by_text("更新订单工作簿", exact=True).click()
    expect(tab.locator("details", has=button(tab, "导入并检查"))).to_contain_text(
        "人工更正仅保留在历史记录中"
    )
    folder = review_bundle / "orders" / "complete"
    tab.get_by_label("订单工作簿", exact=True).set_input_files(
        [str(p) for p in folder.glob("*.xlsx")]
    )
    tab.get_by_label("业务版本", exact=True).fill("Mica-full-r1")
    tab.get_by_label("更新范围", exact=True).select_option("true")
    tab.get_by_label("更新原因", exact=True).fill("更换合成订单")
    button(tab, "导入并检查").click()
    expect(tab.get_by_text("资料解析完整", exact=True)).to_be_visible()
    assert site.get("/orders/DRAFT")["import_id"] == "IN-2"
    tab.get_by_label("关联原因", exact=True).fill("确认合成知识版本")
    button(tab, "保存关联").click()
    expect(button(tab, "开始运行")).to_be_enabled()
    button(tab, "开始运行").click()
    tab.wait_for_url("**/app/runs/*")
    job = site.drain(tab.url.rsplit("/", 1)[-1])
    assert job["status"] == "SUCCEEDED"
    assert repo.current_approval("DRAFT") is None
    assert repo.approval(base.decision_revision_id) == approval


def test_damaged_receipt_keeps_source_inventory_and_history(site, tab, release, review_bundle):
    view = start(site, release, review_bundle)
    events = site.runner.repo.events("TRIAL")
    receipt = next(e.request.inputs["preview"] for e in events if e.request.action == "UPLOAD")
    preview = site.runner.store.path(receipt)
    saved = preview.read_bytes()
    login(tab, site)
    for missing in (False, True):
        if missing:
            preview.unlink()
        else:
            preview.write_bytes(b"broken")
        code = "STORAGE_UNAVAILABLE" if missing else "ARTIFACT_MISMATCH"
        assert site.get("/orders/TRIAL/imports/IN-1", 503 if missing else 409)["code"] == code
        response = tab.goto(site.url + "/app/orders/TRIAL/sources")
        assert response.status == 200
        expect(tab.get_by_text("资料映射暂不可用", exact=False)).to_be_visible()
        expect(tab.get_by_text(view["documents"][0]["byte_hash"], exact=True)).to_be_attached()
        expect(button(tab, "开始运行")).to_be_disabled()
        expect(link(tab, "全单审核")).to_be_visible()
        assert str(preview) not in tab.content()
    preview.write_bytes(saved)
    assert tab.reload().status == 200
    expect(button(tab, "开始运行")).to_be_enabled()
    assert site.runner.repo.events("TRIAL") == events


def test_signed_native_order_can_rerun_without_rebinding(
    db, site, tab, release, review_case, review_bundle
):
    from tests.integration.test_legacy_context import restore

    repo, base = start_order(db, release, review_case("complete"))
    restore(site, review_bundle, "complete")
    approval = approve_decision(request(repo, base), repo)
    login(tab, site, "editor")
    tab.goto(site.url + "/app/orders/DRAFT/sources")
    expect(tab.get_by_text("没有网页导入回执", exact=False)).to_be_visible()
    expect(button(tab, "保存关联")).to_have_count(0)
    expect(button(tab, "开始运行")).to_be_enabled()
    assert repo.current_approval("DRAFT") == approval
    button(tab, "开始运行").click()
    tab.wait_for_url("**/app/runs/*")
    job = site.drain(tab.url.rsplit("/", 1)[-1])
    assert job["status"] == "SUCCEEDED"
    assert job["input_generation"] == 0
    assert repo.approval(base.decision_revision_id) == approval
    assert site.get("/orders/DRAFT")["current_revision_id"] == job["result_revision_id"]
