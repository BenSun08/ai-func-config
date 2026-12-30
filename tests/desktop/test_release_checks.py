"""A tested workbook can be compared with historical orders without publishing it."""

import pytest

from busconfig.desktop import rule_trace
from busconfig.desktop.boundary import Fault
from busconfig.domain.serialization import canonical_hash
from synthetic.renderers.quartz import render
from tests.desktop.test_native_workstation import (
    accept,
    expected,
    grants,
    preview,
    unchanged,
)
from tests.desktop.test_native_workstation import (
    author as author,
)
from tests.desktop.test_native_workstation import (
    quartz as quartz,
)
from tests.desktop.test_schedule_facts import bound_original as bound_original
from tests.desktop.test_scoped_experience import BASE, HARD, HINT, S4, bind


def candidate(client, rules):
    key = client.edit_experience(rules)["draft"]
    assert client.mutate("experience.test", draft=key)["passed"]
    return key


def standard(client, folder):
    files = grants(client, folder)
    accept(client, files, preview(client, files))
    return client.run()


def test_historical_replay_exposes_a_missing_ban_condition_before_release(
    author, quartz, monkeypatch
):
    c = author
    head = standard(c, quartz)
    assert head["eligible"] and head["selected"] == 9
    confirmation = c.confirm(head)
    previous = c.state["experience"]
    ban = HARD | {"作用": "禁止", "目标版本": expected("111111111")[S4]}
    key = candidate(c, [BASE, ban, HINT])
    before = unchanged(c)
    replay = rule_trace.run_pipeline
    observed = []
    [manifest] = c.rows("trace", target="manifest")

    def check(order, knowledge, **options):
        assert options["input_generation"] == head["generation"]
        assert options["decision_revision_id"] == head["revision"]
        assert options["budget"].model_dump(mode="json") == manifest["budget"]
        assert knowledge.library == head["library"] and knowledge.experience == key
        observed.append(knowledge.experience)
        return replay(order, knowledge, **options)

    with monkeypatch.context() as guard:
        guard.setattr(rule_trace, "run_pipeline", check)
        [result] = c.rows("release_checks", target=key)
    assert observed == [key] and result["draft"] == key
    assert result["impact"] == "CHANGED" and result["previous"] == previous
    assert result["revision"] == head["revision"] and result["manifest"] == head["manifest"]
    assert result["eligible"] and not result["draft_eligible"] and result["lost_eligibility"]
    assert result["as_of"] == "2026-05-01" and result["in_scope_count"] == result["rule_count"] == 3
    assert result["changed"] == result["lost"] == result["selected"] == 9
    assert result["gained"] == result["draft_selected"] == 0
    assert result["missing_count"] == 1 and result["missing"] == ["NEED.1"]
    assert all(r["original"]["choice"] and not r["draft"]["choice"] for r in result["changes"])
    assert before == unchanged(c) and c.state["confirmed"] == confirmation["receipt"]
    assert all(r["digest"] != key for r in c.rows("experience", target="releases"))
    c.reopen()
    before = unchanged(c)
    assert c.rows("release_checks", target=key, revision=head["revision"]) == [result]
    assert before == unchanged(c)
    safer = candidate(c, [BASE, HINT])
    [control] = c.rows("release_checks", target=safer)
    assert control["impact"] == "UNCHANGED" and control["draft_selected"] == 9
    assert control["draft_eligible"] and not control["missing"]


