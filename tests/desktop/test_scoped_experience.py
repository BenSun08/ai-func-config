"""Real releases and paired original orders for the three engineering layers."""

import pytest

from busconfig.desktop import records, runs
from busconfig.desktop.boundary import Fault
from busconfig.domain.reviews import gap_supported
from busconfig.domain.serialization import canonical_hash
from busconfig.knowledge.rule_contracts import REVIEWED_PROFILE
from busconfig.validation.constraints import RuleContext
from tests.desktop.test_native_workstation import (
    accept,
    expected,
    grants,
    preview,
    publish_conditions,
    unchanged,
    use_first_schedule_reading,
)
from tests.desktop.test_native_workstation import (
    author as author,
)
from tests.desktop.test_native_workstation import (
    quartz as quartz,
)
from tests.desktop.test_schedule_facts import SIGNAL, write_originals

S4 = "F-Q-S4-08_2"
S5 = "F-Q-S5-08_2"
BASE = {
    "编号": "ENTRY",
    "版本": "1",
    "范围": "Q",
    "触发证据": SIGNAL + ":vehicle.option_selected=TRUE & vehicle.count=1件 & "
    "pins.direction=输入 & switches.message_role=事件 & "
    "switches.enabled=TRUE & logic.window_ms=0ms",
    "作用": "推导",
    "目标功能": SIGNAL,
    "目标版本": None,
    "前提版本": None,
    "例外": "pins.multiplex=维护",
    "证据缺失": "待核",
    "依据": "合成接口条款。核实同一面板的输入与请求时窗。",
    "作者": "合成工程师",
    "生效日期": "2026-01-01",
    "截止日期": "2026-12-31",
    "反例": "pins.direction=输出",
}
PRESS_ENTRY = BASE | {
    "目标功能": S5,
    "触发证据": f"{S5}:logic.event=首次按下",
    "反例": "logic.event=再次按下",
    "例外": "无",
    "依据": "核对首次按下对应的动作及例外。",
}
HARD = BASE | {
    "编号": "NEED",
    "触发证据": SIGNAL + ":derived.ENTRY.1=TRUE",
    "作用": "要求",
    "目标功能": S4,
    "例外": "无",
    "证据缺失": "阻断",
    "依据": "合成接口条款。存在本地请求时要求操作入口。",
}
HINT = HARD | {
    "编号": "LOOK",
    "目标功能": S5,
    "作用": "提示",
    "证据缺失": "待核",
    "依据": "复核面板的例外和提示复位条件。",
}


def publish(client, rows):
    key = client.edit_experience(rows)["draft"]
    return client.publish_experience(key)


def bind(client, folder, updates=None, **params):
    changes = {"switches": {"I7": "设置 pattern = flash"}, "pins": {"H8": "常用", "H9": "常用"}}
    for role, cells in (updates or {}).items():
        changes.setdefault(role, {}).update(cells)
    write_originals(folder / "orders/complete", changes, pair=True)
    files = grants(client, folder)
    accept(client, files, preview(client, files))
    head = client.run(**params)
    return head, records.load_draft(client.app.store, head["revision"])


def projection(client):
    ctx = runs.inputs(client.app.store, "fixed", 10000)
    return RuleContext(ctx.order, ctx.knowledge)


def test_verified_derivation_activates_one_rule_and_a_separate_hint(author, quartz):
    c = author
    publish(c, [HARD, HINT, BASE])
    [receipt] = c.rows("experience", target="receipt")
    assert receipt["compiler"] == REVIEWED_PROFILE and receipt["passed"]
    cases = c.rows("experience", target="cases")
    assert len(cases) == 3 * 8
    assert all(r["passed"] and r["observed"] == r["expected"] for r in cases)
    negative = next(r for r in cases if r["rule"] == "NEED.1" and r["case"] == "counterexample")
    assert negative["inputs"][0]["pins.direction"] == "输出"
    head, draft = bind(c, quartz)
    assert head["eligible"] and c.selections() == expected("111111111")
    rules = projection(c)
    assert rules.schedule.outcomes == {"ENTRY.1": "TRUE", "NEED.1": "TRUE", "LOOK.1": "TRUE"}
    [derived] = rules.schedule.facts.values()
    assert derived.property == "derived.ENTRY.1" and derived.value is True
    included = [a for a in draft.order.assertions if a.assertion_id in derived.assertion_ids]
    assert {a.value for a in included if a.property == "Component ID"} == {"ART-1"}
    assert {a.property for a in included} >= {"count", "direction", "enabled", "event", "window_ms"}
    assert all(a.statement_scope == "CURRENT_ORDER" for a in included)
    outcome = rules.evaluate(draft.plan.selections)
    [effect] = outcome.effects
    assert effect.rule_revision_id == "NEED.1"
    assert {derived.fact_id, *derived.assertion_ids} <= set(effect.evidence_ids)
    assert set(effect.evidence_ids) <= set(draft.validation.evidence_ids)
    assert len(draft.plan.active_derived_requirements) == 1
    packet = draft.preparation.packets[S5]
    assert packet.context.review_hints == {"LOOK.1": HINT["依据"]}
    assert HINT["依据"] not in packet.context.unanswered_questions
    assert "LOOK.1" in {r.rule_revision_id for r in packet.rules}
    before = unchanged(c)
    trace = {r["rule"]: r for r in c.rows("rule_checks")}
    entry, need, look = (trace[k] for k in ("ENTRY.1", "NEED.1", "LOOK.1"))
    assert entry["layer"] == "DERIVATION" and not entry["applied"]
    assert entry["device_count"] == 1 and entry["derived"][0]["device"] == "ART-1"
    assert entry["derived"][0]["fact"] == derived.fact_id
    shown = {s["field"]: s for s in entry["sources"] if "field" in s}
    assert shown["logic.window_ms"]["value"] == 0 and shown["logic.window_ms"]["unit"] == "ms"
    assert shown["pins.multiplex"]["cell"] == "H8"
    assert need["layer"] == "HARD" and need["applied"] and need["parents"] == ["ENTRY.1"]
    assert look["layer"] == "HINT" and not look["applied"] and look["hint"]
    assert look["retrieved"] == [S5]
    [dependency] = c.rows("rule_checks", target="ENTRY.1")
    assert dependency["reason"] == "REFERENCED" and dependency["consumers"] == ["LOOK.1", "NEED.1"]
    [hint] = c.rows("rule_checks", target="LOOK.1")
    assert hint["impact"] == "UNCHANGED" and hint["changed"] == 0
    [check] = c.rows("rule_checks", target="NEED.1")
    assert check["impact"] == "CHANGED" and check["changed"] == 1
    assert check["changes"][0]["function"] == S4
    assert unchanged(c) == before
    c.reopen()
    assert c.confirm(head)["revision"] == head["revision"]


@pytest.mark.parametrize(
    "changes,expected_state",
    [
        ({"pins": {"D8": "输出", "D9": "输入"}}, "FALSE"),
        ({"logic": {"G10": 100, "G11": 0}}, "FALSE"),
        ({"pins": {"H8": "维护"}}, "EXCEPTED"),
        ({"pins": {"H8": "/"}}, "UNKNOWN"),
        ({"pins": {"H8": "未知"}}, "UNKNOWN"),
    ],
)
def test_never_join_half_matches_or_assume_an_exception_is_absent(
    author, quartz, changes, expected_state
):
    publish(author, [BASE, HARD, HINT])
    head, draft = bind(author, quartz, changes)
    rules = projection(author)
    assert rules.schedule.outcomes["NEED.1"] == expected_state
    rows = author.rows("rule_checks")
    assert all(r["match"] == expected_state and not r["applied"] for r in rows)
    if expected_state == "EXCEPTED":
        assert all(r["sources"][0]["cell"] == "H8" for r in rows)
        assert all(r["sources"][0]["value"] == "维护" for r in rows)
        assert all(r["sources"][0]["matched_exception"] for r in rows)
    else:
        assert not rules.schedule.exception_evidence
        assert not any(s.get("matched_exception") for r in rows for s in r["sources"])
    assert not any(r.get("hint") or r.get("derived") for r in rows)
    assert not rules.schedule.facts and not rules.schedule.hints
    assert not rules.evaluate({}).effects and not draft.plan.active_derived_requirements
    assert S4 not in author.selections() and not head["eligible"]
    if expected_state == "UNKNOWN":
        assert any(
            i.code == "UNKNOWN_REQUIRED_FIELD" and i.resolution_target == "NEED.1"
            for i in rules.evaluate({}).issues
        )
    else:
        assert author.selections() == expected("111011111")


def test_hint_and_derivation_cannot_supply_a_demand_or_a_candidate_check(author, quartz):
    publish(author, [BASE, HINT])
    head, first = bind(author, quartz)
    assert not head["eligible"] and S4 not in author.selections()
    assert not first.plan.active_derived_requirements
    assert first.preparation.packets[S5].context.review_hints == {"LOOK.1": HINT["依据"]}
    checks = canonical_hash(first.validation.checks)
    answers = author.selections()
    publish(author, [BASE])
    _, second = bind(author, quartz)
    assert author.selections() == answers
    assert canonical_hash(second.validation.checks) == checks
    assert not second.preparation.packets[S5].context.review_hints


def test_withdrawn_or_expired_hint_never_enters_current_retrieval(author, quartz):
    publish(author, [BASE, HINT | {"截止日期": "2026-04-30"}])
    _, draft = bind(author, quartz)
    packet = draft.preparation.packets[S5]
    assert HINT["依据"] not in packet.context.unanswered_questions
    assert not packet.context.review_hints
    assert "LOOK.1" not in {r.rule_revision_id for r in packet.rules}


