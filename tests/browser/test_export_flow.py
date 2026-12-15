"""Export the signed choice and a new review draft from separate decisions."""

from hashlib import sha256

from playwright.sync_api import expect

from tests.browser.pages import button, choose, evidence, link, login, save
from tests.http_cases import start
from tests.integration.test_workbook_export import read_tables
from tests.workflow_cases import invoke_worker


def test_download_is_the_requested_snapshot(tab, site, release, review_bundle, tmp_path, db):
    info = start(site, release, review_bundle)
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 F-TAG").click()
    choose(tab, "INK.2", "复核原件，首次选择线性候选")
    save(tab, "INK.2")
    link(tab, "全单审核").click()
    tab.get_by_label("审批理由").fill("合成订单校验通过")
    button(tab, "批准此版本").click()
    button(tab, "确认批准").click()
    expect(tab.get_by_text("已批准", exact=True).first).to_be_visible()
    signed_url = tab.url
    signed = site.get("/orders/TRIAL")["current_approval"]
    rev = signed["decision_revision_id"]
    assert rev != info["decision_revision_id"]
    link(tab, "审核 F-TAG").click()
    choose(tab, "WAX.1", "资料复核后改选另一个可行候选")
    save(tab, "WAX.1")
    link(tab, "全单审核").click()
    expect(button(tab, "导出批准版")).to_have_count(0)
    button(tab, "导出草稿").click()
    expect(tab.get_by_text("导出已排队", exact=True)).to_be_visible()
    tab.goto(signed_url)
    expect(tab.get_by_text("历史批准", exact=True).first).to_be_visible()
    button(tab, "导出批准版").click()
    expect(tab.get_by_text("导出已排队", exact=True)).to_be_visible()
    expect(link(tab, "下载 草稿")).to_have_count(0)
    expect(link(tab, "下载 批准版")).to_have_count(0)
    order = site.get("/orders/TRIAL")
    assert not order["current_approval"]
    jobs = {item["kind"]: item for item in order["exports"]}
    assert jobs["APPROVED"]["scope"] == "HISTORICAL"
    assert jobs["APPROVED"]["validation_hash"] == signed["validation_hash"]
    assert jobs["DRAFT"]["scope"] == "CURRENT"
    log = invoke_worker(db, site.runner, "--drain")
    assert log.count("READY") == 2
    link(tab, "刷新状态").click()
    expect(link(tab, "下载 批准版")).to_be_visible()
    evidence(tab, "export-history")
    for kind, label, config, title in (
        ("APPROVED", "下载 批准版", "INK.2", "APPROVED"),
        ("DRAFT", "下载 草稿", "WAX.1", "DRAFT — UNRESOLVED"),
    ):
        identity = jobs[kind]["export_id"]
        job = site.get("/exports/" + identity)
        with tab.expect_download() as pending:
            link(tab, label).click()
        saved = tmp_path / (kind + ".xlsx")
        pending.value.save_as(saved)
        assert pending.value.suggested_filename == f"{identity}-{kind}.xlsx"
        assert job["file_hash"] == "sha256:" + sha256(saved.read_bytes()).hexdigest()
        assert job["manifest"]["label"] == kind
        revision = site.runner.repo.revision(job["decision_revision_id"])
        rows, *_, meta = read_tables(saved, title, revision)
        assert [r["config_revision_id"] for r in rows if r["selected"]] == [config]
        assert any(job["validation_hash"] in str(i.values()) for i in meta)
        assert job["validation_hash"] == job["manifest"]["validation_hash"]
    assert site.get("/orders/TRIAL")["current_approval"] is None


def test_history_reports_failed_download_and_retries_the_same_receipt(
    tab, site, release, review_bundle, tmp_path
):
    from busconfig.export.worker import ExportWorker
    from tests.integration.test_export_api import approve_request
    from tests.integration.test_export_worker import job_for

    info = start(site, release, review_bundle, "complete")
    approval = approve_request(site, info)
    path = job_for(site, info, kind="APPROVED")
    worker = ExportWorker(site.runner.repo, site.runner.store)
    assert worker.run_once().status == "READY"
    job = site.get(path)
    obj = worker.store.path(job["file_hash"])
    source = obj.read_bytes()
    login(tab, site, "viewer")
    history = site.url + "/app/orders/TRIAL/history"
    tab.goto(history)
    save_file = link(tab, "下载 批准版")
    notice = tab.get_by_role("alert")
    downloads = []
    tab.on("download", downloads.append)
    url = site.url + path + "?download=true"

    responses = []
    tab.on(
        "response",
        lambda response: responses.append(response.status) if response.url == url else None,
    )

    def attempt(status, code):
        responses.clear()
        save_file.click()
        expect(notice).to_contain_text(code, timeout=6000)
        assert responses == [status]
        expect(tab.get_by_text("可下载", exact=True)).to_have_count(0)
        expect(save_file).to_be_enabled()
        assert not downloads and tab.url == history

    obj.write_bytes(b"corrupt")
    attempt(409, "ARTIFACT_MISMATCH")
    expect(notice).to_contain_text("恢复原件")
    evidence(tab, "failed-download")
    obj.unlink()
    attempt(503, "STORAGE_UNAVAILABLE")
    obj.write_bytes(source)
    tab.context.clear_cookies()
    attempt(401, "UNAUTHORIZED")
    expect(link(tab, "在新标签页登录")).to_be_visible()
    second = tab.context.new_page()
    login(second, site, "viewer")
    second.close()

    # Even a successful HTTP response must match the displayed receipt.
    def alter(route):
        original = route.fetch()
        route.fulfill(response=original, body=b"unrelated bytes")

    tab.route(url, alter, times=1)
    attempt(200, "ARTIFACT_MISMATCH")
    with tab.expect_download() as result:
        save_file.click()
    file = tmp_path / "restored.xlsx"
    result.value.save_as(file)
    assert result.value.suggested_filename == job["export_id"] + "-APPROVED.xlsx"
    assert file.read_bytes() == source and len(downloads) == 1
    expect(notice).to_be_hidden()
    expect(tab.get_by_text("可下载", exact=True)).to_be_visible()
    assert site.get(path) == job and job["validation_hash"] == approval["validation_hash"]
