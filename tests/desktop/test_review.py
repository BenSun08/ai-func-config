"""A preview must not write. A direct pipe caller cannot skip native replay."""

import pytest

from busconfig.desktop import review
from busconfig.desktop.boundary import Fault
from busconfig.desktop.schema import transaction
from busconfig.domain.serialization import canonical_hash
from tests.desktop.expected import COMPLETE


def request(c, change):
    params = c.expected(change=change)
    params.pop("key")
    return c.send("review.preview", **params)


def change(c, property_name="call", value="text"):
    fact = next(f for f in c.rows("targets") if f["property"] == property_name)
    assert fact["blocks"]
    return dict(action="clarify", target=fact["fact_id"], value=value, reason="已复查当前来源")


def test_confirm_unchanged_then_correct_and_confirm_again(bound):
    c = bound
    r0 = c.run()
    store = c.app.store
    prior = store.get(r0["snapshot"])
    first = c.confirm(r0)
    assert first["actor"] == "工程师" and first["r0"] == first["revision"] == r0["revision"]
    assert c.state["confirmed"] == first["receipt"]
    assert c.rows("confirmations") == [first]
    assert review.current(store)[-1] == first["receipt"]
    with pytest.raises(Fault, match="ALREADY_CONFIRMED"):
        c.confirm(r0)

    modification = change(c)
    before = (store.db.total_changes, c.state, c.rows("events"), set(store.objects.iterdir()))
    proposal = request(c, modification)
    assert before == (
        store.db.total_changes,
        c.state,
        c.rows("events"),
        set(store.objects.iterdir()),
    )
    assert request(c, modification) == proposal
    impact = proposal["impact"]
    assert impact["before"] == COMPLETE
    assert impact["after"]["F-CALL"] == "CALL-B.1"
    assert {"F-CALL", "F-GLOW"} <= set(impact["affected_function_ids"])
    assert "CALL-GLOW.1" in impact["removed_rules"] and impact["changed_check_ids"]
    assert impact["approval_eligible"]
    key = c.expected(change=modification, preview=proposal["preview"])
    updated = c.send("review.commit", **key)
    assert updated["parent"] == r0["revision"] and not c.state["confirmed"]
    assert updated["revision"] == proposal["revision"] and updated["change"] == proposal["preview"]
    assert c.rows("trace", target="review")[0]["impact"] == impact
    assert c.selections() == impact["after"]
    assert c.send("review.commit", **key) == updated
    with pytest.raises(Fault, match="CONFIRM_FIRST"):
        review.current(store)
    assert c.rows("confirmations") == [first]
    second = c.confirm(updated)
    assert first != second and second["r0"] == first["r0"]
    assert store.get(r0["snapshot"]) == prior
    assert c.reopen()["confirmed"] == second["receipt"]
    assert review.current(c.app.store)[-1] == second["receipt"]
    assert c.rows("confirmations") == [second, first]
    assert c.selections(r0["revision"]) == COMPLETE


def test_competing_edits_and_changed_preview_cannot_win(bound):
    c = bound
    c.run()
    edit = change(c)
    proposed = request(c, edit)
    first = c.expected(change=edit, preview=proposed["preview"])
    second = c.expected(change=edit, preview=proposed["preview"])
    with pytest.raises(Fault, match="STALE_PREVIEW"):
        c.send("review.commit", **(first | {"change": edit | {"reason": "different"}}))
    with pytest.raises(Fault, match="INVALID_REQUEST"):
        request(c, edit | {"reason": " "})
    assert len(c.rows("revisions")) == 1
    with pytest.raises(Fault, match="COMMAND_CONFLICT"):
        c.send("review.commit", **first)
    first = c.expected(change=edit, preview=proposed["preview"])
    result = c.send("review.commit", **first)
    with pytest.raises(Fault, match="STALE_STATE"):
        c.send("review.commit", **second)
    assert c.send("review.commit", **first) == result
    assert len(c.rows("revisions")) == 2
    assert len([e for e in c.rows("events") if e["op"] == "review.commit"]) == 1


def test_clear_and_restore_eligible_selection(bound):
    c = bound
    c.run()
    clear = dict(action="clear", target="F-TRIM", reason="移除待查")
    with pytest.raises(Fault, match="INELIGIBLE_SELECTION"):
        request(c, clear | {"action": "replace", "value": "TRIM-B.1"})
    with pytest.raises(Fault, match="INELIGIBLE_SELECTION"):
        request(c, clear | {"action": "replace", "value": "CALL-A.1"})
    with pytest.raises(Fault, match="NO_SELECTION"):
        request(c, clear | {"value": False})
    removed = c.edit(clear)
    assert not removed["eligible"] and "F-TRIM" not in c.selections()
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        c.confirm(removed)
    fixed = c.edit(clear | {"action": "replace", "value": "TRIM-A.1", "reason": "已查证"})
    assert fixed["eligible"] and c.selections() == COMPLETE
    assert c.confirm(fixed)["revision"] == fixed["revision"]


