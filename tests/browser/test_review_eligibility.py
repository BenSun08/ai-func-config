"""Keep the current review action consistent with service eligibility."""

from io import BytesIO

from openpyxl import load_workbook
from playwright.sync_api import expect

from tests.browser.pages import button, link, login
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
