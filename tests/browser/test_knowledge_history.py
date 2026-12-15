"""Audit receipts are still available if original knowledge files become unreadable."""

import pytest
from playwright.sync_api import expect

from tests.browser.pages import button, link, login
from tests.http_cases import knowledge_files


@pytest.mark.parametrize("released", [False, True])
def test_knowledge_receipt_survives_original_damage(site, tab, review_bundle, released):
    imported = site.request(
        "POST", "/knowledge/imports", 201, key="draft", files=knowledge_files(review_bundle)
    )
    identity = imported["import_id"]
    draft = site.get("/knowledge/imports/" + identity)
    confirm = dict(
        import_id=identity,
        knowledge_snapshot_id=imported["snapshot_id"],
        reason="已核对合成知识版本",
    )
    if released:
        site.post("/knowledge/releases", "release", confirm, 201)
    target = site.runner.store.path(draft["documents"][0]["byte_hash"])
    original = target.read_bytes()
    target.write_bytes(b"corrupt")
    login(tab, site)
    url = site.url + "/app/knowledge/" + identity
    assert tab.goto(url).status == 200
    expect(tab.get_by_text("原始文件校验失败", exact=False)).to_be_visible()
    expect(tab.get_by_text(imported["snapshot_id"], exact=True)).to_be_visible()
    expect(button(tab, "发布此版本")).to_have_count(0)
    if released:
        expect(tab.get_by_text(confirm["reason"], exact=False)).to_be_visible()
    else:
        assert (
            site.post("/knowledge/releases", "invalid", confirm, 409)["code"] == "ARTIFACT_MISMATCH"
        )
    assert (
        site.request("GET", "/knowledge/imports/" + identity + "/contents", 409)["code"]
        == "ARTIFACT_MISMATCH"
    )
    target.unlink()
    assert tab.reload().status == 200
    expect(tab.get_by_text("原始文件暂时无法读取", exact=False)).to_be_visible()
    expect(button(tab, "发布此版本")).to_have_count(0)
    assert str(target) not in tab.content()
    target.write_bytes(original)
    assert tab.reload().status == 200
    expect(tab.get_by_text("原始文件暂时无法读取", exact=False)).to_have_count(0)
    expect(button(tab, "发布此版本")).to_have_count(0 if released else 1)
    link(tab, "返回版本列表").click()
    expect(tab.get_by_role("heading", name="导入记录")).to_be_visible()