@pytest.mark.parametrize("case", ["missing", "conflict"])
def test_blocked_draft_has_ranked_diagnostics_and_cannot_self_confirm(released, prism, case):
    c = released
    c.bind(prism, case)
    draft = c.run()
    issues = c.rows("issues", limit=2)
    assert issues == sorted(
        issues, key=lambda x: (x["rank"], -len(x["alternatives"]), x["issue_id"])
    )
    assert any(r["blocks"] and c.rows("evidence", target=r["blocks"][0]) for r in issues)
    with pytest.raises(Fault, match="NOT_ELIGIBLE"):
        c.confirm(draft)
    if case == "conflict":
        first = issues[0]
        assert first["code"] == "SOURCE_CONFLICT" and "F-FAN" in first["affected"]
        assert first["blocks"] and "FAN-A.1" in first["alternatives"]
    else:
        assert not any(row["function"] == "F-TRIM" for row in c.rows("targets"))
    with pytest.raises(Fault, match="INVALID_CLARIFICATION"):
        request(c, dict(action="clarify", target="missing", value=0, reason="unknown"))
    assert not c.rows("confirmations")


@pytest.mark.parametrize(
    "tamper", ["source", "report", "selection", "change", "payload", "journal"]
)
def test_replay_rejects_changed_pins_reports_and_review_history(bound, tamper):
    c = bound
    r0 = c.run()
    updated = c.edit(change(c))
    store = c.app.store
    params = {"payload": updated["payload"], "report": updated["report"]}
    if tamper == "source":
        digest = c.rows("inputs")[0]["byte_hash"]
        (store.objects / digest[7:]).write_bytes(b"changed")
    elif tamper == "report":
        store.db.execute(
            "UPDATE revisions SET report=? WHERE id=?",
            (store.load(r0["snapshot"])["report"], updated["revision"]),
        )
    elif tamper == "selection":
        store.db.execute(
            "DELETE FROM selections WHERE revision=? AND function='F-FAN'", (r0["revision"],)
        )
    elif tamper == "change":
        original = store.load(updated["change"])
        with transaction(store.db):
            key = store.save(original | {"actor": "other"})
            store.db.execute("UPDATE revisions SET change=? WHERE id=?", (key, updated["revision"]))
    elif tamper == "payload":
        params["payload"] = canonical_hash("wrong")
    else:
        store.db.execute("UPDATE events SET actor='other' WHERE op='review.commit'")
    with pytest.raises(
        Fault,
        match="OBJECT_MISMATCH|REPORT_MISMATCH|REVISION_MISMATCH|"
        "INVALID_REVIEW_CHAIN|CONFIRMATION_MISMATCH|INVALID_JOURNAL",
    ):
        c.mutate("review.confirm", **params)
    assert not c.state["confirmed"]
    assert not c.rows("confirmations")


def test_open_exclusion_or_exhausted_search_cannot_confirm(released, prism):
    c = released
    [row] = c.rows("experience")
    draft = c.edit_experience([row | {"编号": "EX", "作用": "互斥"}])
    c.publish_experience(draft["draft"])
    c.bind(prism)
    for budget in (10000, 0):
        result = c.run(max_nodes=budget)
        assert not result["eligible"]
        with pytest.raises(Fault, match="NOT_ELIGIBLE"):
            c.confirm(result)
    assert not c.rows("confirmations")


def test_resolve_source_disagreement_with_a_bound_clarification(released, prism):
    c = released
    c.bind(prism, "conflict")
    root = c.run()
    assert not root["eligible"]
    correction = change(c, "fan", "east")
    child = c.edit(correction)
    assert child["eligible"] and c.selections() == COMPLETE
    assert c.rows("trace", target="review")[0]["change"] == correction
    assert not c.rows("issues") and c.rows("issues", revision=root["revision"])
    assert c.confirm(child)["revision"] == child["revision"]


def test_reopen_after_lost_confirmation_reply_records_exactly_one_receipt(bound):
    c = bound
    head = c.run()
    params = c.expected(payload=head["payload"], report=head["report"])

    def interrupt(point):
        if point == "after_commit":
            raise OSError("simulated disconnect")

    c.app.store.inject = interrupt
    with pytest.raises(Fault, match="STORAGE_ERROR"):
        c.send("review.confirm", **params)
    state = c.reopen()
    original = c.send("review.confirm", **params)
    assert state["confirmed"] == original["receipt"]
    assert c.rows("confirmations") == [original]
    assert c.rows("command", target=params["key"])[0]["result"] == original
    assert len([e for e in c.rows("events") if e["op"] == "review.confirm"]) == 1


def test_archived_revision_still_resolves_the_original_span_after_rebinding(bound, prism):
    c = bound
    root = c.run()
    target = next(t for t in c.rows("targets") if t["property"] == "call")
    key = target["blocks"][0]
    source = c.rows("evidence", target=key)
    assert source[0]["locator"]["text_span"] and "blink" in source[0]["raw_text"]
    c.bind(prism, "alternative")
    assert not c.rows("evidence", target=key)
    assert c.rows("evidence", revision=root["revision"], target=key) == source
    with pytest.raises(Fault, match="STALE_STATE"):
        c.confirm(root)