@pytest.mark.parametrize(
    "update",
    [
        {"触发证据": SIGNAL + ":vehicle.order_id=QUARTZ-1"},
        {"触发证据": SIGNAL + ":pins.peer=ART-1"},
        {"触发证据": SIGNAL + ":logic.window_ms=0"},
        {"触发证据": SIGNAL + ":logic.window_ms=0s"},
        {"触发证据": SIGNAL + ":switches.enabled=1"},
        {"触发证据": SIGNAL + ":logic.window_ms=FALSE"},
        {"触发证据": SIGNAL + ":derived.ENTRY.1=TRUE"},
        {
            "触发证据": SIGNAL + ":vehicle.option_selected=TRUE",
            "反例": "vehicle.option_selected=FALSE",
            "例外": "无",
        },
        {"反例": "pins.direction=输入"},
        {"反例": "pins.controller=MAIN"},
        {"反例": None},
        {"目标功能": S5},
        {"例外": None},
        {"例外": "pins.direction=输出"},
        {"证据缺失": "忽略"},
    ],
)
def test_rules_cannot_encode_answers_or_publish_without_a_discriminator(author, update):
    with pytest.raises(Fault):
        author.edit_experience([BASE | update])


@pytest.mark.parametrize(
    "vehicle,expected_state",
    [
        ({"C5": False, "D5": 0, "F5": "未安装", "G5": None}, "FALSE"),
        ({"D5": None, "F5": "选配", "G5": None}, "UNKNOWN"),
    ],
)
def test_device_fitment_follows_the_endpoint_across_sheets(author, quartz, vehicle, expected_state):
    entry = BASE | {"触发证据": SIGNAL + ":pins.direction=输入", "例外": "无"}
    publish(author, [entry, HARD, HINT])
    changes = {
        "vehicle": vehicle,
        "pins": {"J8": None},
        "logic": {"J10": None},
        "switches": {"I9": None},
    }
    _, draft = bind(author, quartz, changes)
    rules = projection(author)
    assert rules.schedule.outcomes["ENTRY.1"] == expected_state
    assert not rules.schedule.facts and not rules.schedule.hints
    assert not rules.evaluate({}).effects and not draft.plan.active_derived_requirements
    facts = rules.schedule.operands
    fields = {
        a.property for a in draft.order.assertions if a.assertion_id in facts[0].assertion_ids
    }
    assert {"direction", "option_selected", "count"} <= fields
    # The same label on another, installed device is an independent witness.
    changes["pins"]["D9"] = "输入"
    _, other = bind(author, quartz, changes)
    [fact] = projection(author).schedule.facts.values()
    assert {
        a.value
        for a in other.order.assertions
        if a.property == "Component ID" and a.assertion_id in fact.assertion_ids
    } == {"ART-2"}


@pytest.mark.parametrize(
    "trigger,negative,exception",
    [
        ("switches.message_role=事件", "switches.message_role=反馈", "switches.enabled=TRUE"),
        ("vehicle.option_selected=TRUE & pins.direction=输入", "pins.direction=输出", "无"),
        ("vehicle.count=1件 & pins.direction=输入", "pins.direction=输出", "无"),
        ("pins.multiplex=预留", "pins.multiplex=独占", "无"),
    ],
)
def test_publication_needs_an_active_positive_witness(author, trigger, negative, exception):
    row = HARD | {"触发证据": SIGNAL + ":" + trigger, "反例": negative, "例外": exception}
    with pytest.raises(Fault, match="INVALID_RULE_SET"):
        author.edit_experience([row])


def _enabled_rule(owner):
    return HARD | {"触发证据": owner + ":switches.enabled=TRUE", "反例": "switches.enabled=FALSE"}


@pytest.mark.parametrize("effect", ["依赖", "互斥"])
@pytest.mark.parametrize("end", ["parent", "target", "inherited"])
def test_scoped_witness_must_agree_with_both_fixed_endpoints(author, quartz, effect, end):
    owner = "F-Q-S6-08_2"
    parent, target = (S4, owner) if end == "target" else (owner, S4)
    publish_conditions(author, quartz, {owner: ("enabled", "FALSE")})
    first = _enabled_rule(owner)
    rule = first | {
        "作用": effect,
        "前提版本": expected("111111111")[parent],
        "目标功能": target,
        "目标版本": expected("111111111")[target],
    }
    rows = [rule]
    if end == "inherited":
        derived = first | {"编号": "SW", "作用": "推导", "目标功能": owner, "证据缺失": "待核"}
        rows = [rule | {"触发证据": owner + ":derived.SW.1=TRUE"}, derived]
    code = "INCOMPATIBLE_TARGET_G3" if end == "target" else "INCOMPATIBLE_PARENT_H3"
    before = author.state, author.rows("events")
    with pytest.raises(Fault, match=code):
        author.edit_experience(rows)
    assert (author.state, author.rows("events")) == before


def test_scoped_witness_respects_implicit_availability_on_a_fixed_endpoint(author, quartz):
    owner = "F-Q-S6-08_2"
    publish_conditions(author, quartz, {owner: ("enabled", "FALSE")})
    rule = HARD | {
        "作用": "依赖",
        "触发证据": owner + ":switches.message_role=事件",
        "反例": "switches.message_role=反馈",
        "前提版本": expected("111111111")[owner],
        "目标版本": expected("111111111")[S4],
    }
    with pytest.raises(Fault, match="INCOMPATIBLE_PARENT_H3"):
        author.edit_experience([rule])


def test_scoped_witness_uses_a_fixed_non_exempt_value(author, quartz):
    first, second = (expected(k * 9)[S5] for k in "12")
    publish_conditions(author, quartz, {first: ("window_ms", "0"), second: ("window_ms", "75")})
    rule = HARD | {
        "触发证据": S5 + ":logic.action=提示",
        "反例": "logic.action=闪烁",
        "例外": "logic.window_ms=0ms",
        "作用": "依赖",
        "前提版本": first,
        "目标版本": expected("111111111")[S4],
    }
    with pytest.raises(Fault, match="INCOMPATIBLE_PARENT_H3"):
        author.edit_experience([rule])
    publish(author, [rule | {"前提版本": second}])
    [positive] = [r for r in author.rows("experience", target="cases") if r["case"] == "positive"]
    assert positive["passed"] and positive["applied"]
    assert positive["inputs"] == [{"logic.action": "提示", "logic.window_ms": 75}]


@pytest.mark.parametrize("ban", [False, True])
def test_scoped_demand_has_to_leave_a_compatible_revision(author, quartz, ban):
    owner = "F-Q-S6-08_2"
    yes = expected("111111111")[owner]
    no = expected("222222222")[owner]
    conditions = {owner: ("enabled", "FALSE")}
    if ban:
        conditions[yes] = ("enabled", "TRUE")
    publish_conditions(author, quartz, conditions)
    demand = _enabled_rule(owner) | {"目标功能": owner}
    prohibit = demand | {"编号": "BAN", "作用": "禁止", "目标版本": yes}
    rows = [demand, prohibit] if ban else [demand]
    key = author.edit_experience(rows)["draft"]
    result = author.mutate("experience.test", draft=key)
    assert not result["passed"] and any(
        failure.startswith("DEPENDENCY_CONFLICT/") for failure in result["failures"]
    )
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        author.mutate("experience.publish", draft=key)
    if ban:
        publish(author, [demand, prohibit | {"目标版本": no}])


def test_scoped_witness_does_not_bind_a_different_functions_switch(author, quartz):
    owner = "F-Q-S6-08_2"
    publish_conditions(author, quartz, {S4: ("enabled", "FALSE")})
    row = _enabled_rule(owner) | {
        "作用": "依赖",
        "前提版本": expected("111111111")[owner],
        "目标版本": expected("111111111")[S4],
    }
    publish(author, [row])
    assert all(r["passed"] for r in author.rows("experience", target="cases"))


def test_hint_does_not_change_the_independent_catalog_gap_proof(author, quartz):
    changes = {
        "switches": {"I7": f"功能 {S4} 必需\n设置 pattern = flash"},
        "logic": {"J8": f"功能 {S5} 必需\n设置 pattern = unseen"},
    }
    keys = []
    for rows in ([BASE], [BASE, HINT]):
        publish(author, rows)
        _, draft = bind(author, quartz, changes)
        packet = draft.preparation.packets[S5]
        knowledge = runs.inputs(author.app.store, "fixed", 10000).knowledge
        key = canonical_hash(packet.candidates.search)
        keys.append((canonical_hash(draft.order), key))
        assert bool(packet.context.review_hints) == (len(rows) == 2)
        assert not packet.context.unanswered_questions
        assert gap_supported(draft.order, draft.preparation, S5, knowledge, key)
    assert keys[0] == keys[1]


def test_exception_filters_the_child_witness_without_erasing_parent_lineage(author, quartz):
    entry = BASE | {"触发证据": SIGNAL + ":pins.direction=输入", "例外": "无"}
    publish(author, [entry, HARD | {"例外": "pins.polarity=低"}])
    changes = {"pins": {"copy": [(8, 10)], "C10": "018", "G10": "低", "H10": "常用"}}
    _, draft = bind(author, quartz, changes)
    rules = projection(author)
    [parent] = rules.schedule.facts.values()
    [effect] = rules.evaluate(draft.plan.selections).effects

    def pins(refs):
        return {
            a.value
            for a in draft.order.assertions
            if a.property == "pin" and a.assertion_id in refs
        }

    assert pins(parent.assertion_ids) == {"017", "018"}
    assert parent.fact_id in effect.evidence_ids
    assert pins(effect.evidence_ids) == {"017"}
    assert not rules.schedule.exception_evidence
    assert "ENTRY.1" in {r.rule_revision_id for r in draft.preparation.packets[S4].rules}