def test_small_frames_can_recover_a_publication_even_when_the_full_preview_does_not_fit(
    author, quartz
):
    from busconfig.desktop.boundary import milliseconds
    from busconfig.desktop.commands import Response
    from busconfig.desktop.protocol import Session
    from busconfig.domain.serialization import canonical_json

    initial = standard(author, quartz)
    ban = HARD | {"作用": "禁止", "目标版本": expected("111111111")[S4]}
    key = candidate(author, [BASE, ban, HINT])
    query = {"resource": "release_checks", "target": key}
    params = author.expected(draft=key, baseline=initial["revision"])
    small = Session(author.app, grants=author.grants)

    def request(op, **values):
        ident = "r" * 80
        data = {
            "v": 1,
            "id": ident,
            "expires": milliseconds() + 120_000,
            "body": {"op": op, **values},
        }
        reply = small.reply(canonical_json(data))
        assert len(reply) <= 1024
        result = Response.model_validate_json(reply)
        assert result.id == ident
        return result

    assert request("hello", frame=1024, batch=1).result["frame"] == 1024
    before = unchanged(author)
    assert request("read", queries=[query]).error == "RESPONSE_LIMIT"
    [previewed] = author.rows("release_checks", target=key)
    assert before == unchanged(author)
    response = request("experience.publish", **params)
    assert not response.error
    audit = response.result["regression"]
    assert audit["digest"] == canonical_hash(previewed)
    assert audit["lost"] == 9 and audit["lost_eligibility"]
    author.reopen()
    saved = request("read", queries=[{"resource": "command", "target": params["key"]}])
    assert not saved.error
    [record] = saved.result["pages"][0]["rows"]
    assert record["stage"] == "committed" and record["result"] == response.result
    after = unchanged(author)
    assert request("experience.publish", **params).result == response.result
    assert after == unchanged(author)


def test_select_an_earlier_r0_instead_of_the_latest_without_mixing_the_orders(author, quartz):
    c = author
    earlier = standard(c, quartz)
    latest, _ = bind(c, quartz)
    assert earlier["revision"] != latest["revision"]
    key = candidate(c, [BASE, HARD, HINT])
    before = unchanged(c)
    [automatic] = c.rows("release_checks", target=key)
    [explicit] = c.rows("release_checks", target=key, revision=earlier["revision"])
    assert automatic["revision"] == latest["revision"] and automatic["draft_selected"] == 9
    assert not automatic["missing"] and not automatic["lost_eligibility"]
    assert explicit["missing"] == ["NEED.1"] and explicit["lost_eligibility"]
    assert explicit["selected"] == explicit["draft_selected"] == 9
    assert explicit["lost"] == explicit["changed"] == 0 and explicit["impact"] == "UNCHANGED"
    assert before == unchanged(c)
    # Check the simulation against normal publication and a fresh run on
    # the same source bytes. Eligibility alone can change.
    revisions = c.rows("revisions")
    params = c.expected(draft=key, baseline=earlier["revision"])
    receipt = c.send("experience.publish", **params)
    audit = receipt["regression"]
    assert audit["digest"] == canonical_hash(explicit)
    assert audit["revision"] == earlier["revision"] and not audit["lost"]
    assert audit["lost_eligibility"] and not audit["draft_eligible"]
    assert "changes" not in audit and "missing" not in audit
    c.reopen()
    [saved] = c.rows("command", target=params["key"])
    assert saved["result"] == receipt
    assert c.send("experience.publish", **params) == receipt
    assert c.rows("revisions") == revisions
    actual = standard(c, render(quartz.parent / "untouched", reviewed=True))
    [before_run] = c.rows("trace", target="manifest", revision=earlier["revision"])
    [after_run] = c.rows("trace", target="manifest", revision=actual["revision"])
    assert before_run["sources"] == after_run["sources"]
    assert (actual["selected"], actual["eligible"]) == (
        explicit["draft_selected"],
        explicit["draft_eligible"],
    )


def test_history_can_show_a_gain_without_claiming_correctness(author, quartz):
    c = author
    c.publish_experience(c.edit_experience([BASE, HINT])["draft"])
    earlier, _ = bind(c, quartz)
    assert not earlier["eligible"] and earlier["selected"] == 8
    key = candidate(c, [BASE, HARD, HINT])
    [result] = c.rows("release_checks", target=key)
    assert result["gained"] == result["changed"] == 1 and result["lost"] == 0
    assert result["changes"][0]["function"] == S4 and result["draft_eligible"]
    assert "accuracy" not in result and "score" not in result


