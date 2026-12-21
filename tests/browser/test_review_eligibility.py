"""Keep the current review action consistent with service eligibility."""

from io import BytesIO

from openpyxl import load_workbook
from playwright.sync_api import expect

from tests.browser.pages import button, evidence, link, login
from tests.http_cases import create, start, upload_items
from tests.integration.test_export_api import approve_request


def test_incomplete_source_explains_why_fields_cannot_be_corrected(
    site, release, review_bundle, tab
):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    parts = upload_items(review_bundle, "review-missing")
    for index, (role, (name, content)) in enumerate(parts["files"]):
        if role != "trim":
            continue
        book = load_workbook(BytesIO(content))
        book.create_sheet("unmapped").append(["Route tag", "other socket"])
        out = BytesIO()
        book.save(out)
        book.close()
        parts["files"][index] = (role, (name, out.getvalue()))
    made = site.request("POST", "/orders/TRIAL/documents", 201, key="upload", **parts)
    assert not site.get("/orders/TRIAL/imports/" + made["import_id"])["complete"]
    run = site.post(
        "/orders/TRIAL/runs",
        "process",
        dict(
            knowledge_snapshot_id=release.snapshot_id,
            expected_generation=1,
            expected_decision_revision_id=None,
        ),
        202,
    )
    rid = site.drain(run["run_id"])["result_revision_id"]
    info = site.get(f"/decisions/{rid}/functions/F-TAG")
    assert any(issue["code"] == "PARSE_INCOMPLETE" for issue in info["packet"]["context"]["issues"])
    field = next(item for item in info["facts"] if item["property"] == "Socket")
    command = dict(
        kind="fact",
        fact_id=field["fact_id"],
        expected_generation=1,
        expected_decision_revision_id=rid,
        value="slate",
        reason="typed answer",
        basis="original",
    )
    assert (
        site.post("/orders/TRIAL/clarifications", "invalid", command, 409)["code"] == "INVALID_FACT"
    )
    assert site.get("/orders/TRIAL")["input_generation"] == 1
    login(tab, site)
    tab.goto(site.url + "/app/decisions/" + rid + "/functions/F-TAG")
    assert tab.locator('form[data-operation="fact"]').count() == 0
    expect(tab.get_by_text("请先修复资料映射或关联问题", exact=False)).to_be_visible()
    assert info["fact_corrections_blocked"] and info["correctable_facts"] == {}
    with tab.expect_response(site.url + "/app/orders/TRIAL/sources") as response:
        link(tab, "核对资料").click()
    assert response.value.status == 200
    expect(tab.get_by_text("资料解析不完整", exact=True)).to_be_visible()
    tab.get_by_text("更新订单工作簿", exact=True).click()
    source = review_bundle / "orders" / "review-missing" / "trim.xlsx"
    tab.get_by_label("订单工作簿", exact=True).set_input_files(str(source))
    tab.get_by_label("业务版本", exact=True).fill("Mica-review-missing-R1")
    tab.get_by_label("更新原因", exact=True).fill("移除误附的未映射工作表")
    button(tab, "导入并检查").click()
    expect(tab.get_by_text("资料解析完整", exact=True)).to_be_visible()
    assert site.get("/orders/TRIAL")["input_generation"] == 2
    button(tab, "开始运行").click()
    expect(tab.get_by_text("排队中", exact=True).first).to_be_visible()
    run = site.get("/orders/TRIAL")["runs"][0]
    assert site.drain(run["run_id"])["status"] == "WAITING_REVIEW"