def test_validator_rebuilds_the_dependency_and_rejects_a_forged_plan(author, quartz):
    from busconfig.validation.order import validate_order

    publish(author, [BASE, HARD, HINT])
    _, draft = bind(author, quartz)
    knowledge = runs.inputs(author.app.store, "fixed", 10000).knowledge
    assert validate_order(draft.order, draft.plan, knowledge).approval_eligible
    omitted = draft.plan.model_copy(update={"active_derived_requirements": ()})
    report = validate_order(draft.order, omitted, knowledge)
    assert not report.approval_eligible
    assert "DEPENDENCY_REPLAY_MISMATCH" in {issue.code for issue in report.issues}
    # A stored, valid version for the same target is still insufficient
    # when the new order cannot prove its engineering prerequisite.
    _, missing = bind(author, quartz, {"pins": {"H8": "未知"}})
    overclaim = missing.plan.model_copy(
        update={
            "selections": draft.plan.selections,
            "active_derived_requirements": draft.plan.active_derived_requirements,
        }
    )
    invalid = validate_order(missing.order, overclaim, knowledge)
    assert not invalid.approval_eligible
    assert {"UNKNOWN_REQUIRED_FIELD", "DEPENDENCY_REPLAY_MISMATCH"} <= {
        i.code for i in invalid.issues
    }


@pytest.mark.parametrize(
    "parent,child",
    [
        (BASE, HARD | {"触发证据": S4 + ":derived.ENTRY.1=TRUE"}),
        (BASE | {"生效日期": "2026-01-02"}, HARD),
        (BASE | {"截止日期": "2026-12-30"}, HARD),
        (BASE, HARD | {"触发证据": SIGNAL + ":derived.MISSING.1=TRUE"}),
        (BASE | {"作用": "提示"}, HARD),
        (BASE, HARD | {"触发证据": SIGNAL + ":derived.ENTRY.1=TRUE & pins.direction=输出"}),
        (
            BASE | {"触发证据": SIGNAL + ":derived.NEED.1=TRUE"},
            HARD | {"作用": "推导", "目标功能": SIGNAL, "证据缺失": "待核"},
        ),
    ],
)
def test_only_a_same_subject_active_acyclic_derivation_can_feed_a_rule(author, parent, child):
    with pytest.raises(Fault, match="INVALID_RULE_SET"):
        author.edit_experience([parent, child])


def test_same_device_conjunction_must_use_one_row_for_each_role(author, quartz):
    entry = BASE | {"触发证据": SIGNAL + ":pins.direction=输入", "例外": "无"}
    need = HARD | {"触发证据": SIGNAL + ":derived.ENTRY.1=TRUE & pins.polarity=低"}
    publish(author, [entry, need])
    changes = {"pins": {"copy": [(8, 10)], "C10": "018", "D10": "输出", "G10": "低"}}
    _, draft = bind(author, quartz, changes)
    rules = projection(author)
    assert rules.schedule.outcomes == {"ENTRY.1": "TRUE", "NEED.1": "FALSE"}
    assert S4 not in draft.plan.selections and not draft.plan.active_derived_requirements
    changes["pins"]["D10"] = "输入"
    head, _ = bind(author, quartz, changes)
    assert head["eligible"] and author.selections() == expected("111111111")


SAME_PRESS = {
    "触发证据": SIGNAL + ":pins.direction=输入 & logic.event=再次按下 & "
    "logic.action=提示 & logic.window_ms=0ms",
    "例外": "无",
}
COMPETING = {
    "copy": [(10, 12)],
    "D10": "再次按下",
    "F10": "提示",
    "I10": "无",
    "D12": "再按",
    "F12": "报警",
    "I12": "无",
}


@pytest.mark.parametrize(
    "rule_changes,edits,code",
    [
        (SAME_PRESS, {"logic": COMPETING}, "SOURCE_CONFLICT"),
        (SAME_PRESS, {"logic": COMPETING | {"G12": "/"}}, "UNKNOWN_REQUIRED_FIELD"),
        (SAME_PRESS, {"logic": COMPETING | {"E12": "/"}}, "UNKNOWN_REQUIRED_FIELD"),
        ({}, {"pins": {"E8": "AUX / 017", "D9": "输入"}}, "SOURCE_CONFLICT"),
        ({}, {"pins": {"E8": "AUX / 017", "D9": "输入", "H9": "/"}}, "UNKNOWN_REQUIRED_FIELD"),
        (
            {"触发证据": BASE["触发证据"] + " & logic.guard=维护 & logic.action=提示"},
            {"logic": {"E10": "维护", "F10": "提示", "I10": "维护时关闭提示"}},
            "UNKNOWN_REQUIRED_FIELD",
        ),
    ],
    ids=("same-event", "window", "guard", "opposing-endpoints", "multiplex", "opaque-exception"),
)
def test_counterevidence_must_withhold_all_three_layers(author, quartz, rule_changes, edits, code):
    publish(author, [BASE | rule_changes, HARD, HINT])
    head, draft = bind(author, quartz, edits)
    assert not head["eligible"] and S4 not in author.selections()
    assert code in {i.code for i in draft.order.issues}
    assert not draft.plan.active_derived_requirements
    trace = author.rows("rule_checks")
    assert {r["rule"] for r in trace} == {"ENTRY.1", "LOOK.1", "NEED.1"}
    assert all(r["match"] == "UNKNOWN" for r in trace)
    assert not any(r["applied"] or r.get("derived") or r.get("hint") for r in trace)
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)


def test_a_separately_verified_device_keeps_its_own_witness(author, quartz):
    publish(author, [BASE, HARD, HINT])
    changes = {"logic": {"copy": [(11, 12)], "G12": "/", "F12": "报警"}}
    head, draft = bind(author, quartz, changes)
    assert not head["eligible"] and any(
        i.code == "UNKNOWN_REQUIRED_FIELD" for i in draft.order.issues
    )
    rules = projection(author)
    assert rules.schedule.outcomes == {"ENTRY.1": "TRUE", "NEED.1": "TRUE", "LOOK.1": "TRUE"}
    [derived] = rules.schedule.facts.values()
    devices = {
        a.value
        for a in draft.order.assertions
        if a.property == "Component ID" and a.assertion_id in derived.assertion_ids
    }
    assert devices == {"ART-1"}


def test_derivation_uses_reviewed_switch_without_rewriting_the_source(author, quartz):
    c = author
    owner = "F-Q-S6-08_2"
    publish_conditions(c, quartz, {owner: ("enabled", "TRUE")})
    counter = {"反例": "switches.enabled=FALSE"}
    entry = (
        BASE
        | counter
        | {
            "目标功能": owner,
            "触发证据": owner + ":switches.enabled=TRUE",
            "例外": "无",
        }
    )
    need = HARD | counter | {"触发证据": owner + ":derived.ENTRY.1=TRUE"}
    publish(c, [entry, need])
    head, before = bind(c, quartz, {"switches": {"G8": "未知"}})
    assert not head["eligible"] and S4 not in c.selections()
    assert {r["match"] for r in c.rows("rule_checks")} == {"UNKNOWN"}
    [fact] = [f for f in c.rows("targets", target=owner) if f["property"] == "enabled"]
    assert fact["value_state"] == "MISSING"
    updated = c.edit(
        dict(action="clarify", target=fact["fact_id"], value=True, reason="已核准使能")
    )
    assert updated["eligible"] and c.selections() == expected("111111111")
    draft = records.load_draft(c.app.store, updated["revision"])
    assert draft.order.assertions == before.order.assertions
    [answer] = draft.order.context.review.facts
    assert answer.request_hash in draft.validation.evidence_ids
    checks = {r["rule"]: r for r in c.rows("rule_checks")}
    assert checks["NEED.1"]["applied"] and checks["ENTRY.1"]["device_count"] == 1
    for check in checks.values():
        assert check["match"] == "TRUE" and answer.request_hash in check["evidence"]
        [cell] = [s for s in check["sources"] if s.get("field") == "switches.enabled"]
        assert cell["reviewed"] and cell["value"] is True
        assert cell["cell"] == "G8" and cell["state"] == "KNOWN"
    c.reopen()
    assert c.confirm(updated)["revision"] == updated["revision"]
    assert records.load_draft(c.app.store, head["revision"]).order == before.order

    # A superseding answer must withdraw the derivation and its consumer.
    withdrawn = c.edit(
        dict(action="clarify", target=fact["fact_id"], value=False, reason="核准为停用")
    )
    assert not withdrawn["eligible"] and S4 not in c.selections()
    revised = records.load_draft(c.app.store, withdrawn["revision"])
    assert not revised.plan.active_derived_requirements
    [replacement] = revised.order.context.review.facts
    for check in c.rows("rule_checks"):
        assert not check["applied"] and not check.get("derived")
        assert check["match"] != "TRUE"
        assert replacement.request_hash in check["evidence"]
        assert answer.request_hash not in check["evidence"]
        [cell] = [s for s in check["sources"] if s.get("field") == "switches.enabled"]
        assert cell["reviewed"] and cell["value"] is False


