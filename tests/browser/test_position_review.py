"""A dimensionless switch count keeps its native integer representation through review."""

from playwright.sync_api import expect

from tests.browser.pages import button, link, login
from tests.integration.test_export_api import approve_request
from tests.integration.test_native_profiles import SWITCH, workbook
from tests.integration.test_native_profiles_http import run_sources, scoped_trial
from tests.integration.test_source_behavior_http import BASE
from tests.level_cases import switch_release


def test_review_switch_positions(tab, site, tmp_path):
    release = switch_release(tmp_path)
    row = SWITCH | {
        "Physical positions": 3,
        "Controlled state sequence": "0/2/5/0",
        "Functional logic": BASE,
    }
    docs = [scoped_trial(tmp_path)[0], workbook(tmp_path, "switches", row)]
    _, _, initial = run_sources(site, release, docs)
    assert not initial["can_approve"]
    original = initial["decision_revision_id"]
    target = next(f for f in initial["facts"] if f["property"] == "positions")
    assert target["value"] == 3
    path = "/orders/TRIAL/clarifications"
    for n, value in enumerate([True, 0, 1000, 2.0, {"value": 2, "unit": "ms"}]):
        answer = dict(
            kind="fact",
            fact_id=target["fact_id"],
            value=value,
            basis="Synthetic position inspection",
            reason="Count physical detents",
            expected_generation=1,
            expected_decision_revision_id=original,
        )
        assert site.post(path, f"wrong-{n}", answer, 409)["code"] == "INVALID_FACT"
    assert site.get("/orders/TRIAL")["input_generation"] == 1

    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 F-LEVEL").click()
    tab.get_by_text("补充或更正事实", exact=True).click()
    tab.get_by_label("需更正的字段").select_option(target["fact_id"])
    expect(tab.locator("#type-note")).to_contain_text("整数")
    tab.get_by_label("更正值", exact=True).fill("2")
    tab.get_by_label("事实依据").fill("合成台架实测")
    tab.get_by_label("更正理由").fill("复核物理档位")
    with tab.expect_response(lambda r: r.url.endswith(path)) as response:
        button(tab, "保存并重新校验").click()
    reply = response.value
    assert reply.status == 200, reply.json().get("code")
    assert type(reply.request.post_data_json["value"]) is int
    expect(tab.get_by_role("status")).to_contain_text("已记录证据")
    current = site.get("/orders/TRIAL")["current_revision_id"]
    assert current != original
    revised = site.get("/decisions/" + current)
    assert revised["input_generation"] == 2 and revised["can_approve"]
    assert revised["review"]["facts"][0]["value"] == 2
    assert revised["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    assert approve_request(site, revised)["validation_hash"] == revised["validation_hash"]
    assert site.get("/decisions/" + original)["facts"] == initial["facts"]