def test_comparison_is_limited_to_one_verified_current_draft_and_its_library(author, prism, quartz):
    c = author
    key = c.edit_experience([BASE, HINT])["draft"]
    with pytest.raises(Fault, match="TEST_EXPERIENCE_FIRST"):
        c.rows("release_checks", target=key)
    assert c.mutate("experience.test", draft=key)["passed"]
    [none] = c.rows("release_checks", target=key)
    assert none["impact"] == "UNVERIFIED" and none["reason"] == "NO_HISTORY"
    with pytest.raises(Fault, match="BATCH_LIMIT"):
        c.send("read", queries=[{"resource": "release_checks", "target": key}] * 2)
    with pytest.raises(Fault, match="INVALID_REQUEST"):
        c.rows("release_checks", target=key, cursor=1)
    with pytest.raises(Fault, match="INVALID_REQUEST"):
        c.rows("release_checks")
    head = standard(c, quartz)
    c.publish_library(prism / "library.xlsx")
    draft = c.import_experience(prism)["draft"]
    assert c.mutate("experience.test", draft=draft)["passed"]
    with pytest.raises(Fault, match="STALE_DRAFT"):
        c.rows("release_checks", target=key)
    with pytest.raises(Fault, match="WRONG_LIBRARY"):
        c.rows("release_checks", target=draft, revision=head["revision"])
    assert c.rows("release_checks", target=draft)[0]["reason"] == "NO_HISTORY"
    with pytest.raises(Fault, match="WRONG_LIBRARY"):
        c.mutate("experience.publish", draft=draft, baseline=head["revision"])
    receipt = c.mutate("experience.publish", draft=draft)
    assert receipt["regression"]["reason"] == "NO_HISTORY"
    assert receipt["regression"]["impact"] == "UNVERIFIED"


@pytest.mark.parametrize("side", ("ORIGINAL", "DRAFT"))
def test_budget_exhaustion_never_counts_as_a_measured_regression(bound_original, side):
    changes = (
        {} if side == "ORIGINAL" else {"switches": {"I7": f"功能 {S4} 必需\n设置 pattern = still"}}
    )
    c = bound_original(changes)
    head = c.run(max_nodes=9)
    assert head["exhausted"] == (side == "ORIGINAL")
    key = candidate(c, [BASE, HINT])
    before = unchanged(c)
    [check] = c.rows("release_checks", target=key)
    assert check["impact"] == "UNVERIFIED" and check["reason"] == "LIMIT"
    assert check["side"] == side and "lost" not in check
    assert check["manifest"] == head["manifest"] and check["previous"] == c.state["experience"]
    assert before == unchanged(c)
    saved = c.mutate("experience.publish", draft=key, baseline=head["revision"])["regression"]
    assert saved["digest"] == canonical_hash(check)
    assert saved["reason"] == "LIMIT" and saved["side"] == side
    assert saved["impact"] == "UNVERIFIED" and "lost" not in saved
    assert saved["manifest"] == head["manifest"] and saved["previous"] == check["previous"]


def test_a_manual_revision_cannot_be_the_baseline(bound):
    bound.run()
    edit = bound.edit(dict(action="clear", target="F-TRIM", reason="待核"))
    key = bound.state["experience_draft"]
    [check] = bound.rows("release_checks", target=key, revision=edit["revision"])
    assert check["reason"] == "REVIEWED" and "changes" not in check
    before = bound.state
    with pytest.raises(Fault, match="INVALID_BASELINE"):
        bound.mutate("experience.publish", draft=key, baseline=edit["revision"])
    assert bound.state == before