@pytest.mark.parametrize("changes", [{"pins": {"H8": "/"}}, {"logic": {"G10": "/"}}])
def test_unknown_sole_demand_preserves_only_proven_choices(author, quartz, changes):
    from busconfig.validation.order import validate_order

    publish(author, [BASE, HARD, HINT])
    head, draft = bind(author, quartz, changes)
    assert not head["eligible"] and author.selections() == expected("111011111")
    plan = draft.plan
    assert plan.search.complete and plan.search.unresolved_function_ids == (S4,)
    assert not plan.active_derived_requirements and not plan.dependency_edges
    assert not plan.preference_optimal and not plan.best_plan_count
    proof = plan.pending_demand
    assert proof.rule_revision_id == "NEED.1" and proof.function_id == S4
    assert not proof.already_required
    assert dict(proof.verified) == expected("111111111")
    assert set(proof.refuted) == set(expected("222222222").values())
    [blocker] = [i for i in plan.issues if i.issue_id == proof.issue_id]
    assert blocker.code == "UNKNOWN_REQUIRED_FIELD" and blocker.resolution_target == "NEED.1"
    assert blocker in draft.validation.issues and blocker.severity == "BLOCKING"
    assert "ASSESSMENT_MISMATCH" not in {i.code for i in draft.validation.issues}
    author.reopen()
    assert records.load_draft(author.app.store, head["revision"]).plan == plan
    rule = next(r for r in author.rows("rule_checks") if r["rule"] == "NEED.1")
    assert rule["match"] == "UNKNOWN" and not rule["applied"] and rule["retained"] == 8
    assert any(s.get("raw") == "/" and s["state"] == "MISSING" for s in rule["sources"])
    [trace] = author.rows("rule_checks", target="NEED.1")
    assert trace["impact"] == "UNCHANGED" and not trace["changed"]
    assert not trace["eligible"] and not trace["without_eligible"]
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)
    knowledge = runs.inputs(author.app.store, "fixed", 10000).knowledge
    retained = tuple(i for i in plan.issues if i.resolution_target != S4)
    assert len(retained) + 1 == len(plan.issues)
    for change in (
        {"issues": retained},
        {"pending_demand": None},
        {"pending_demand": proof.model_copy(update={"refuted": ()})},
        {"pending_demand": proof.model_copy(update={"already_required": True})},
        {"search": plan.search.model_copy(update={"nodes_visited": 1000})},
        {
            "assessments": tuple(
                a.model_copy(update={"resolution": "EXCLUDED", "unresolved_questions": ()})
                if a.function_id == S4
                else a
                for a in plan.assessments
            )
        },
        {"issues": (), "preference_optimal": True, "best_plan_count": 1},
        {"selections": expected("111111111")},
    ):
        report = validate_order(draft.order, plan.model_copy(update=change), knowledge)
        assert not report.approval_eligible and blocker in report.issues
        assert "ASSESSMENT_MISMATCH" in {i.code for i in report.issues}


def test_pending_demand_cannot_use_a_truncated_search(author, quartz):
    publish(author, [BASE, HARD])
    head, draft = bind(author, quartz, {"pins": {"H8": "/"}}, max_nodes=8)
    assert head["exhausted"] and not head["eligible"]
    assert not draft.plan.selections and not draft.plan.pending_demand
    [row] = author.rows("rule_checks", target="NEED.1")
    assert row["impact"] == "UNVERIFIED" and row["reason"] == "LIMIT"


def test_an_unproven_rule_can_only_repeat_an_explicit_root(author, quartz):
    publish(author, [BASE, HARD])
    head, draft = bind(
        author,
        quartz,
        {"pins": {"H8": "/"}, "switches": {"I7": f"功能 {S4} 必需\n设置 pattern = flash"}},
    )
    assert not head["eligible"] and author.selections() == expected("111111111")
    assert draft.plan.pending_demand.already_required
    assert not draft.plan.active_derived_requirements
    assert not draft.plan.preference_optimal and not draft.plan.best_plan_count
    assert any(i.resolution_target == "NEED.1" for i in draft.validation.issues)
    rule = next(r for r in author.rows("rule_checks") if r["rule"] == "NEED.1")
    assert rule["already_required"] and rule["retained"] == 9 and not rule["applied"]
    [control] = author.rows("rule_checks", target="NEED.1")
    assert control["impact"] == "UNCHANGED" and not control["eligible"]
    assert control["without_eligible"] and not control["changes"]
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)


def test_mutual_exclusion_makes_a_pending_demand_material_to_another_choice(author, quartz):
    exclude = HARD | {
        "编号": "PAIR",
        "触发证据": SIGNAL + ":pins.direction=输入",
        "作用": "互斥",
        "目标版本": expected("111111111")[S4],
        "前提版本": expected("111111111")[S5],
    }
    publish(author, [BASE, HARD, exclude])
    head, draft = bind(author, quartz, {"pins": {"H8": "/"}})
    assert not head["eligible"] and not draft.plan.selections and not draft.plan.pending_demand
    assert projection(author).schedule.outcomes == {
        "ENTRY.1": "UNKNOWN",
        "NEED.1": "UNKNOWN",
        "PAIR.1": "TRUE",
    }


def test_pending_demand_requires_complete_domains_without_shared_resources(author, quartz):
    from busconfig.domain.contracts import ResourceClaim
    from busconfig.knowledge.tabular import TabularSnapshot, identity
    from busconfig.pipeline import run_pipeline

    publish(author, [BASE, HARD])
    _, draft = bind(author, quartz, {"pins": {"H8": "/"}})
    knowledge = runs.inputs(author.app.store, "fixed", 10000).knowledge
    assert draft.plan.pending_demand is not None
    truncated = run_pipeline(draft.order, knowledge, preparation_limit=8)
    assert not truncated.preparation.completeness.complete
    assert not truncated.plan.selections and not truncated.plan.pending_demand

    def shared(revision):
        if revision.function_id not in {S4, S5}:
            return revision
        claim = ResourceClaim(
            resource_id="EXCLUSIVE", direction="OUTPUT", evidence_ids=revision.source_block_ids
        )
        return revision.model_copy(update={"resources": (claim,)})

    revisions = tuple(shared(r) for r in knowledge.config_revisions)
    key = identity(
        knowledge.library, knowledge.experience, revisions, knowledge.sources, knowledge.rules
    )
    altered = TabularSnapshot.model_validate(
        knowledge.model_copy(update={"config_revisions": revisions, "snapshot_id": key})
    )
    coupled = run_pipeline(draft.order, altered)
    assert coupled.preparation.completeness.complete
    assert not coupled.plan.selections and not coupled.plan.pending_demand
    assert not coupled.validation.approval_eligible


def test_an_unknown_ban_is_not_an_optional_demand(author, quartz):
    forbid = HARD | {"作用": "禁止", "目标版本": expected("111111111")[S4]}
    publish(author, [BASE, forbid])
    head, draft = bind(author, quartz, {"pins": {"H8": "/"}})
    assert not head["eligible"] and not draft.plan.selections and not draft.plan.pending_demand
    assert any(i.resolution_target == "NEED.1" for i in draft.validation.issues)


def test_a_setting_without_a_verified_version_cannot_support_both_demand_states(author, quartz):
    publish(author, [BASE, HARD])
    head, draft = bind(
        author,
        quartz,
        {"pins": {"H8": "/"}, "switches": {"I7": "设置 pattern = unseen"}},
    )
    assert not head["eligible"] and not draft.plan.selections and not draft.plan.pending_demand
    assert not any(assessment.eligible for assessment in draft.preparation.packets[S4].assessments)


def _pin_condition(author, quartz, polarity, *, fitment=None, require_vehicle=False):
    owner = "F-Q-S2-08_2"
    trigger = "pins.polarity=低"
    if require_vehicle:
        trigger += " & vehicle.option_selected=TRUE & vehicle.count=1件"
    rule = HARD | {"触发证据": owner + ":" + trigger, "反例": "pins.polarity=高"}
    publish(author, [rule])
    changes = {"pins": {"G6": polarity}, "switches": {"I7": "设置 pattern = flash"}}
    if fitment:
        device, selected, count = fitment
        changes["vehicle"] = {
            "copy": [(5, 9)],
            "A9": owner,
            "B9": device,
            "C9": selected,
            "D9": count,
            "G9": None,
        }
    write_originals(quartz / "orders/complete", changes)
    files = grants(author, quartz)
    accept(author, files, preview(author, files))
    head = author.run()
    return head, records.load_draft(author.app.store, head["revision"])


@pytest.mark.parametrize(
    "polarity,fitment,match",
    [
        ("低", None, "TRUE"),
        ("高", None, "FALSE"),
        ("/", None, "UNKNOWN"),
        (None, None, "UNKNOWN"),
        ("/", ("LIGHT-2", True, 1), "UNKNOWN"),
    ],
    ids=["match", "opposite", "pin-only", "empty", "fitted"],
)
def test_a_pin_only_rule_needs_no_unrelated_fitment_to_retain_choices(
    author, quartz, polarity, fitment, match
):
    head, draft = _pin_condition(author, quartz, polarity, fitment=fitment)
    triggered = match == "TRUE"
    [row] = author.rows("rule_checks")
    assert row["match"] == match and row["applied"] == triggered
    assert head["eligible"] == triggered
    assert author.selections() == expected("111111111" if triggered else "111011111")
    assert bool(draft.plan.pending_demand) == (match == "UNKNOWN")
    if match == "UNKNOWN":
        assert not draft.plan.active_derived_requirements
        assert draft.plan.search.unresolved_function_ids == (S4,)
        assert "ASSESSMENT_MISMATCH" not in {i.code for i in draft.validation.issues}
        assert row["retained"] == 8
        with pytest.raises(Fault, match="NOT_ELIGIBLE"):
            author.confirm(head)


@pytest.mark.parametrize(
    "fitment",
    [None, ("LIGHT-2", True, None), ("LIGHT-2", False, 0), ("OTHER", True, 1)],
    ids=["requires-fitment", "unknown-count", "absent", "different-device"],
)
def test_a_pin_only_rule_must_respect_any_required_or_declared_fitment(author, quartz, fitment):
    head, draft = _pin_condition(author, quartz, "/", fitment=fitment, require_vehicle=not fitment)
    assert not head["eligible"] and S4 not in author.selections()
    assert not draft.plan.pending_demand and not draft.plan.active_derived_requirements
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)


def test_a_single_logic_sheet_can_keep_explicit_versions_without_supplying_fitment(author, quartz):
    rule = HARD | {"触发证据": S5 + ":logic.window_ms=100ms", "反例": "logic.window_ms=0ms"}
    publish(author, [rule])
    write_originals(
        quartz / "orders/complete",
        {"logic": {"G8": "/"}, "switches": {"I7": "设置 pattern = flash"}},
    )
    files = grants(author, quartz)
    accept(author, files, preview(author, files))
    head = author.run()
    assert not head["eligible"] and author.selections() == expected("111011111")
    [row] = author.rows("rule_checks")
    assert row["match"] == "UNKNOWN" and not row["applied"] and row["retained"] == 8
    assert not any(s.get("field", "").startswith("vehicle.") for s in row["sources"])


