"""A retrieved rule, a live obligation and a causal selection change are distinct."""

import pytest

from busconfig.desktop import rule_trace
from busconfig.desktop.boundary import Fault
from synthetic.renderers.quartz import SCHEDULES
from tests.desktop.test_native_workstation import unchanged
from tests.desktop.test_schedule_facts import bound_original as bound_original

RULE = "CALL-AIR.1"
S4 = "F-Q-S4-08_2"
S6 = "F-Q-S6-08_2"
ONLY_SETTING = {"switches": {"I7": "设置 pattern = flash"}}


@pytest.mark.parametrize(
    "changes,engaged,impact",
    [
        ({}, True, "UNCHANGED"),
        (ONLY_SETTING, True, "CHANGED"),
        ({role: {"F2": "2025-12-31"} for role in SCHEDULES}, False, "UNCHANGED"),
    ],
    ids=("redundant", "only-setting", "not-yet-effective"),
)
def test_only_matched_reruns_establish_a_change(
    bound_original, changes, engaged, impact, monkeypatch
):
    client = bound_original(changes)
    head = client.run()
    before = unchanged(client)
    replay = rule_trace.run_pipeline
    calls = []

    def observe(order, knowledge, **kwargs):
        calls.append(knowledge)
        assert order.context.schedule and knowledge.rules is None
        assert not knowledge.experience and knowledge.library == head["library"]
        return replay(order, knowledge, **kwargs)

    monkeypatch.setattr(rule_trace, "run_pipeline", observe)
    [rule] = client.rows("rule_checks")
    assert rule["retrieved"] == [S4, S6] and rule["rule"] == RULE
    assert rule["in_scope"] is engaged and rule["applied"] is engaged
    assert rule["condition"] == ("TRUE" if engaged else None)
    assert bool(rule["evidence"]) is engaged
    assert rule["evidence_count"] >= len(rule["evidence"])
    assert len(rule["sources"]) == min(8, rule["source_count"])
    assert rule["impact"] == "UNMEASURED" and not calls
    [check] = client.rows("rule_checks", target=RULE)
    assert check["impact"] == impact
    assert check["eligible"] and len(calls) == 1
    if impact == "CHANGED":
        [delta] = check["changes"]
        assert check["changed"] == 1 and delta["function"] == S4 and delta["target"]
        assert delta["with"]["choice"] == "C-Q-S4-08_2_01.1"
        assert delta["without"]["choice"] is None and not check["without_eligible"]
    else:
        assert check["changes"] == [] and check["without_eligible"]
    assert before == unchanged(client)


def test_a_rejected_branch_is_not_an_applied_dependency(bound_original):
    client = bound_original({"switches": {"I7": f"功能 {S4} 必需\n设置 pattern = still"}})
    assert not client.run()["eligible"] and not client.selections()
    [row] = client.rows("rule_checks")
    assert row["in_scope"] and row["parent"] and not row["applied"]
    [check] = client.rows("rule_checks", target=RULE)
    assert check["impact"] == "CHANGED" and check["without_eligible"]
    assert "DEPENDENCY_CONFLICT" in check["rejected"]
    assert [d["function"] for d in check["changes"] if d["target"]] == [S4]
    assert check["changed"] == 9


def test_skip_exhausted_input_and_reject_unbounded_batches(bound_original, monkeypatch):
    client = bound_original(ONLY_SETTING)
    assert client.run(max_nodes=9)["exhausted"]
    monkeypatch.setattr(
        rule_trace, "run_pipeline", lambda *a, **kw: pytest.fail("unexpected replay")
    )
    before = unchanged(client)
    [check] = client.rows("rule_checks", target=RULE)
    assert check["impact"] == "UNVERIFIED" and check["reason"] == "LIMIT"
    assert "changed" not in check and check["side"] == "ORIGINAL"
    with pytest.raises(Fault, match="BATCH_LIMIT"):
        client.send("read", queries=[{"resource": "rule_checks", "target": RULE}] * 2)
    with pytest.raises(Fault, match="UNKNOWN_RULE"):
        client.rows("rule_checks", target="OTHER.1")
    assert unchanged(client) == before


def test_skip_a_control_that_alone_hits_the_same_budget(bound_original):
    client = bound_original({"switches": {"I7": f"功能 {S4} 必需\n设置 pattern = still"}})
    assert not client.run(max_nodes=9)["exhausted"]
    before = unchanged(client)
    [check] = client.rows("rule_checks", target=RULE)
    assert check["impact"] == "UNVERIFIED" and check["side"] == "WITHOUT"
    assert check["reason"] == "LIMIT" and "changed" not in check
    assert unchanged(client) == before


def test_never_replay_a_manual_edit_as_if_it_were_the_initial_plan(bound):
    bound.run()
    edit = bound.edit(dict(action="clear", target="F-TRIM", reason="待核"))
    [check] = bound.rows("rule_checks", revision=edit["revision"], target="CALL-GLOW.1")
    assert check["impact"] == "UNVERIFIED" and check["reason"] == "REVIEWED"
    assert "changes" not in check


