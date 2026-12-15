"""Typed reviews travel from the form to the exact pinned decision."""

import json

import pytest
from playwright.sync_api import expect

from tests.browser.pages import button, link, login
from tests.http_cases import start


def answer(tab, site, release, review_bundle, case, owner, field, value):
    source = start(site, release, review_bundle, case)
    login(tab, site)
    link(tab, "打开 TRIAL").click()
    link(tab, "审核 " + owner).click()
    tab.get_by_text("补充或更正事实", exact=True).click()
    item = next(f for f in source["facts"] if f["property"] == field)
    tab.get_by_label("需更正的字段").select_option(item["fact_id"])
    hint = tab.locator("#type-note").inner_text()
    tab.get_by_label("更正值", exact=True).fill(value)
    tab.get_by_label("事实依据").fill("依据原始合成输入")
    tab.get_by_label("更正理由").fill("复核类型与值")
    with tab.expect_response(lambda res: res.url.endswith("/clarifications")) as dispatch:
        button(tab, "保存并重新校验").click()
    response = dispatch.value
    assert response.status == 200, response.text()[:140]
    expect(tab.get_by_role("status")).to_contain_text("已记录证据")
    rid = site.get("/orders/TRIAL")["current_revision_id"]
    revised = site.get("/decisions/" + rid)
    received = json.loads(response.request.post_data)["value"]
    assert rid != source["decision_revision_id"] and revised["input_generation"] == 2
    stored = revised["review"]["facts"][0]["value"]
    assert json.dumps(received) == json.dumps(stored)
    return hint, stored, revised


@pytest.mark.parametrize(
    "literal,allowed",
    [("[0,2.0,5,0]", False), ("[0,9007199254740993,5,0]", False), ("[0,2,5,0]", True)],
)
def test_sequence_numbers_keep_type_and_precision(
    tab, site, release, review_bundle, literal, allowed
):
    _, stored, current = answer(
        tab, site, release, review_bundle, "complete", "F-LEVEL", "sequence", literal
    )
    assert json.dumps(stored) == json.dumps(json.loads(literal))
    assert current["can_approve"] is allowed
    assert current["selections"] == ({"F-LEVEL": "LEVEL-A.1"} if allowed else {})
    approval = dict(
        expected_generation=2,
        payload_hash=current["payload_hash"],
        validation_hash=current["validation_hash"],
        reason="Verify the exact observed sequence",
    )
    result = site.post(
        "/decisions/" + current["decision_revision_id"] + "/approvals",
        "review",
        approval,
        200 if allowed else 409,
    )
    if allowed:
        assert result["decision_revision_id"] == current["decision_revision_id"]
    else:
        assert result["code"] == "APPROVAL_BLOCKED"
        assert site.get("/orders/TRIAL")["current_approval"] is None


@pytest.mark.parametrize("entry", ['["local","announced"]', "local"])
def test_one_of_keeps_all_allowed_values(tab, site, release, review_bundle, entry):
    hint, stored, current = answer(
        tab, site, release, review_bundle, "review-counter", "F-CALL", "mode", entry
    )
    assert "JSON 数组" in hint
    assert stored == (json.loads(entry) if entry.startswith("[") else entry)
    assert current["selections"].get("F-CALL") == "STORE.1"


def test_range_and_nested_numeric_literals_keep_their_json_types(tab, site):
    # The Mica release does not define a range property. Exercise the actual
    # browser serializer against a synthetic field and the native server validator.
    from busconfig.domain.contracts import AttributeSpec
    from busconfig.validation.candidate import valid_order_value

    login(tab, site)
    result = tab.evaluate("""async () => {
      const {clarify, jsonBody, InvalidInput} = await import("/assets/inputs.js");
      const form = document.createElement("form");
      form.dataset.operation="fact";
      const select = document.createElement("select");
      select.name="fact";
      select.add(new Option("duration","synthetic",true,true));
      form.append(select);
      const option=select.selectedOptions[0];
      function build(meta,value) {
        Object.assign(option.dataset,meta);
        const values=new FormData(form);
        values.set("value",value);
        values.set("reason","Value entry");
        values.set("basis","Synthetic field");
        try { return jsonBody(clarify(form,values)); }
        catch (e) { if (e instanceof InvalidInput) return null; throw e; }
      }
      const range={type:'DECIMAL',operator:'RANGE_WITHIN',unit:'ms'};
      return [
        build(range, '[0.0, 2.5]'), build(range,'[0,1,2]'),
        build({...range,type:'INTEGER'}, '[1,2.0]'),
        build({type:'INTEGER',operator:'EQ',unit:'ms'}, '9007199254740993'),
        build({type:'ENUM', operator:'EQ',unit:''}, 'local'),
        build({type:'BINDING_LIST',operator:'SET_EQUALS'},'[{"port":9007199254740993,"offset":1.0}]')
      ];
    }""")
    value, extra, fraction, integer, scalar, nested = [
        json.loads(x)["value"] if x else None for x in result
    ]
    assert extra is None and fraction is None
    assert isinstance(value["value"][0], float) and value["unit"] == "ms"
    spec = AttributeSpec(
        attribute_code="duration",
        value_type="DECIMAL",
        comparison_operator="RANGE_WITHIN",
        unit="ms",
    )
    assert valid_order_value(spec, dict(value=tuple(value["value"]), unit=value["unit"]))
    assert integer == {"value": 9007199254740993, "unit": "ms"}
    assert scalar == "local"
    assert nested[0]["port"] == 9007199254740993 and type(nested[0]["offset"]) is float