def test_a_single_sheet_cannot_establish_its_own_missing_demand(author, quartz):
    owner = "F-Q-S2-08_2"
    rule = HARD | {
        "目标功能": owner,
        "触发证据": owner + ":pins.polarity=低",
        "反例": "pins.polarity=高",
    }
    publish(author, [rule])
    write_originals(quartz / "orders/complete", {"pins": {"G6": "/", "J6": "设置 pattern = wave"}})
    files = grants(author, quartz)
    accept(author, files, preview(author, files))
    head = author.run()
    draft = records.load_draft(author.app.store, head["revision"])
    assert not draft.order.issues and not head["eligible"]
    assert projection(author).schedule.outcomes["NEED.1"] == "UNKNOWN"
    assert not draft.plan.pending_demand and not draft.plan.active_derived_requirements
    assert not author.selections()


def test_missing_installation_does_not_support_the_pending_demand_proof(author, quartz):
    publish(author, [BASE, HARD])
    head, draft = bind(author, quartz, {"vehicle": {"D5": None}})
    assert projection(author).schedule.outcomes["NEED.1"] == "UNKNOWN"
    assert not head["eligible"] and not draft.plan.selections and not draft.plan.pending_demand


def test_proof_is_bound_to_the_same_order_not_a_later_contradiction(author, quartz):
    from busconfig.validation.order import validate_order

    publish(author, [BASE, HARD])
    _, missing = bind(author, quartz, {"pins": {"H8": "/"}})
    assert missing.plan.pending_demand
    head, reserved = bind(author, quartz, {"pins": {"H8": "预留"}})
    assert not head["eligible"] and not reserved.plan.pending_demand
    assert SIGNAL not in reserved.plan.selections
    assert any(i.code == "SOURCE_CONFLICT" for i in reserved.order.issues)
    knowledge = runs.inputs(author.app.store, "fixed", 10000).knowledge
    altered = validate_order(reserved.order, missing.plan, knowledge)
    assert not altered.approval_eligible
    assert {"SNAPSHOT_MISMATCH", "ASSESSMENT_MISMATCH"} <= {i.code for i in altered.issues}


@pytest.mark.parametrize("direct", [True, False])
def test_missing_role_cannot_supply_a_new_requirement(author, quartz, direct):
    publish(author, [BASE, HARD, HINT])
    if not direct:
        write_originals(quartz / "orders/complete", {"switches": {"I7": "设置 pattern = flash"}})
    files = grants(author, quartz)
    accept(author, files, preview(author, files))
    head = author.run()
    draft = records.load_draft(author.app.store, head["revision"])
    assert not head["eligible"] and projection(author).schedule.outcomes["NEED.1"] == "UNKNOWN"
    assert not draft.plan.active_derived_requirements
    if direct:
        assert author.selections() == expected("111111111")
        assert draft.plan.pending_demand.already_required
        assert not draft.plan.search.unresolved_function_ids
        assert "ASSESSMENT_MISMATCH" not in {i.code for i in draft.validation.issues}
    else:
        assert not draft.plan.selections and not draft.plan.pending_demand


def test_an_existing_demand_still_needs_a_complete_search_and_a_matching_proof(author, quartz):
    from busconfig.domain.contracts import SearchBudget
    from busconfig.pipeline import run_pipeline
    from busconfig.validation.order import validate_order

    publish(author, [BASE, HARD | {"目标功能": S5}])
    changes = {"pins": {"H8": "/"}, "switches": {"I7": f"功能 {S4} 必需\n设置 pattern = flash"}}
    head, draft = bind(author, quartz, changes)
    proof = draft.plan.pending_demand
    assert proof.already_required and proof.function_id == S5
    assert not head["eligible"] and author.selections() == expected("111111111")
    assert draft.plan.search.nodes_visited == len(draft.plan.selections) + 1
    knowledge = runs.inputs(author.app.store, "fixed", 10000).knowledge
    changed = proof.model_copy(update={"already_required": False})
    forged = draft.plan.model_copy(update={"pending_demand": changed})
    bad = validate_order(draft.order, forged, knowledge)
    assert not bad.approval_eligible and any(i.code == "ASSESSMENT_MISMATCH" for i in bad.issues)
    exhausted = run_pipeline(draft.order, knowledge, budget=SearchBudget(max_nodes=9))
    assert exhausted.plan.search.budget_exhausted and not exhausted.plan.pending_demand
    assert not exhausted.plan.selections and not exhausted.validation.approval_eligible


@pytest.mark.parametrize(
    "owner,trigger,counter,edits",
    [
        (S5, "logic.event=首次按下", "logic.event=再次按下", {"logic": {"F8": "是否提示？"}}),
        (S5, "logic.event=首次按下", "logic.event=再次按下", {"logic": {"F8": "旧版：提示"}}),
        (
            "F-Q-S2-08_2",
            "pins.direction=输出",
            "pins.direction=输入",
            {"pins": {"E6": "是否接线？"}},
        ),
        (
            "F-Q-S2-08_2",
            "pins.direction=输出",
            "pins.direction=输入",
            {"pins": {"E6": "需要接线吗"}},
        ),
    ],
)
def test_other_cells_of_an_unverified_row_cannot_activate_a_schedule_rule(
    author, quartz, owner, trigger, counter, edits
):
    entry = BASE | {
        "触发证据": f"{owner}:{trigger}",
        "反例": counter,
        "目标功能": owner,
        "例外": "无",
    }
    direct = {"触发证据": f"{owner}:derived.ENTRY.1=TRUE", "反例": counter}
    publish(author, [entry, HARD | direct, HINT | direct])
    head, draft = bind(author, quartz, edits)
    assert not head["eligible"] and not draft.plan.active_derived_requirements
    assert S4 not in author.selections()
    checks = projection(author).schedule
    assert checks.outcomes == {"ENTRY.1": "UNKNOWN", "NEED.1": "UNKNOWN", "LOOK.1": "UNKNOWN"}
    assert not checks.facts and not checks.hints
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)


def test_rule_and_device_views_agree_about_an_unresolved_trigger(author, quartz):
    trigger = BASE | {
        "触发证据": f"{S5}:logic.action=提示",
        "反例": "logic.action=报警",
        "目标功能": S5,
        "例外": "无",
    }
    publish(author, [trigger])
    text = "旧版：提示"
    head, _ = bind(author, quartz, {"logic": {"F8": text}})
    assert not head["eligible"]
    before = unchanged(author)
    [entry] = author.rows("rule_checks")
    assert entry["match"] == "UNKNOWN" and not entry["derived"]
    [field] = [s for s in entry["sources"] if s.get("field") == "logic.action"]
    [item] = [
        r
        for r in author.rows("scopes", target=S5, revision=head["revision"])
        if r["property"] == "action"
    ]
    assert field["cell"] == "F8" and field["block"] in item["support"]
    for reading in (item, field):
        assert (reading["state"], reading["raw"], reading["value"]) == ("UNRESOLVED", text, None)
    assert before == unchanged(author)


@pytest.mark.parametrize("kind", ["expired", "future", "active"])
def test_pending_demand_counts_only_hard_rules_in_force_on_the_order_date(author, quartz, kind):
    current = HARD | {"生效日期": "2026-05-01", "截止日期": "2026-05-01"}
    other = {
        "expired": HARD | {"版本": "0", "截止日期": "2026-04-30"},
        "future": HARD | {"版本": "2", "生效日期": "2026-05-02"},
        "active": HARD | {"编号": "SECOND", "截止日期": "2026-05-01"},
    }[kind]
    publish(author, [BASE, other, current])
    head, draft = bind(author, quartz, {"pins": {"H8": "/"}})
    assert not head["eligible"] and not draft.plan.active_derived_requirements
    by_id = {r["rule"]: r for r in author.rows("rule_checks")}
    assert by_id["NEED.1"]["in_scope"] and by_id["NEED.1"]["match"] == "UNKNOWN"
    extra = by_id[other["编号"] + "." + other["版本"]]
    assert extra["in_scope"] == (kind == "active")
    if kind == "active":
        assert not draft.plan.pending_demand and not author.selections()
    else:
        assert extra["match"] is None and not extra["applied"]
        assert author.selections() == expected("111011111")
        assert draft.plan.pending_demand.rule_revision_id == "NEED.1"
        author.reopen()
        assert records.load_draft(author.app.store, head["revision"]).plan == draft.plan
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)


@pytest.mark.parametrize("text", ["/", None, "未知", "无", "不适用"])
def test_a_logic_witness_must_account_for_its_native_exception(author, quartz, text):
    publish(author, [BASE, HARD, HINT])
    head, draft = bind(author, quartz, {"logic": {"I10": text}})
    known = text in ("无", "不适用")
    schedule = projection(author).schedule
    assert set(schedule.outcomes.values()) == ({"TRUE"} if known else {"UNKNOWN"})
    assert bool(schedule.facts) == bool(schedule.hints) == known
    assert bool(draft.plan.active_derived_requirements) == known
    assert head["eligible"] == known and (S4 in author.selections()) == known
    if not known:
        [check] = [r for r in author.rows("rule_checks") if r["rule"] == "NEED.1"]
        [cell] = [
            s
            for s in check["sources"]
            if s["cell"] == "I10" and s.get("field") == "logic.exception"
        ]
        assert cell["state"] == "MISSING" and cell["raw"] == (text or "")
        with pytest.raises(Fault, match="NOT_ELIGIBLE"):
            author.confirm(head)