@pytest.mark.parametrize("corruption", ["manifest", "failed"])
def test_exhausted_baseline_still_needs_its_completed_run(bound_original, corruption):
    from busconfig.desktop.schema import transaction

    c = bound_original({})
    head = c.run(max_nodes=9)
    assert head["exhausted"]
    key = candidate(c, [BASE, HINT])
    store = c.app.store
    with transaction(store.db):
        if corruption == "manifest":
            changed = store.load(head["manifest"]) | {"generation": 900}
            store.db.execute(
                "UPDATE runs SET manifest=? WHERE id=?", (store.save(changed), head["run"])
            )
            expected = "RUN_INPUTS_CHANGED"
        else:
            store.db.execute("UPDATE runs SET status='failed' WHERE id=?", (head["run"],))
            expected = "INVALID_RUN"
    c.reopen()
    before = unchanged(c)
    for revision in (None, head["revision"]):
        with pytest.raises(Fault, match=expected):
            c.rows("release_checks", target=key, revision=revision)
        assert unchanged(c) == before
    old = c.state
    for baseline in (None, head["revision"]):
        with pytest.raises(Fault, match=expected):
            c.mutate("experience.publish", draft=key, baseline=baseline)
        assert c.state == old
        assert all(row["digest"] != key for row in c.rows("experience", target="releases"))


@pytest.mark.parametrize("previous", [False, True], ids=["only", "latest"])
def test_a_damaged_root_must_not_silently_change_the_comparison(bound, previous):
    from busconfig.desktop.schema import transaction

    c = bound
    prior = c.run() if previous else None
    latest = c.run()
    [source] = c.rows("experience")
    key = candidate(c, [source | {"版本": "2"}])
    store = c.app.store
    # This still satisfies SQLite's same-run foreign key.
    with transaction(store.db):
        store.db.execute("UPDATE revisions SET parent=id WHERE id=?", (latest["revision"],))
    c.reopen()
    before = unchanged(c)
    with pytest.raises(Fault, match="INVALID_RUN"):
        c.rows("release_checks", target=key)
    with pytest.raises(Fault, match="REVISION_MISMATCH"):
        c.rows("release_checks", target=key, revision=latest["revision"])
    # The UI must not suggest an older order as if it were the latest.
    history = c.rows("revisions", target="baselines")
    assert history[0] == {"generation": latest["generation"], "revision": None}
    if prior:
        assert [item["revision"] for item in history[1:]] == [prior["revision"]]
        [selected] = c.rows("release_checks", target=key, revision=prior["revision"])
        assert selected["revision"] == prior["revision"]
    else:
        assert len(history) == 1
    assert before == unchanged(c)
    with pytest.raises(Fault, match="INVALID_RUN"):
        c.mutate("experience.publish", draft=key)
    assert c.state == before[0] and c.rows("events") == before[1]
    assert all(row["digest"] != key for row in c.rows("experience", target="releases"))


def _trim_ban(source, start="2026-01-01"):
    return source | {
        "编号": "TRIM",
        "版本": "2",
        "作用": "禁止",
        "前提版本": None,
        "目标功能": "F-TRIM",
        "目标版本": "TRIM-A.1",
        "生效日期": start,
    }


def test_completion_events_determine_automatic_baseline_even_after_row_reordering(bound, prism):
    from busconfig.desktop.schema import transaction

    c = bound
    c.bind(prism, "alternative")
    first = c.run()
    c.bind(prism)
    latest = c.run()
    [source] = c.rows("experience")
    key = candidate(c, [source, _trim_ban(source)])
    [earlier] = c.rows("release_checks", target=key, revision=first["revision"])
    [expected] = c.rows("release_checks", target=key, revision=latest["revision"])
    assert not earlier["lost"] and expected["lost"] == 9
    db = c.app.store.db
    with transaction(db):
        db.execute("UPDATE runs SET rowid=rowid+100 WHERE id=?", (first["run"],))
    c.reopen()
    before = unchanged(c)
    choices = c.rows("revisions", target="baselines")
    assert [r["revision"] for r in choices] == [latest["revision"], first["revision"]]
    assert c.rows("release_checks", target=key) == [expected]
    assert unchanged(c) == before
    result = c.mutate("experience.publish", draft=key)["regression"]
    assert result["revision"] == latest["revision"] and result["lost"] == 9
    assert result["digest"] == canonical_hash(expected)


