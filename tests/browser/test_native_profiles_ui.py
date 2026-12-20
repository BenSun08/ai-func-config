"""An operator chooses the version per workbook, then reopens the persisted run."""

import pytest
from playwright.sync_api import expect

from synthetic.renderers.pebble import REVISION, render
from tests.browser.pages import button, evidence, link, login
from tests.http_cases import create


def test_workbooks_selected_before_module_startup_keep_their_roles(
    tab, site, release, native_bundle
):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    login(tab, site)
    # HTML and the file picker can be ready before the imported module arrives.
    pending = []
    module = "**/assets/inputs.js"
    tab.route(module, pending.append)
    with tab.expect_request(module) as loading:
        tab.goto(site.url + "/app/orders/TRIAL/sources", wait_until="commit")
    picker = tab.get_by_label("订单工作簿", exact=True)
    expect(picker).to_be_visible()
    folder = native_bundle / "orders" / "complete"
    picker.set_input_files([folder / "logic.xlsx", folder / "trim.xlsx"])
    assert picker.evaluate("input => input.files.length") == 2
    expect(tab.locator("#roles select[name=role]")).to_have_count(0)
    [route] = pending
    assert route.request == loading.value
    route.continue_()
    tab.wait_for_load_state("domcontentloaded")
    tab.unroute(module)
    roles = tab.locator("#roles select[name=role]")
    expect(roles).to_have_count(2, timeout=3000)
    expect(roles.first).to_have_value("logic")
    expect(roles.last).to_have_value("trim")
    tab.get_by_label("业务版本", exact=True).fill("Mica-full-r1")
    button(tab, "导入并检查").click()
    expect(tab.get_by_text("资料解析完整", exact=True)).to_be_visible()
    receipt = site.get("/orders/TRIAL/imports/IN-1")
    assert receipt["complete"] and not receipt["issues"]
    assert {(doc["role"], doc["original_path"]) for doc in receipt["documents"]} == {
        ("trim", "trim.xlsx"),
        ("logic", "logic.xlsx"),
    }
    tab.get_by_text("更新订单工作簿", exact=True).click()
    picker.set_input_files([folder / "trim.xlsx", folder / "logic.xlsx"])
    expect(roles).to_have_count(2)
    expect(roles.first).to_have_value("trim")
    expect(roles.last).to_have_value("logic")


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_select_and_reopen_native_profiles(tab, site, release, native_bundle, tmp_path, version):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    if version == "v1":
        roles = ("logic", "trim")
        revision = "Mica-full-r1"
        paths = [str(native_bundle / "orders" / "complete" / f"{role}.xlsx") for role in roles]
    else:
        roles = ("logic", "pins", "switches")
        revision = REVISION
        render(tmp_path / "bundle")
        root = tmp_path / "bundle" / "orders" / "pebble"
        paths = [str(root / f"{role}.xlsx") for role in roles]
    tab.get_by_label("订单工作簿", exact=True).set_input_files(paths)
    for role in roles:
        field = tab.get_by_role("combobox", name=f"{role}.xlsx · 表格模板", exact=True)
        if role == "trim":
            expect(field).to_be_hidden()
            continue
        expect(field).to_have_value("v1")
        if version == "v2":
            field.select_option("v2")
    if version == "v2":
        tab.locator("#roles").scroll_into_view_if_needed()
        evidence(tab, "extended-layouts")
        tab.set_viewport_size({"width": 390, "height": 844})
        tab.locator("#roles").scroll_into_view_if_needed()
        expect(tab.locator("#roles select[name=layout]")).to_have_count(3)
        assert tab.evaluate("document.body.scrollWidth <= innerWidth")
        evidence(tab, "extended-layouts-mobile")
    tab.get_by_label("业务版本", exact=True).fill(revision)
    button(tab, "导入并检查").click()
    expect(tab.get_by_text("资料解析完整", exact=True)).to_be_visible()
    tab.reload()
    expect(tab.get_by_text("资料解析完整", exact=True)).to_be_visible()
    receipt = site.get("/orders/TRIAL/imports/IN-1")
    profiles = {role: f"mica-{role}-{version}" for role in roles}
    assert receipt["complete"] and not receipt["issues"]
    assert {d["role"]: d["layout_profile"] for d in receipt["documents"]} == profiles
    for role, profile in profiles.items():
        tab.locator("summary", has_text=f"{role}.xlsx").click()
        expect(tab.get_by_text(f"{profile} · xlsx-values-v2", exact=True)).to_be_visible()

    button(tab, "开始运行").click()
    expect(tab.get_by_text("排队中", exact=True).first).to_be_visible()
    [run] = site.get("/orders/TRIAL")["runs"]
    result = site.drain(run["run_id"])
    # The original demo knowledge has no reviewed engineering constraints for v2.
    assert result["status"] == ("SUCCEEDED" if version == "v1" else "WAITING_REVIEW")
    linked = site.runner.repo.evidence(result["result_revision_id"]).order
    assert {d.role: d.layout_profile for d in linked.source_documents} == profiles
    if version == "v2":
        facts = {fact.property: fact.value for fact in linked.facts}
        assert facts["connection_mode"] == "HARDWIRED"
        assert facts["controller"] == "CTRL-A" and facts["positions"] == 2
        assert facts["sequence"] == (0, 2, 4, 6, 0)
    tab.goto(site.url + "/app/orders/TRIAL")
    if version == "v1":
        expect(button(tab, "批准此版本")).to_be_enabled()
    else:
        expect(button(tab, "批准此版本")).to_be_disabled()
        assert tab.evaluate("document.body.scrollWidth <= innerWidth")
        evidence(tab, "extended-review-mobile")