@pytest.mark.parametrize("entry", ["总线", "/"])
def test_missing_field_on_a_disabled_channel_cannot_block_a_separate_demand(author, quartz, entry):
    _fitment_only_library(author, quartz)
    base = BASE | {
        "触发证据": SIGNAL + ":switches.message_role=事件 & switches.entry=总线",
        "反例": "switches.message_role=反馈",
        "例外": "无",
    }
    counter = {"反例": base["反例"]}
    publish(author, [base, HARD | counter, HINT | counter])
    changes = {
        "vehicle": {"G5": None, "G6": f"功能 {SIGNAL} 必需"},
        "pins": {"J8": None, "J9": None},
        "switches": {
            "I7": f"功能 {S4} 必需\n设置 pattern = flash",
            "C9": entry,
            "G9": False,
            "I9": None,
            "I10": None,
        },
        "logic": {"J10": None, "J11": None},
    }
    head, draft = bind(author, quartz, changes)
    assert not draft.order.issues
    assert set(projection(author).schedule.outcomes.values()) == {"FALSE"}
    assert not draft.plan.active_derived_requirements
    assert head["eligible"] and author.selections() == expected("111111111")


@pytest.mark.parametrize(
    "role,pos,text,expected_state",
    [
        ("pins", "E8", "不连接", "CONTRARY"),
        ("pins", "E8", "未使用", "CONTRARY"),
        ("pins", "E8", "未布线", "CONTRARY"),
        ("pins", "E8", "未接入", "CONTRARY"),
        ("pins", "E8", "请勿接线", "CONTRARY"),
        ("pins", "E8", "未 接 线", "CONTRARY"),
        ("pins", "E8", "ＮＣ", "UNCERTAIN"),
        ("pins", "E8", "ＮＣ。", "UNCERTAIN"),
        ("pins", "E8", "端子：N.C.；", "UNCERTAIN"),
        ("pins", "E8", "NC/001", "ACTIVE"),
        ("pins", "E8", "SYNC", "ACTIVE"),
        ("pins", "H8", "仅 预 留端子", "UNCERTAIN"),
        ("pins", "H8", "非 预 留，已接线", "ACTIVE"),
        ("logic", "F10", "需要提示吗．", "UNCERTAIN"),
        ("logic", "F10", "上版：提示", "UNCERTAIN"),
        ("logic", "F10", "停用提示", "CONTRARY"),
        ("pins", "E8", "并非未使用", "UNCERTAIN"),
        ("pins", "E8", "旧版无连接", "UNCERTAIN"),
        ("pins", "E8", "无人区信号", "ACTIVE"),
        ("pins", "H8", "非预留，已接线", "ACTIVE"),
        ("switches", "C9", "未连接", "CONTRARY"),
        ("switches", "C9", "未启用", "CONTRARY"),
        ("switches", "C9", "未接入时备用", "UNCERTAIN"),
        ("vehicle", "F5", "不装车", "CONTRARY"),
    ],
)
def test_physical_branch_wording_keeps_the_source_cell(tmp_path, role, pos, text, expected_state):
    from busconfig.domain.schedule_facts import ScheduleFacts
    from tests.desktop.test_native_orders import block
    from tests.desktop.test_schedule_facts import original

    order = original(tmp_path, {role: {pos: text}}, pair=True)
    source = block(order, role, pos)
    assert source.raw_text == text
    rows = ScheduleFacts(order).rows.values()
    [(row, cell)] = [
        (r, c) for r in rows for c in r.cells.values() if source.block_id in c.source_block_ids
    ]
    opposed, missing = row.concerns(for_rule=True)
    assert (cell in opposed, cell in missing) == (
        expected_state == "CONTRARY",
        expected_state == "UNCERTAIN",
    )


def _fitment_only_library(author, quartz):
    from busconfig.desktop import delivery
    from synthetic.renderers.desktop import library

    # Both devices have independent installation evidence. Only one
    # declares the feature, so a disabled sibling has no demand conflict.
    book = library()
    book.active["B1"] = "Q.2"
    for index, row in enumerate(author.rows("library", target="published"), 3):
        if row["function"] == SIGNAL:
            value = "TRUE" if row["choice"] == expected("111111111")[SIGNAL] else "FALSE"
            row["condition"] = "设置 option_selected = " + value
        for column, text in enumerate(delivery.cells(row), 1):
            book.active.cell(index, column).value = text
    path = quartz / "fitment.xlsx"
    book.save(path)
    book.close()
    author.publish_library(path)


@pytest.mark.parametrize(
    "kind,device",
    [
        ("disabled", None),
        ("reserved", None),
        ("unconnected", None),
        ("disconnected", None),
        ("not-connected", None),
        ("unused-entry", None),
        ("unclear-terminal", None),
        ("terminal-note", None),
        ("named-terminal", "ART-1"),
        ("passive", "ART-1"),
        ("active-terminal", "ART-1"),
        ("enabled", "ART-1"),
        ("active-channel", "ART-1"),
        ("active-device", "ART-2"),
    ],
)
def test_a_rule_on_another_sheet_respects_physical_availability(author, quartz, kind, device):
    _fitment_only_library(author, quartz)
    entry = BASE | {"触发证据": SIGNAL + ":pins.direction=输入", "例外": "无"}
    changes = {
        "vehicle": {"G5": None, "G6": f"功能 {SIGNAL} 必需"},
        "pins": {"J8": None, "J9": None},
        "switches": {"G9": False, "I9": None, "I10": None},
        "logic": {"J10": None, "J11": None},
    }
    terminal = {
        "reserved": {"H8": "仅预留"},
        "active-terminal": {"H8": "仅预留"},
        "unconnected": {"E8": "未接线"},
        "disconnected": {"E8": "无连接"},
        "not-connected": {"E8": "未接入"},
        "unclear-terminal": {"E8": "ＮＣ。"},
        "terminal-note": {"E8": "端子 [N.C.]"},
        "named-terminal": {"E8": "NC/001"},
        "passive": {"E8": "无源触点"},
    }
    if kind in terminal:
        entry.update(
            {
                "触发证据": SIGNAL + ":switches.message_role=事件",
                "反例": "switches.message_role=反馈",
            }
        )
        changes["pins"].update(terminal[kind])
        if kind == "active-terminal":
            changes["pins"].update({"copy": [(8, 10)], "C10": "018", "H10": "常用", "J10": None})
        changes["switches"]["G9"] = True
    elif kind == "unused-entry":
        changes["switches"].update({"C9": "仅预留", "G9": True})
    elif kind == "enabled":
        changes["switches"]["G9"] = True
    elif kind == "active-channel":
        changes["switches"].update({"copy": [(9, 11)], "F11": "03", "G11": True, "I11": None})
    elif kind == "active-device":
        changes["pins"]["D9"] = "输入"
    counter = {"反例": entry["反例"]}
    publish(author, [entry, HARD | counter, HINT | counter])
    head, draft = bind(author, quartz, changes)
    schedule = projection(author).schedule
    if kind in {"unclear-terminal", "terminal-note"}:
        assert set(schedule.outcomes.values()) == {"UNKNOWN"}
        assert (
            not schedule.facts and not schedule.hints and not draft.plan.active_derived_requirements
        )
        assert not head["eligible"] and S4 not in author.selections()
        with pytest.raises(Fault, match="NOT_ELIGIBLE"):
            author.confirm(head)
        return
    assert not draft.order.issues
    assert set(schedule.outcomes.values()) == ({"TRUE"} if device else {"FALSE"})
    assert bool(schedule.hints) == bool(draft.plan.active_derived_requirements) == bool(device)
    assert head["eligible"] == bool(device) and (S4 in author.selections()) == bool(device)
    if not device:
        [check] = [r for r in author.rows("rule_checks") if r["rule"] == "NEED.1"]
        proof = {
            "disabled": ("switches.enabled", "G9", False),
            "reserved": ("pins.multiplex", "H8", "仅预留"),
            "unconnected": ("pins.peer", "E8", "未接线"),
            "disconnected": ("pins.peer", "E8", "无连接"),
            "not-connected": ("pins.peer", "E8", "未接入"),
            "unused-entry": ("switches.entry", "C9", "仅预留"),
        }[kind]
        assert proof in [(s.get("field"), s["cell"], s.get("value")) for s in check["sources"]]
        assert not schedule.facts and author.selections() == expected("111011111")
        with pytest.raises(Fault, match="NOT_ELIGIBLE"):
            author.confirm(head)
        return
    [derived] = schedule.facts.values()
    cells = [a for a in draft.order.assertions if a.assertion_id in derived.assertion_ids]
    assert {a.value for a in cells if a.property == "Component ID"} == {device}
    assert [a.value for a in cells if a.property == "enabled"] == [True]
    if kind == "active-terminal":
        assert [a.value for a in cells if a.property == "pin"] == ["018"]
    assert author.selections() == expected("111111111")
    author.confirm(head)


def _separate_question(group):
    if group in (5, 8):
        return {"logic": {"F8" if group == 5 else "F9": "是否提示？"}}
    row = 7 if group == 7 else 8
    return {"vehicle": {f"C{row}": False, f"D{row}": 0, f"G{row}": f"功能 F-Q-S{group}-08_2 缺席"}}


def _repeat_order(author, quartz, edits):
    write_originals(quartz / "orders/complete", edits)
    files = grants(author, quartz)
    accept(author, files, preview(author, files))
    head = author.run()
    return head, records.load_draft(author.app.store, head["revision"])


