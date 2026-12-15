"""Recovery instructions apply to this operation, role and generation."""

from playwright.sync_api import expect

from tests.browser.pages import button, link, login
from tests.integration.test_workbook_policy import former_policy


def test_rejected_workbook_guidance_tracks_role_and_generation(
    site, tab, review_bundle, release, monkeypatch
):
    from tests.http_cases import upload_items
    from tests.integration.test_workbook_policy import old_order

    with former_policy(monkeypatch):
        cmd = old_order(site, release, review_bundle)
    job = site.post("/orders/TRIAL/runs", "run", cmd, 202)
    state = site.drain(job["run_id"])
    assert state["error_code"] == "INVALID_DOCUMENT"
    url = site.url + "/app/runs/" + job["run_id"]
    login(tab, site, "editor")
    tab.goto(url)
    expect(tab.get_by_text("更新订单资料", exact=False)).to_be_visible()
    tab.context.clear_cookies()
    login(tab, site, "viewer")
    tab.goto(url)
    assert "请联系资料编辑员或审核员" in tab.locator("main").inner_text()
    parts = upload_items(review_bundle, "complete", generation=1)
    site.request("POST", "/orders/TRIAL/documents", 201, key="fix", **parts)
    assert tab.reload().status == 200
    expect(tab.get_by_text("历史运行", exact=True)).to_be_visible()
    expect(link(tab, "当前订单")).to_be_visible()
    assert "更新订单资料" not in tab.locator("main").inner_text()


def test_release_storage_error_keeps_reason_and_allows_retry(site, tab, review_bundle):
    from tests.http_cases import knowledge_files

    r = site.request(
        "POST", "/knowledge/imports", 201, key="kb", files=knowledge_files(review_bundle)
    )
    login(tab, site)
    url = "/knowledge/imports/" + r["import_id"]
    original = site.runner.store.path(site.get(url)["documents"][0]["byte_hash"])
    saved = original.read_bytes()
    tab.goto(site.url + "/app/knowledge/" + r["import_id"])
    reason = tab.get_by_label("发布依据", exact=True)
    reason.fill("合成来源已核实")
    for code in ["ARTIFACT_MISMATCH", "STORAGE_UNAVAILABLE"]:
        if code == "ARTIFACT_MISMATCH":
            original.write_bytes(b"broken")
        else:
            original.unlink()
        button(tab, "发布此版本").click()
        expect(tab.get_by_role("alert")).to_contain_text(code)
        assert site.get("/knowledge/releases")["releases"] == []
        assert "发布受阻" in tab.locator(".page-head").inner_text()
        expect(reason).to_have_value("合成来源已核实")
        expect(button(tab, "发布此版本")).to_be_enabled()
    original.write_bytes(saved)
    button(tab, "发布此版本").click()
    expect(tab.get_by_text("知识库已发布", exact=True)).to_be_visible()
    assert len(site.get("/knowledge/releases")["releases"]) == 1


def test_reimport_retains_signed_identity_and_requires_new_version(
    site, tab, review_bundle, monkeypatch
):
    from tests.http_cases import knowledge_files
    from tests.integration.test_workbook_policy import old_knowledge

    with former_policy(monkeypatch):
        _, cmd, released = old_knowledge(site, review_bundle, True)
    fresh = site.request(
        "POST", "/knowledge/imports", 201, key="fresh", files=knowledge_files(review_bundle)
    )
    assert fresh["releasable"] and fresh["snapshot_id"] != cmd["knowledge_snapshot_id"]
    login(tab, site)
    tab.goto(site.url + "/app/knowledge/" + fresh["import_id"])
    reason = tab.get_by_label("发布依据", exact=True)
    reason.fill("核对重新导入的标准工作簿")
    publish = button(tab, "发布此版本")
    publish.click()
    alert = tab.get_by_role("alert")
    expect(alert).to_contain_text("IDENTITY_CONFLICT")
    assert "新版本" in alert.inner_text()
    expect(reason).to_have_value("核对重新导入的标准工作簿")
    expect(publish).to_be_disabled()
    expect(tab.get_by_text("发布受阻", exact=True)).to_be_visible()
    assert site.post("/knowledge/releases", "release", cmd, 201) == released
    assert len(site.get("/knowledge/releases")["releases"]) == 1


def test_preview_projects_report_without_promising_approval(site, tab, review_bundle, release):
    from tests.browser.pages import choose, save
    from tests.http_cases import start

    current = start(site, release, review_bundle)
    native = site.runner.store.path(current["documents"][0]["byte_hash"])
    saved = native.read_bytes()
    native.unlink()
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 F-TAG").click()
    dialog = choose(tab, "INK.2", "已核对合成接口")
    assert "预计通过" in dialog.inner_text() and "核对原件" in dialog.inner_text()
    save(tab, "INK.2")
    link(tab, "全单审核").click()
    expect(button(tab, "批准此版本")).to_be_disabled()
    expect(tab.get_by_text("STORAGE_UNAVAILABLE", exact=True)).to_be_visible()
    native.write_bytes(saved)
    tab.reload()
    expect(button(tab, "批准此版本")).to_be_enabled()


def test_earlier_failure_after_same_generation_retry(
    site, tab, release, review_bundle, monkeypatch
):
    from tests.integration.test_export_api import approve_request
    from tests.integration.test_workbook_policy import old_order

    with former_policy(monkeypatch):
        body = old_order(site, release, review_bundle, renamed=False)
        run = site.post("/orders/TRIAL/runs", "before-upgrade", body, 202)
        assert site.runner.run_once()
    failure = site.drain(run["run_id"])
    assert failure["error_code"] == "VERSION_MISMATCH"
    path = site.url + "/app/runs/" + run["run_id"]
    login(tab, site, "editor")
    tab.goto(path)
    expect(tab.get_by_text("历史运行", exact=True)).to_have_count(0)
    notice = tab.locator("p.note").filter(has_text="VERSION_MISMATCH")
    expect(notice).to_contain_text("重新运行")

    retry = site.post("/orders/TRIAL/runs", "retry", body, 202)
    result = site.drain(retry["run_id"])
    assert result["status"] == "SUCCEEDED"
    assert result["input_generation"] == failure["input_generation"] == 1
    decision = site.get("/decisions/" + result["result_revision_id"])
    approved = approve_request(site, decision)
    before = site.runner.repo.events("TRIAL")
    for role in ("editor", "viewer"):
        if role == "viewer":
            tab.context.clear_cookies()
            login(tab, site, role)
        tab.goto(path)
        expect(notice).to_contain_text("当前订单")
        assert "重新运行" not in notice.inner_text()
        expect(tab.get_by_text("历史运行", exact=True)).to_be_visible()
        link(tab, "当前订单").click()
        expect(tab.get_by_text("当前批准", exact=True)).to_be_visible()
    assert site.runner.repo.events("TRIAL") == before
    current = site.get("/orders/TRIAL")["current_approval"]
    for field in ("validation_hash", "decision_revision_id"):
        assert current[field] == approved[field]