def test_history_uses_its_own_release_after_switch_and_reopen(bound_original, prism):
    client = bound_original(ONLY_SETTING)
    revision = client.run()["revision"]
    client.publish_library(prism / "library.xlsx")
    client.publish_experience(client.import_experience(prism)["draft"])
    client.bind(prism, "alternative")
    client.run()
    client.reopen()
    before = unchanged(client)
    [live] = client.rows("rule_checks")
    assert live["rule"] == "CALL-GLOW.1" and live["in_scope"] and not live["applied"]
    [prior] = client.rows("rule_checks", revision=revision)
    assert prior["rule"] == RULE and prior["applied"]
    [proof] = client.rows("rule_checks", revision=revision, target=RULE)
    assert proof["revision"] == revision and proof["changed"] == 1
    assert before == unchanged(client)


@pytest.mark.parametrize("change", ["failed", "stage", "receipt", "event", "request"])
def test_historical_rule_check_requires_the_completed_run(bound, change):
    from busconfig.desktop.schema import transaction

    head = bound.run()
    store = bound.app.store
    key = "finish:" + head["run"]
    with transaction(store.db):
        if change == "failed":
            store.db.execute("UPDATE runs SET status='failed' WHERE id=?", (head["run"],))
        elif change == "stage":
            store.db.execute("UPDATE runs SET stage='saving' WHERE id=?", (head["run"],))
        elif change == "receipt":
            store.db.execute("UPDATE commands SET result='{}' WHERE key=?", (key,))
        elif change == "request":
            store.db.execute("UPDATE commands SET request='other' WHERE key=?", (key,))
        else:
            store.db.execute("UPDATE events SET result='other' WHERE key=?", (key,))
    before = unchanged(bound)
    for query in ({}, {"target": "CALL-GLOW.1"}):
        with pytest.raises(Fault, match="INVALID_RUN"):
            bound.rows("rule_checks", **query)
    assert before == unchanged(bound)


def test_an_exception_cannot_suppress_an_unevaluated_dependency(library_client, prism):
    client = library_client
    client.import_experience(prism)
    [parent] = client.rows("experience")
    opposite = parent | {
        "编号": "OTHER",
        "作用": "互斥",
        "例外": "CALL-GLOW.1",
        "触发证据": "F-TRIM.trim = birch",
        "反例": "F-TRIM.trim = jade",
    }
    client.publish_experience(client.edit_experience([parent, opposite])["draft"])
    client.bind(prism, "alternative")
    client.run()
    first, second = client.rows("rule_checks")
    assert first["condition"] is None and first["excepted_by"] == []
    assert second["applied"] and second["parent"] == parent["前提版本"]
    assert second["version"] == parent["目标版本"]
    [out] = client.rows("rule_checks", target="CALL-GLOW.1")
    assert (out["impact"], out["reason"]) == ("UNVERIFIED", "REFERENCED")


@pytest.mark.parametrize("expiry", ["2026-03-01", None])
def test_inactive_exception_cannot_take_credit_for_changed_rejection_text(bound_original, expiry):
    changes = {"switches": {"I7": f"功能 {S4} 缺席"}}
    client = bound_original(changes)
    [original] = client.rows("experience")
    expired = original | {
        "编号": "EX",
        "作用": "互斥",
        "例外": RULE,
        "触发证据": "F-Q-S5-08_2.pattern = steady",
        "反例": "F-Q-S5-08_2.pattern = pulse",
        "截止日期": expiry,
    }
    client.publish_experience(client.edit_experience([original, expired])["draft"])
    bound_original(changes)
    assert not client.run()["eligible"] and not client.selections()
    [check] = client.rows("rule_checks", target="EX.1")
    assert check["impact"] == "UNCHANGED" and not check["changed"]
    assert check["diagnostics_only"] == 8 and check["rejected"] is None


@pytest.mark.parametrize(
    "change",
    [
        {"parser": "older"},
        {"policy": "broad", "row_limit": 1},
        {"validator": "stale"},
        {"order": "OTHER"},
        {"run": "unrelated"},
        {"budget": {"max_nodes": 1}},
        {"receipt": True},
    ],
    ids=("parser", "policy", "validator", "order", "run", "budget", "publication"),
)
def test_impact_rejects_a_replaced_manifest_or_receipt(bound, change):
    from busconfig.desktop.schema import transaction

    c = bound
    head = c.run()
    store = c.app.store
    expected = "RUN_INPUTS_CHANGED"
    with transaction(store.db):
        if "receipt" in change:
            [receipt] = c.rows("experience", target="receipt")
            forged = store.load(receipt["receipt"]) | {"cases": [], "compiler": "wrong"}
            store.db.execute(
                "UPDATE drafts SET tested=? WHERE digest=?",
                (store.save(forged), receipt["draft"]),
            )
            expected = "TEST_EXPERIENCE_FIRST"
        else:
            forged = store.load(head["manifest"]) | change
            store.db.execute(
                "UPDATE runs SET manifest=? WHERE id=?", (store.save(forged), head["run"])
            )
    before = unchanged(c)
    for query in ({}, {"target": "CALL-GLOW.1"}):
        with pytest.raises(Fault, match=expected):
            c.rows("rule_checks", **query)
    assert before == unchanged(c)