@pytest.mark.parametrize("group", [5, 7, 8, 9])
def test_repeated_demand_is_inert_beside_one_unanswered_group(author, quartz, group):
    from busconfig.domain.contracts import SearchBudget
    from busconfig.pipeline import run_pipeline
    from busconfig.validation.order import validate_order

    publish(author, [BASE, HARD, HINT])
    head, draft = _repeat_order(author, quartz, _separate_question(group))
    deferred = f"F-Q-S{group}-08_2"
    choices = expected("111111111")
    missing = choices.pop(deferred)
    assert not head["eligible"] and author.selections() == choices
    proof = draft.plan.pending_demand
    assert proof.already_required and proof.function_id == S4 and proof.deferred == deferred
    assert proof.common_choices == proof.verified == choices and len(proof.refuted) == 8
    assert not any(v.startswith(f"C-Q-S{group}-") for v in proof.refuted)
    assert draft.plan.search.complete and draft.plan.search.unresolved_function_ids == (deferred,)
    assert not draft.plan.active_derived_requirements and not draft.plan.preference_optimal
    assert not draft.plan.best_plan_count
    problems = {i.code for i in draft.validation.issues}
    assert {"DEMAND_UNDETERMINED", "UNKNOWN_REQUIRED_FIELD"} <= problems
    assert "ASSESSMENT_MISMATCH" not in problems
    [check] = [r for r in author.rows("rule_checks") if r["rule"] == "NEED.1"]
    assert check["match"] == "UNKNOWN" and not check["applied"]
    assert check["deferred"] == deferred and check["retained"] == 8
    [impact] = author.rows("rule_checks", target="NEED.1")
    assert (
        impact["impact"] == "UNCHANGED"
        and not impact["eligible"]
        and not impact["without_eligible"]
    )
    assert not impact["changes"]
    author.reopen()
    assert records.load_draft(author.app.store, head["revision"]).plan == draft.plan
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)
    knowledge = runs.inputs(author.app.store, "fixed", 10000).knowledge
    for changed in (
        {"pending_demand": proof.model_copy(update={"deferred": S4})},
        {"selections": choices | {deferred: missing}},
        {"issues": ()},
    ):
        invalid = validate_order(draft.order, draft.plan.model_copy(update=changed), knowledge)
        assert not invalid.approval_eligible
        assert "ASSESSMENT_MISMATCH" in {i.code for i in invalid.issues}
    retained = tuple(i for i in draft.plan.issues if i.resolution_target != deferred)
    assert len(retained) + 1 == len(draft.plan.issues)
    stripped = draft.plan.model_copy(update={"issues": retained})
    audit = validate_order(draft.order, stripped, knowledge)
    assert "ASSESSMENT_MISMATCH" in {i.code for i in audit.issues}
    if draft.order.issues:
        stripped = draft.plan.model_copy(
            update={"issues": tuple(i for i in draft.plan.issues if i not in draft.order.issues)}
        )
        assert any(i.resolution_target == "NEED.1" for i in stripped.issues)
        audit = validate_order(draft.order, stripped, knowledge)
        assert "ASSESSMENT_MISMATCH" in {i.code for i in audit.issues}
    limited = run_pipeline(draft.order, knowledge, budget=SearchBudget(max_nodes=8))
    assert limited.plan.search.budget_exhausted
    assert not limited.plan.pending_demand and not limited.plan.selections


@pytest.mark.parametrize("group", [5, 9])
def test_repeated_demand_replays_the_earlier_reading_without_new_choices(
    author, quartz, monkeypatch, group
):
    from busconfig.desktop import review

    publish(author, [BASE, HARD, HINT])
    with monkeypatch.context() as older:
        use_first_schedule_reading(older)
        head, draft = _repeat_order(author, quartz, _separate_question(group))
        assert not head["eligible"] and not author.selections()
    author.reopen()
    _, again, _ = review.replay(author.app.store)
    assert again.plan == draft.plan and not again.plan.pending_demand
    with pytest.raises(Fault, match="SCHEDULE_REBIND_REQUIRED"):
        author.confirm(head)


@pytest.mark.parametrize(
    "edits",
    [
        {"logic": {"F8": "是否提示？\n如果触发则点亮"}},
        {"logic": {"F8": "是否提示？", "J8": f"功能 {S4} 必需"}},
        {"logic": {"F8": "是否提示？", "F9": "是否报警？"}},
        {"logic": {"F8": "是否提示？", "J8": None}},
        {"logic": {"F8": "是否提示？", "J8": f"功能 {S5} 必需\n基线 R1"}},
        {"logic": {"F8": "是否提示？", "G8": None}},
        {"logic": {"F8": "是否提示？", "H8": "不适用"}},
        {"logic": {"F8": "是否提示？", "I8": "不适用", "F9": "是否报警？"}},
        {"logic": {"F8": "是否提示？"}, "switches": {"I7": "设置 pattern = flash"}},
        {"switches": {"I7": f"功能 {S4} 缺席"}},
        {"vehicle": {"G5": None, "G6": f"功能 {SIGNAL} 缺席"}},
        _separate_question(5) | _separate_question(9),
        {"vehicle": {"C8": False, "D8": 0, "G8": None}},
        {"logic": {"F8": "旧版：提示"}},
        {"logic": {"F8": "需要提示吗"}},
        {"vehicle": {"C8": False, "D8": 0, "G8": "功能 F-Q-S9-08_2 缺席\n设置 pattern = sun"}},
    ],
)
def test_repeated_demand_cannot_hide_an_unbounded_or_cross_group_problem(author, quartz, edits):
    publish(author, [BASE, HARD, HINT])
    head, draft = _repeat_order(author, quartz, edits)
    assert not head["eligible"] and not draft.plan.pending_demand
    assert not author.selections()
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)


@pytest.mark.parametrize(
    "role,cell,prohibition,field",
    [
        ("pins", "E8", "不得接线！", "pins.peer"),
        ("logic", "F10", "禁止提示。", "logic.action"),
    ],
)
def test_one_prohibition_can_disprove_a_trigger_without_settling_its_owner(
    author, quartz, role, cell, prohibition, field
):
    publish(author, [BASE, HARD, HINT])
    head, draft = bind(author, quartz, {role: {cell: prohibition}})
    [problem] = draft.order.issues
    assert problem.code == "SOURCE_CONFLICT" and problem.resolution_target == SIGNAL
    assert not head["eligible"] and not draft.plan.active_derived_requirements
    checks = projection(author).schedule
    assert checks.outcomes == {"ENTRY.1": "FALSE", "NEED.1": "FALSE", "LOOK.1": "FALSE"}
    assert not checks.facts and not checks.hints
    assert author.selections() == expected("011011111")
    assert not draft.plan.pending_demand
    rows = author.rows("rule_checks")
    assert len(rows) == 3
    for row in rows:
        assert row["match"] == "FALSE" and not row["applied"]
        assert any(
            s.get("field") == field and s["cell"] == cell and s["value"] == prohibition
            for s in row["sources"]
        )
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)
    author.reopen()
    assert records.load_draft(author.app.store, head["revision"]).plan == draft.plan


@pytest.mark.parametrize(
    "edits",
    [
        {"pins": {"E8": "不得接线，已接线"}},
        {"pins": {"E8": "不得接线！", "H9": "/"}},
        {"pins": {"E8": "NC/017", "E9": "NC/017"}, "logic": {"F10": "禁止提示。"}},
        {"pins": {"E8": "不得接线！"}, "logic": {"I11": "/"}},
        {
            "pins": {"E8": "不得接线！", "D9": "输入"},
            "switches": {"E10": "事件"},
            "logic": {"G11": 0},
        },
        {"pins": {"E8": "不得接线！", "copy": [(8, 10)], "C10": "019", "H10": "常用"}},
    ],
    ids=("mixed", "missing", "shared-terminal", "exception", "other-device", "sibling"),
)
def test_no_refutation_from_unreliable_evidence_or_a_possible_witness(author, quartz, edits):
    publish(author, [BASE, HARD, HINT])
    head, draft = bind(author, quartz, edits)
    assert not head["eligible"] and not draft.plan.active_derived_requirements
    assert any(i.code == "SOURCE_CONFLICT" for i in draft.order.issues)
    checks = projection(author).schedule
    assert set(checks.outcomes.values()) == {"UNKNOWN"}
    assert not checks.facts and not checks.hints
    assert not author.selections() and not draft.plan.pending_demand
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)


@pytest.mark.parametrize(
    "pin_term,changes,outcome",
    [
        ("", {}, "FALSE"),
        (" & pins.polarity=高", {}, "FALSE"),
        ("", {"pins": {"copy": [(8, 10)], "C10": "019", "H10": "常用"}}, "UNKNOWN"),
        (
            " & pins.polarity=高",
            {"pins": {"copy": [(8, 10)], "C10": "019", "H10": "常用", "G10": "低"}},
            "FALSE",
        ),
        ("", {"switches": {"E10": "事件"}, "logic": {"G11": 0}}, "UNKNOWN"),
        ("", {"logic": {"I11": "/"}}, "UNKNOWN"),
    ],
    ids=("implicit", "explicit", "other-pin", "wrong-polarity", "other-device", "open-exception"),
)
def test_disputed_switch_trigger_still_needs_an_available_pin(
    author, quartz, pin_term, changes, outcome
):
    example = {"反例": "switches.message_role=反馈", "例外": "无"}
    condition = f"{SIGNAL}:switches.message_role=事件 & switches.enabled=TRUE & logic.window_ms=0ms"
    entry = BASE | example | {"触发证据": condition + pin_term}
    publish(author, [entry, HARD | example, HINT | example])
    pins = {"E8": "不得接线！", **changes.get("pins", {})}
    head, draft = bind(author, quartz, changes | {"pins": pins})
    assert not head["eligible"] and not draft.plan.pending_demand
    checks = projection(author).schedule
    assert checks.outcomes == dict.fromkeys(("ENTRY.1", "NEED.1", "LOOK.1"), outcome)
    assert not checks.facts and not checks.hints
    choices = expected("011011111") if outcome == "FALSE" else {}
    assert author.selections() == choices
    if outcome == "FALSE":
        rows = author.rows("rule_checks")
        assert len(rows) == 3
        for row in rows:
            assert any(
                s.get("field") == "pins.peer" and s["cell"] == "E8" and s["value"] == pins["E8"]
                for s in row["sources"]
            )
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)
    author.reopen()
    assert author.selections() == choices


