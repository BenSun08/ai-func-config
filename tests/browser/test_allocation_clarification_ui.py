"""An unresolved joint obligation must point to both current requirements."""

from playwright.sync_api import expect

from tests.browser.pages import button, link, login
from tests.integration.test_allocation_clarification import BOTH, CODE
from tests.integration.test_native_profiles_http import run_sources
from tests.integration.test_negative_activation import JOINT, _relay


def test_reconcile_allocated_input_and_typed_false_separately(tab, site, tmp_path, release):
    _, _, original = run_sources(site, release, _relay(tmp_path, BOTH, "v1"))
    login(tab, site)
    root = "/app/decisions/" + original["decision_revision_id"]
    issues = [i for i in original["issues"] if i["code"] == CODE]
    assert len(issues) == 2
    for suffix in ("", "/functions/F-CALL", "/functions/F-LAMP"):
        if suffix:
            tab.set_viewport_size({"width": 390, "height": 844})
        tab.goto(site.url + root + suffix)
        for item in issues:
            card = tab.locator("#issue-" + item["issue_id"])
            expect(card).to_be_visible()
            expect(card).to_contain_text(item["message"])
            expect(link(card, "查看原始行")).to_have_count(3)
            for locator in ("logic · B5", "logic · B4", "pins · B4"):
                expect(card).to_contain_text(locator)
            span = "1–18" if "F-LAMP.input" in item["message"] else "20–43"
            expect(card).to_contain_text("第 " + span + " 个字符")
            if suffix:
                expect(tab.locator(".comparison")).to_contain_text("核对联动要求")
            assert "已拒绝的搜索分支" not in card.inner_text()
        assert tab.evaluate("document.body.scrollWidth <= innerWidth")
    current = original
    for generation, (field, value) in enumerate(
        (("input", "CALL-EDGE"), ("steady_supply", "false")), 2
    ):
        tab.goto(
            site.url + "/app/decisions/" + current["decision_revision_id"] + "/functions/F-LAMP"
        )
        tab.get_by_text("补充或更正事实", exact=True).click()
        [fact] = [f for f in current["facts"] if f["property"] == field]
        tab.get_by_label("需更正的字段").select_option(fact["fact_id"])
        tab.get_by_label("更正值", exact=True).fill(value)
        tab.get_by_label("事实依据").fill("当前合成接线与联动要求")
        tab.get_by_label("更正理由").fill("复核接线方式和持续供电条件")
        with tab.expect_response(lambda res: res.url.endswith("/clarifications")) as dispatch:
            button(tab, "保存并重新校验").click()
        assert dispatch.value.status == 200
        expect(tab.get_by_role("status")).to_contain_text("已记录证据")
        rid = site.get("/orders/TRIAL")["working_revision_id"]
        current = site.get("/decisions/" + rid)
        assert current["input_generation"] == generation
        pending = [i for i in current["issues"] if i["code"] == CODE]
        if generation == 2:
            assert len(pending) == 1 and "steady_supply" in pending[0]["message"]
            assert not current["can_approve"] and not current["selections"]
        else:
            assert not pending and current["selections"] == JOINT
            assert current["can_approve"] and current["approval"] is None
            assert any(item["value"] is False for item in current["review"]["facts"])
    old = site.get("/decisions/" + original["decision_revision_id"])
    assert not old["can_approve"] and old["state"] == "SUPERSEDED"
    assert [i for i in old["issues"] if i["code"] == CODE] == issues