def test_a_true_dependency_waits_for_its_unresolved_named_exception(bound_original):
    from busconfig.desktop import runs
    from busconfig.validation.constraints import RuleContext

    changes = ONLY_SETTING | {"logic": {"J8": "功能 F-Q-S5-08_2 必需"}}
    c = bound_original(changes)
    [first] = c.rows("experience")
    exception = first | {
        "编号": "EX",
        "作用": "互斥",
        "例外": RULE,
        "触发证据": "F-Q-S5-08_2.pattern = pulse",
        "反例": "F-Q-S5-08_2.pattern = steady",
        "生效日期": "2026-04-01",
        "截止日期": "2026-05-31",
    }
    c.publish_experience(c.edit_experience([first, exception])["draft"])
    bound_original(changes)
    ctx = runs.inputs(c.app.store, "fixed", 10000)
    result = RuleContext(ctx.order, ctx.knowledge).evaluate({S6: first["前提版本"]})
    assert {r.rule_revision_id: r.outcome for r in result.outcomes} == {
        RULE: "TRUE",
        "EX.1": "UNKNOWN",
    }
    assert not result.effects and not result.derived_requirements
    assert not result.excepted_rule_revision_ids
    assert any(
        i.code == "UNKNOWN_REQUIRED_FIELD" and i.resolution_target == "EX.1" for i in result.issues
    )
    assert not c.run()["eligible"]


def test_the_positive_case_must_be_possible_for_its_pinned_parent(bound_original):
    c = bound_original({})
    [original] = c.rows("experience")
    impossible = original | {"触发证据": original["反例"], "反例": original["触发证据"]}
    # A rejected edit can roll back SQLite writes. Check the visible draft,
    # release, event history and stored rows after reopening the project.
    before = c.state, c.rows("events"), c.rows("experience")
    with pytest.raises(Fault, match="INCOMPATIBLE_PARENT_H3"):
        c.edit_experience([impossible])
    c.reopen()
    assert (c.state, c.rows("events"), c.rows("experience")) == before


@pytest.mark.parametrize("changed", ["order", "budget", "revision", "knowledge"])
def test_reject_valid_control_for_different_inputs(bound, prism, changed, monkeypatch):
    from busconfig.desktop import runs

    old = bound.run()["revision"]
    original = runs.inputs(bound.app.store, "fixed", 10000)
    bound.bind(prism, "alternative")
    alternative = runs.inputs(bound.app.store, "fixed", 10000)
    replay = rule_trace.run_pipeline

    def switch(order, knowledge, **params):
        if changed == "order":
            order = alternative.order
        elif changed == "budget":
            params["budget"] = params["budget"].model_copy(update={"max_nodes": 100})
        elif changed == "revision":
            params["decision_revision_id"] = "r0_other"
        else:
            knowledge = original.knowledge
        return replay(order, knowledge, **params)

    monkeypatch.setattr(rule_trace, "run_pipeline", switch)
    before = unchanged(bound)
    with pytest.raises(Fault, match="REPLAY_MISMATCH"):
        bound.rows("rule_checks", revision=old, target="CALL-GLOW.1")
    assert before == unchanged(bound)


@pytest.mark.parametrize("reason", ["INCOMPLETE", "AMBIGUOUS"])
def test_independent_validation_can_void_the_control(bound, monkeypatch, reason):
    from busconfig.desktop import records
    from busconfig.validation import order as validator

    head = bound.run()
    prior = records.load_draft(bound.app.store, head["revision"]).preparation
    before = unchanged(bound)
    replay = validator.replay_preparation
    challenge = validator._challenge

    def substitute(order, knowledge, plan):
        if reason == "INCOMPLETE" and knowledge.rules is None:
            return prior
        return replay(order, knowledge, plan)

    def dispute(problem, preparation, *args):
        if reason == "AMBIGUOUS" and preparation.knowledge_hash != prior.knowledge_hash:
            return validator.issue("AMBIGUOUS_CHOICE", problem.scope, "selection", (), "Tied")
        return challenge(problem, preparation, *args)

    monkeypatch.setattr(validator, "replay_preparation", substitute)
    monkeypatch.setattr(validator, "_challenge", dispute)
    [check] = bound.rows("rule_checks", target="CALL-GLOW.1")
    assert check["impact"] == "UNVERIFIED" and check["reason"] == reason
    assert check["side"] == "WITHOUT" and "changed" not in check
    assert before == unchanged(bound)