def test_historical_schedule_keeps_its_disputed_trigger_unknown(author, quartz, monkeypatch):
    from busconfig.desktop import review

    publish(author, [BASE, HARD, HINT])
    with monkeypatch.context() as older:
        use_first_schedule_reading(older)
        head, draft = bind(author, quartz, {"logic": {"F10": "禁止提示"}})
        assert not head["eligible"] and not author.selections()
        assert set(projection(author).schedule.outcomes.values()) == {"UNKNOWN"}
    author.reopen()
    _, replayed, _ = review.replay(author.app.store)
    assert replayed.plan == draft.plan


@pytest.mark.parametrize(
    "role,cell,text",
    [
        ("pins", "E8", "不必接线"),
        ("pins", "E8", "无需接入"),
        ("pins", "E8", "不用接线"),
        ("logic", "F10", "无须提示"),
        ("logic", "F10", "禁止重复"),
    ],
)
def test_optional_actions_and_repetition_do_not_disprove_the_entry(
    author, quartz, role, cell, text
):
    publish(author, [BASE, HARD])
    head, draft = bind(author, quartz, {role: {cell: text}})
    assert not head["eligible"] and not draft.plan.active_derived_requirements
    assert set(projection(author).schedule.outcomes.values()) == {"UNKNOWN"}
    assert not author.selections() and not draft.plan.pending_demand


@pytest.mark.parametrize("effect", ["禁止", "依赖", "互斥"])
def test_disputed_trigger_cannot_release_a_revision_constraint(author, quartz, effect):
    signal, parent = "F-Q-S2-08_2", "F-Q-S3-08_2"
    choices = expected("111111111")
    restriction = HARD | {
        "编号": "CHECK",
        "作用": effect,
        "目标功能": signal,
        "目标版本": choices[signal],
        "前提版本": choices[parent] if effect != "禁止" else None,
    }
    publish(author, [BASE, HARD, restriction])
    head, draft = bind(author, quartz, {"pins": {"E8": "不得接线！"}})
    assert not head["eligible"] and not draft.plan.active_derived_requirements
    assert not author.selections() and not draft.plan.pending_demand
    assert projection(author).schedule.outcomes == {
        "ENTRY.1": "UNKNOWN",
        "NEED.1": "UNKNOWN",
        "CHECK.1": "UNKNOWN",
    }
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)


@pytest.mark.parametrize("event", ["首次按下", "再次按下"])
def test_reviewed_rule_sources_follow_the_answer_on_the_selected_revision(author, quartz, event):
    from busconfig.retrieval.evidence import OrderIndex

    c = author
    publish_conditions(c, quartz, {S5: ("action", "ALERT")})
    publish(c, [PRESS_ENTRY])
    exception = event + "禁止ALERT"
    head, _ = _repeat_order(c, quartz, {"logic": {"F8": None, "I8": exception}})

    def sources(revision):
        [rule] = c.rows("rule_checks", revision=revision)
        return rule["match"], {s["cell"]: s for s in rule["sources"]}

    original = sources(head["revision"])
    assert original[1]["F8"]["state"] == "MISSING"
    assert original[1]["I8"]["state"] == "UNRESOLVED"
    [fact] = [t for t in c.rows("targets", target=S5) if t["property"] == "action"]
    edited = c.edit(
        dict(action="clarify", target=fact["fact_id"], value="ALERT", reason="核实动作")
    )
    c.reopen()
    before = unchanged(c)
    match, cells = sources(edited["revision"])
    assert sources(head["revision"]) == original
    assert unchanged(c) == before
    draft = records.load_draft(c.app.store, edited["revision"])
    excerpts = OrderIndex(draft.order).evidence_for(S5)[2]
    [reading] = [e for e in excerpts if e.clause.raw_text == exception]
    if event == "首次按下":
        assert reading.role == "CONTRARY"
        assert match != "TRUE" and not edited["eligible"]
        assert cells["I8"]["state"] == "KNOWN" and cells["I8"]["value"] == exception
    else:
        assert reading.role == "SUPPORT"
        assert match == "TRUE" and edited["eligible"]
    assert cells["F8"]["reviewed"] and cells["F8"]["state"] == "KNOWN"
    assert cells["F8"]["field"] == "logic.action" and cells["F8"]["value"] == "ALERT"


@pytest.mark.parametrize(
    "pins,outcome",
    [
        ({"H8": "维护"}, "EXCEPTED"),
        ({"H10": "维护"}, "EXCEPTED"),
        ({"H10": "常用"}, "UNKNOWN"),
        ({"H8": "维护", "H9": "/"}, "UNKNOWN"),
    ],
    ids=("excepted-pin", "excepted-sibling", "available-sibling", "missing-operand"),
)
def test_disputed_trigger_checks_every_pin_and_exception(author, quartz, pins, outcome):
    changes = {"E8": "不得接线！", **pins}
    if "H10" in pins:
        changes.update(copy=[(8, 10)], C10="019")
    publish(author, [BASE, HARD, HINT])
    head, draft = bind(author, quartz, {"pins": changes})
    _check_disputed_outcome(author, head, draft, outcome, "pins.peer", "E8")


@pytest.mark.parametrize(
    "action,exception,outcome",
    [
        ("禁止提示。", False, "FALSE"),
        ("禁止闪烁。", False, "UNKNOWN"),
        ("禁止提示。", True, "UNKNOWN"),
    ],
    ids=("same-action", "other-action", "exception-operand"),
)
def test_a_direct_ban_can_refute_only_the_exact_action_being_tested(
    author, quartz, action, exception, outcome
):
    if exception:
        entry = BASE | {"例外": "logic.action=闪烁"}
    else:
        entry = BASE | {"触发证据": BASE["触发证据"] + " & logic.action=提示"}
    publish(author, [entry, HARD, HINT])
    head, draft = bind(author, quartz, {"logic": {"F10": action}})
    _check_disputed_outcome(author, head, draft, outcome, "logic.action", "F10")


def _check_disputed_outcome(author, head, draft, outcome, field, cell):
    [conflict] = draft.order.issues
    assert conflict.code == "SOURCE_CONFLICT" and conflict.resolution_target == SIGNAL
    assert not head["eligible"] and not draft.plan.active_derived_requirements
    checks = projection(author).schedule
    assert not checks.facts and not checks.hints
    assert checks.outcomes == {"ENTRY.1": outcome, "NEED.1": outcome, "LOOK.1": outcome}
    assert not draft.plan.pending_demand
    assert author.selections() == ({} if outcome == "UNKNOWN" else expected("011011111"))
    rows = author.rows("rule_checks")
    assert len(rows) == 3
    for row in rows:
        assert row["match"] == outcome and not row["applied"]
        assert any(s.get("field") == field and s["cell"] == cell for s in row["sources"])
        if outcome == "EXCEPTED":
            assert any(
                s.get("field") == "pins.multiplex" and s["value"] == "维护" for s in row["sources"]
            )
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)
    author.reopen()
    assert records.load_draft(author.app.store, head["revision"]).plan == draft.plan


@pytest.mark.parametrize(
    "exception,state",
    [
        ("不适用", "NOT_APPLICABLE"),
        ("NOT_APPLICABLE", "NOT_APPLICABLE"),
        ("无", "KNOWN"),
        ("/", "MISSING"),
        (None, "MISSING"),
        ("未知", "MISSING"),
    ],
)
def test_question_preserves_the_explicit_exception_state(author, quartz, exception, state):
    from tests.desktop.test_native_orders import block

    publish(author, [BASE, HARD, HINT])
    head, draft = _repeat_order(author, quartz, {"logic": {"F8": "是否提示？", "I8": exception}})
    source = block(draft.order, "logic", "I8")
    [cell] = [a for a in draft.order.assertions if source.block_id in a.source_block_ids]
    assert cell.raw_text == (exception or "") and cell.value_state == state
    assert cell.value == (exception if state == "KNOWN" else None)
    assert not head["eligible"] and not draft.plan.active_derived_requirements
    if state == "MISSING":
        assert not author.selections() and not draft.plan.pending_demand
    else:
        assert author.selections() == expected("111101111")
        assert draft.plan.pending_demand.deferred == S5
        assert draft.plan.search.unresolved_function_ids == (S5,)
        assert not draft.plan.preference_optimal
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        author.confirm(head)
    author.reopen()
    assert records.load_draft(author.app.store, head["revision"]).plan == draft.plan


@pytest.mark.parametrize("other", ["常用", "维护"])
def test_rule_summary_keeps_the_matching_exception_among_many_pins(author, quartz, other):
    # Extra outputs on the second device mention multiplexing but cannot
    # explain why the input on the first device fell under maintenance.
    copies = range(10, 20)
    pins = {
        "E8": "不得接线",
        "H8": "维护",
        "copy": [(9, n) for n in copies],
        **{f"C{n}": f"{n + 60:03}" for n in copies},
        **{f"H{n}": other for n in copies},
    }
    publish(author, [BASE, HARD, HINT])
    head, draft = bind(author, quartz, {"pins": pins})
    before = unchanged(author)
    rows = author.rows("rule_checks")
    assert {r["rule"] for r in rows} == {"ENTRY.1", "NEED.1", "LOOK.1"}
    for row in rows:
        assert row["match"] == "EXCEPTED" and not row["applied"]
        assert row["source_count"] > len(row["sources"]) == 8
        cells = [(s["cell"], s.get("value")) for s in row["sources"]]
        assert cells[:2] == [("E8", "不得接线"), ("H8", "维护")]
        assert [s["cell"] for s in row["sources"] if s.get("matched_exception")] == ["H8"]
    assert unchanged(author) == before
    _check_disputed_outcome(author, head, draft, "EXCEPTED", "pins.peer", "E8")
