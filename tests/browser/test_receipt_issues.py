"""Import completeness and source issues are independent properties."""

import json

import pytest
from playwright.sync_api import expect

from tests.browser.pages import button, link, login
from tests.http_cases import create, upload_items


@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("E19", "SOURCE_CONFLICT"),
        ("M38-r1", "MULTIPLE_CONFIGS_FOR_FUNCTION"),
        ("review-manual", "UNPARSED_REQUIREMENT"),
    ],
)
def test_complete_import_preserves_issues_on_sources_page(
    tab, site, release, review_bundle, name, code
):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    parts = upload_items(review_bundle, name)
    if name == "M38-r1":
        meta = json.loads(parts["data"]["metadata"])
        parts["data"]["metadata"] = json.dumps(dict(meta, order_revision=name))
    result = site.request("POST", "/orders/TRIAL/documents", 201, key="native", **parts)
    receipt = site.get("/orders/TRIAL/imports/" + result["import_id"])
    assert receipt["complete"] and any(i["code"] == code for i in receipt["issues"])
    login(tab, site)
    with tab.expect_response(site.url + "/app/orders/TRIAL/sources") as response:
        link(tab, "打开 TRIAL").click()
    assert response.value.status == 200
    expect(tab.get_by_text("资料解析完整", exact=True)).to_be_visible()
    expect(tab.get_by_text(code, exact=True).first).to_be_visible()
    expect(button(tab, "开始运行")).to_be_enabled()