def test_new_validation_after_approval_requires_a_new_decision(site, release, review_bundle, tab):
    current = start(site, release, review_bundle, "complete")
    rid = current["decision_revision_id"]
    repo = site.runner.repo
    approved = approve_request(site, current)
    other = repo.report(rid).model_copy(
        update=dict(report_hash=None, report_id="later", validator_version="later-replay")
    )
    repo.attach_report("TRIAL", other)
    after = site.get("/decisions/" + rid)
    assert after["current"] and after["approval_eligible"] and not after["can_approve"]
    assert (
        after["approval"]["validation_hash"]
        == approved["validation_hash"]
        != after["validation_hash"]
    )
    login(tab, site)
    tab.goto(site.url + "/app/decisions/" + rid)
    assert not tab.get_by_text("可审批", exact=True).count()
    assert after["state"] == "DRAFT" and after["approval_superseded"]
    expect(tab.get_by_text("历史批准", exact=True)).to_be_visible()
    expect(button(tab, "批准此版本")).to_have_count(0)
    expect(tab.get_by_text("历史批准仅适用于原报告", exact=False)).to_be_visible()
    link(tab, "重新生成决策").click()
    expect(button(tab, "开始运行")).to_be_enabled()

    tab.context.clear_cookies()
    login(tab, site, "viewer")
    link(tab, "打开 TRIAL").click()
    expect(link(tab, "重新生成决策")).to_have_count(0)
    expect(tab.get_by_text("请联系资料编辑员或审核员", exact=False)).to_be_visible()
    tab.context.clear_cookies()
    login(tab, site, "editor")
    link(tab, "打开 TRIAL").click()
    link(tab, "重新生成决策").click()
    expect(button(tab, "开始运行")).to_be_enabled()


def test_validation_upgrade_blocks_current_approval_and_stale_page(
    site, release, review_bundle, tab, monkeypatch
):
    from busconfig.validation import order as validator

    current = start(site, release, review_bundle, "complete")
    path = "/decisions/" + current["decision_revision_id"]
    assert site.get(path)["can_approve"]
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    tab.get_by_label("审批理由").fill("审查旧版校验结果")
    button(tab, "批准此版本").click()
    with monkeypatch.context() as change:
        change.setattr(validator, "VERSION", "whole-order-next")
        button(tab, "确认批准").click()
        expect(tab.get_by_role("alert")).to_contain_text("REPORT_REPLAY_MISMATCH")
        expect(tab.get_by_role("alert")).to_contain_text("重新生成决策")
        expect(button(tab, "批准此版本")).to_be_disabled()
        expect(tab.get_by_text("可审批", exact=True)).to_have_count(0)
        after = site.get(path)
        assert after["current"] and after["approval_eligible"] and after["validation_outdated"]
        assert not after["can_approve"] and after["state"] == "DRAFT" and not after["approval"]
        link(tab, "读取最新版本").click()
        expect(tab.get_by_text("校验器版本已变更", exact=False)).to_be_visible()
        expect(button(tab, "批准此版本")).to_be_disabled()
        link(tab, "重新生成决策").click()
        expect(button(tab, "开始运行")).to_be_enabled()
    assert site.get(path)["can_approve"]
    approve_request(site, current)
    with monkeypatch.context() as change:
        change.setattr(validator, "VERSION", "whole-order-next")
        assert site.get(path)["state"] == "APPROVED"


def test_manual_conflict_keeps_original_history_without_offering_a_signature(
    site, review_bundle, release, tab, monkeypatch
):
    from tests.integration.test_manual_versions import legacy_decision

    rid = legacy_decision(site, review_bundle, release, monkeypatch)
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    expect(tab.get_by_text("最新报告未能核对全部人工结论", exact=False)).to_be_visible()
    expect(button(tab, "批准此版本")).to_be_disabled()
    expect(tab.locator('form[data-operation="export"]')).to_have_count(0)
    expect(tab.get_by_text("可审批", exact=True)).to_have_count(0)
    assert rid in tab.url
    evidence(tab, "manual-conflict")
    link(tab, "重新生成决策").click()
    expect(button(tab, "开始运行")).to_be_enabled()