def test_same_field_on_another_function_keeps_the_device_label(tab, site, tmp_path, release):
    from tests.integration.test_negative_activation import REQUEST, _logic

    trim, pins, _ = _relay(tmp_path, "", "v2")
    logic = _logic(
        tmp_path,
        [
            ("Stop request", "F-CALL", "MICA-BUTTON", REQUEST + "\nSET input = supply"),
            ("Call lamp", "F-LAMP", "MICA-LIGHT", BOTH),
        ],
        "v2",
    )
    _, _, decision = run_sources(site, release, [trim, pins, logic])
    assert not decision["can_approve"] and not decision["selections"]
    inputs = {f["fact_id"]: f for f in decision["facts"] if f["property"] == "input"}
    assert len(inputs) == 2
    [conflict] = [
        i
        for i in decision["issues"]
        if i["code"] == CODE and inputs.keys() & set(i["evidence_ids"])
    ]
    assert conflict["resolution_target"] == "F-LAMP"
    [lamp] = inputs.keys() & set(conflict["evidence_ids"])
    [button_fact] = inputs.keys() - {lamp}
    short = _short(inputs[lamp]["subject_id"])
    assert short != _short(inputs[button_fact]["subject_id"])
    login(tab, site)
    tab.set_viewport_size({"width": 390, "height": 844})
    root = "/app/decisions/" + decision["decision_revision_id"]
    issue = conflict["issue_id"]
    for suffix in ("", "/functions/F-CALL", "/functions/F-LAMP"):
        tab.goto(site.url + root + suffix)
        expect(tab.locator("#issue-" + issue)).to_contain_text(short)
        if suffix:
            expect(tab.locator(f'.comparison a[href="#issue-{issue}"]')).to_contain_text(short)
        assert tab.evaluate("document.body.scrollWidth <= innerWidth")
    tab.get_by_text("补充或更正事实", exact=True).click()
    menu = tab.get_by_label("需更正的字段")
    expect(menu.locator(f'option[value="{button_fact}"]')).to_have_count(0)
    expect(menu.locator(f'option[value="{lamp}"]')).to_have_text(f"input · supply · {short}")
    menu.select_option(label=f"input · supply · {short}")
    expect(menu).to_have_value(lamp)


def _short(key):
    return key if len(key) <= 24 else key[:12] + "…" + key[-7:]


def test_similar_questions_lead_to_the_right_instance(tab, site, tmp_path, release):
    from tests.integration.test_allocation_clarification import two_lamps

    _, _, decision = run_sources(site, release, two_lamps(tmp_path))
    login(tab, site)
    tab.set_viewport_size({"width": 390, "height": 844})
    original = decision["decision_revision_id"]
    issues = [i for i in decision["issues"] if i["code"] == CODE]
    assert len(issues) == 4 and len({i["message"] for i in issues}) == 2
    facts = {f["fact_id"]: f for f in decision["facts"]}
    pending = {}
    for issue in issues:
        [identifier] = set(issue["evidence_ids"]) & facts.keys()
        pending[issue["issue_id"]] = identifier
    assert len(set(pending.values())) == 4
    root = "/app/decisions/" + original
    for suffix in ("", "/functions/F-CALL", "/functions/F-LAMP"):
        tab.goto(site.url + root + suffix)
        for issue, fact in pending.items():
            short = _short(facts[fact]["subject_id"])
            expect(tab.locator("#issue-" + issue)).to_contain_text(short)
            if suffix:
                expect(tab.locator(f'.comparison a[href="#issue-{issue}"]')).to_contain_text(short)
            if suffix == "/functions/F-LAMP":
                expect(tab.locator(f'option[value="{fact}"]')).to_contain_text(short)
        assert tab.evaluate("document.body.scrollWidth <= innerWidth")
    for generation, fact in enumerate(pending.values(), 1):
        assert not decision["can_approve"] and not decision["selections"]
        reply = site.post(
            "/orders/TRIAL/clarifications",
            f"lamp-{generation}",
            dict(
                expected_decision_revision_id=decision["decision_revision_id"],
                expected_generation=generation,
                kind="fact",
                fact_id=fact,
                value="CALL-EDGE" if facts[fact]["property"] == "input" else False,
                basis="Independent synthetic instance",
                reason="Recheck this lamp",
            ),
        )
        decision = site.get("/decisions/" + reply["decision_revision_id"])
        remaining = [i for i in decision["issues"] if i["code"] == CODE]
        assert len(remaining) == 4 - generation
        assert {ref for i in remaining for ref in i["evidence_ids"] if ref in facts} == set(
            list(pending.values())[generation:]
        )
    assert decision["can_approve"] and decision["selections"] == JOINT
    assert len([f for f in decision["facts"] if f["property"] == "input"]) >= 2
    assert not site.get("/decisions/" + original)["can_approve"]