def test_unordered_completion_cannot_be_skipped_over_an_older_release(bound):
    from busconfig.desktop.schema import transaction

    first = bound.run()
    latest = bound.run()
    [source] = bound.rows("experience")
    key = candidate(bound, [source, _trim_ban(source)])
    db = bound.app.store.db
    with transaction(db):
        db.execute("UPDATE events SET op='damaged' WHERE key=?", ("finish:" + latest["run"],))
    before = unchanged(bound)
    history = bound.rows("revisions", target="baselines")
    assert [r["revision"] for r in history] == [None, first["revision"]]
    with pytest.raises(Fault, match="INVALID_RUN"):
        bound.rows("release_checks", target=key)
    assert before == unchanged(bound)
    with pytest.raises(Fault, match="INVALID_RUN"):
        bound.mutate("experience.publish", draft=key)
    assert before[:2] == (bound.state, bound.rows("events"))


def test_inactive_changes_are_not_covered_by_an_unchanged_active_rule(bound):
    head = bound.run()
    [source] = bound.rows("experience")
    inactive = _trim_ban(source, "2026-05-01")
    key = candidate(bound, [source, inactive])
    before = unchanged(bound)
    [result] = bound.rows("release_checks", target=key)
    assert result["revision"] == head["revision"] and result["as_of"] == "2026-04-01"
    assert (result["in_scope_count"], result["rule_count"], result["lost"]) == (1, 2, 0)
    assert result["inactive_change_count"] == result["revised_count"] == 1
    assert result["inactive_changes"] == ["TRIM.2"]
    assert unchanged(bound) == before
    active = candidate(bound, [source, _trim_ban(source)])
    [control] = bound.rows("release_checks", target=active)
    assert control["revision"] == result["revision"] and control["lost"] == 9
    assert control["inactive_change_count"] == 0 and control["revised_count"] == 1
    retired = source | {"截止日期": "2026-03-31"}
    both = candidate(bound, [retired, inactive])
    [check] = bound.rows("release_checks", target=both)
    assert check["inactive_changes"] == ["CALL-GLOW.1", "TRIM.2"]
    assert check["inactive_change_count"] == check["revised_count"] == 2


def test_unfinished_attempts_do_not_displace_a_completed_baseline(bound):
    from busconfig.desktop.schema import transaction

    head = bound.run()
    key = bound.state["experience_draft"]
    store = bound.app.store
    with transaction(store.db):
        for status in ("cancelled", "failed", "interrupted"):
            store.db.execute(
                "INSERT INTO runs SELECT ?,generation,library,manifest,?,? FROM runs WHERE id=?",
                (status, status, status, head["run"]),
            )
    assert [r["revision"] for r in bound.rows("revisions", target="baselines")] == [
        head["revision"]
    ]
    [check] = bound.rows("release_checks", target=key)
    assert check["revision"] == head["revision"] and check["impact"] == "UNCHANGED"


def test_publication_rejects_an_unmatched_result_after_a_valid_preview(author, quartz, monkeypatch):
    head = standard(author, quartz)
    key = candidate(author, [BASE, HINT])
    baseline = head["revision"]
    [previewed] = author.rows("release_checks", target=key, revision=baseline)
    assert previewed["impact"] == "UNCHANGED"
    replay = rule_trace.run_pipeline

    def with_other_budget(order, knowledge, **params):
        params["budget"] = params["budget"].model_copy(update={"max_nodes": 100})
        return replay(order, knowledge, **params)

    monkeypatch.setattr(rule_trace, "run_pipeline", with_other_budget)
    before = unchanged(author)
    with pytest.raises(Fault, match="REPLAY_MISMATCH"):
        author.rows("release_checks", target=key, revision=baseline)
    assert before == unchanged(author)
    with pytest.raises(Fault, match="REPLAY_MISMATCH"):
        author.mutate("experience.publish", draft=key, baseline=baseline)
    assert author.state == before[0] and author.rows("events") == before[1]
    assert all(row["digest"] != key for row in author.rows("experience", target="releases"))