def test_incomplete_supplement_cannot_hide_the_original_signed_manual_export(
    site, review_bundle, release, tab
):
    from busconfig.export.worker import ExportWorker
    from tests.integration.test_manual_versions import _create, _run, _submit
    from tests.integration.test_workbook_proof import supplement

    _create(site, release, review_bundle)
    first = _run(site, release, 1)
    rid = _submit(site, first, "PASS")["decision_revision_id"]
    path = "/decisions/" + rid
    original = site.get(path)
    approval = approve_request(site, original)
    repo = site.runner.repo
    report = repo.report(rid)
    repo.attach_report(
        "TRIAL", supplement(report, (c for c in report.checks if c.method != "MANUAL_REVIEW"))
    )
    view = site.get(path)
    assert view["manual_mismatch"] and view["approval_superseded"]
    assert not view["signed_manual_mismatch"]
    login(tab, site)
    tab.goto(site.url + "/app" + path)
    expect(tab.get_by_text("最新报告未能核对全部人工结论", exact=False)).to_be_visible()
    expect(button(tab, "导出草稿")).to_have_count(0)
    expect(button(tab, "导出批准版")).to_have_count(1)
    evidence(tab, "manual-supplement")
    button(tab, "导出批准版").click()
    expect(tab.get_by_text("导出已排队", exact=True)).to_be_visible()
    assert ExportWorker(repo, site.runner.store).run_once().status == "READY"
    (saved,) = site.get("/orders/TRIAL")["exports"]
    receipt = site.get("/exports/" + saved["export_id"])
    assert receipt["scope"] == "HISTORICAL"
    assert (
        receipt["manifest"]["validation_hash"]
        == approval["validation_hash"]
        != view["validation_hash"]
    )


def test_signed_legacy_file_is_marked_historical_and_still_downloadable(
    site, review_bundle, release, monkeypatch, tab
):
    from tests.integration.test_manual_versions import signed_legacy_export

    _, _, url, original = signed_legacy_export(site, review_bundle, release, monkeypatch)
    login(tab, site)
    tab.goto(site.url + "/app/orders/TRIAL/history")
    expect(tab.get_by_text("历史批准", exact=True)).to_be_visible()
    article = tab.locator("article").filter(has_text="批准版")
    expect(article).to_contain_text("历史版本")
    download = article.get_by_role("button", name="下载 批准版")
    expect(download).to_be_enabled()
    expect(download).to_have_attribute("data-url", url + "?download=true")
    expect(download).to_have_attribute("data-current", "false")
    expect(download).to_have_attribute("data-receipt", original["file_hash"])


def test_changed_manual_requirement_disables_approval_and_export(site, review_bundle, release, tab):
    from tests.integration.test_manual_report import changed_check, manual_pass
    from tests.integration.test_workbook_proof import supplement

    report, check = manual_pass(site, review_bundle, release)
    changed = changed_check(report, check, requirement_ids=("REQ-OTHER",))
    extra = check.model_copy(
        update={"method": None, "comparator": "MANUAL_REVIEW", "check_id": "EXTRA-MANUAL"}
    )
    variants = (
        changed,
        changed.model_copy(update={"approval_eligible": False, "report_hash": None}),
        supplement(report, (*report.checks, extra)),
        supplement(
            report,
            (
                *report.checks,
                extra.model_copy(
                    update={"method": "EXACT_FIELD", "comparator": "v1/EQ", "reason": "SAME_VALUE"}
                ),
            ),
        ),
    )
    login(tab, site)
    for variant in variants:
        site.runner.repo.attach_report("TRIAL", variant)
        tab.goto(site.url + "/app/decisions/" + report.decision_revision_id)
        expect(tab.get_by_text("最新报告未能核对全部人工结论", exact=False)).to_be_visible()
        expect(button(tab, "批准此版本")).to_be_disabled()
        expect(tab.locator('form[data-operation="export"]')).to_have_count(0)
        expect(link(tab, "重新生成决策")).to_be_visible()
