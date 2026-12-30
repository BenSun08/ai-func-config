"""Replay the native review chain before accepting a preview, a correction or a confirmation."""

from busconfig.desktop import advice, records, runs
from busconfig.desktop.boundary import Fault
from busconfig.desktop.commands import Change, Confirm, Preview
from busconfig.domain.contracts import ReviewedChoice, ReviewState
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.persistence.records import Conflict
from busconfig.pipeline import run_pipeline
from busconfig.review.clarifications import apply_answer
from busconfig.review.commands import ClarifyFactCommand
from busconfig.review.impact import impact


def selection(before, change, reviewer, key):
    function, alternative = change.target, change.value
    selected = before.plan.selections.get(function)
    if change.action == "clear":
        if not selected or alternative is not None:
            raise Fault("NO_SELECTION")
    else:
        packet = before.preparation.packets.get(function)
        if not any(
            a.function_id == function and a.demand_state == "REQUIRED"
            for a in before.plan.assessments
        ):
            raise Fault("UNJUSTIFIED_SELECTION")
        if not packet or not any(
            a.config_revision_id == alternative and a.eligible for a in packet.assessments
        ):
            raise Fault("INELIGIBLE_SELECTION")
        if selected == alternative:
            raise Fault("UNCHANGED_SELECTION")
    record = ReviewedChoice(
        request_hash=key,
        source_revision_id=before.decision.decision_revision_id,
        reviewer=reviewer,
        reason=change.reason,
        function_id=function,
        previous_revision_id=selected,
        config_revision_id=alternative,
    )
    current = before.order.context.review or ReviewState()
    keep = tuple(r for r in current.choices if r.function_id != function)
    updated = current.model_copy(update={"choices": (*keep, record)})
    context = before.order.context.model_copy(update={"review": updated})
    return before.order.model_copy(update={"context": context}), {function}


def propose(context, before, actor, change):
    parent = before.decision.decision_revision_id
    # Stable across preview, retries, backup restoration and fresh offline replay.
    request = {
        "manifest": canonical_hash(context.manifest),
        "parent": parent,
        "actor": actor,
        "change": change.model_dump(mode="json"),
    }
    key = canonical_hash(request)
    reviewer = "actor_" + canonical_hash(actor)[7:]
    if change.action == "clarify":
        command = ClarifyFactCommand(
            order_id=before.order.order_snapshot_id,
            expected_decision_revision_id=parent,
            expected_generation=context.generation,
            actor=reviewer,
            reason=change.reason,
            key=key,
            fact_id=change.target,
            value=change.value,
            basis=change.reason,
        )
        try:
            order, targets = apply_answer(command, before, context.knowledge)
        except Conflict:
            raise Fault("INVALID_CLARIFICATION") from None
    else:
        order, targets = selection(before, change, reviewer, key)
    draft = run_pipeline(
        order,
        context.knowledge,
        budget=context.budget,
        input_generation=context.generation,
        parent_revision_id=parent,
        decision_revision_id="rn_" + key[7:],
        authorized_review_hash=canonical_hash(order.context.review),
    )
    if change.action != "clarify" and draft.plan.selections.get(change.target) != change.value:
        raise Fault("SELECTION_CONFLICT")
    changes = impact(before, before.validation, draft, targets, context.knowledge)
    return draft, request | {
        "revision": draft.decision.decision_revision_id,
        "payload": draft.decision.payload_hash,
        "report": draft.validation.report_hash,
        "impact": changes.model_dump(mode="json"),
    }


def journal(store, op, revision, result, actor):
    proof = canonical_hash(result)
    row = store.db.execute(
        "SELECT e.key FROM events e JOIN commands c ON e.key=c.key "
        "WHERE e.op=? AND e.revision=? AND e.result=? AND e.actor=? "
        "AND e.generation=? AND c.stage='committed' AND c.op=e.op",
        (op, revision, proof, actor, store.state()["generation"]),
    ).fetchone()
    if not row or canonical_hash(store.command_status(row[0])["result"]) != proof:
        raise Fault("INVALID_JOURNAL")


def replay(store):
    state = store.state()
    if not state["revision"] or runs.status(store, state["run"])["status"] != "complete":
        raise Fault("NO_REVISION")
    context = runs.pinned(store, state["run"])
    # The current pointer must still be the last revision of this run.
    chain = [
        records.summary(store, row[0])
        for row in store.db.execute(
            "SELECT id FROM revisions WHERE run=? ORDER BY rowid", (context.run,)
        )
    ]
    if not chain or chain[-1]["revision"] != state["revision"]:
        raise Fault("STALE_STATE")
    draft, _ = runs.compute(context, None)
    for index, head in enumerate(chain):
        revision = head["revision"]
        saved = records.load_draft(store, revision)
        if head["library"] != context.knowledge.library:
            raise Fault("REVISION_MISMATCH")
        if index == 0:
            if head["change"] is not None or head["parent"] is not None:
                raise Fault("INVALID_REVIEW_CHAIN")
            model = advice.replay(store, context, draft, store.load(head["snapshot"])["model"])
            op = "run.finish"
        else:
            if not head["change"] or head["parent"] != draft.decision.decision_revision_id:
                raise Fault("INVALID_REVIEW_CHAIN")
            change = Change.model_validate(store.load(head["change"])["change"])
            draft, proof = propose(context, draft, state["actor"], change)
            if canonical_hash(proof) != head["change"]:
                raise Fault("INVALID_REVIEW_CHAIN")
            op = "review.commit"
            model = None
        if canonical_hash(records.snapshot(draft, model)) != head["snapshot"] or canonical_json(
            saved.validation
        ) != canonical_json(draft.validation):
            raise Fault("REPLAY_MISMATCH")
        journal(store, op, revision, head, state["actor"])
    return context, draft, chain


def confirmation(context, draft, chain, actor):
    if not draft.validation.approval_eligible:
        raise Fault("NOT_ELIGIBLE")
    return {
        "project": context.manifest["project"],
        "actor": actor,
        "r0": chain[0]["revision"],
        "run": context.run,
        "generation": context.generation,
        "manifest": chain[-1]["manifest"],
        "library": context.knowledge.library,
        "experience": context.knowledge.experience,
        "revision": draft.decision.decision_revision_id,
        "payload": draft.decision.payload_hash,
        "report": draft.validation.report_hash,
        "selections": canonical_hash(draft.decision.payload.selections),
        "chain": canonical_hash(chain),
    }


def current(store):
    """Resolve the sole active delivery authorization, rechecking all native evidence."""
    state = store.state()
    key = state["confirmed"]
    if (
        not key
        or not store.db.execute(
            "SELECT 1 FROM confirmations WHERE receipt=? AND revision=?", (key, state["revision"])
        ).fetchone()
    ):
        raise Fault("CONFIRM_FIRST")
    context, draft, chain = replay(store)
    data = confirmation(context, draft, chain, state["actor"])
    if canonical_json(data) != store.get(key):
        raise Fault("INVALID_CONFIRMATION")
    journal(store, "review.confirm", state["revision"], data | {"receipt": key}, state["actor"])
    return context, draft, chain, key


def execute(store, command):
    state = store.guard(command)
    context, before, chain = replay(store)
    context.require_current_reading()
    if isinstance(command, Confirm):
        data = confirmation(context, before, chain, state["actor"])
        if data["payload"] != command.payload or data["report"] != command.report:
            raise Fault("CONFIRMATION_MISMATCH")
        if state["confirmed"]:
            raise Fault("ALREADY_CONFIRMED")
        receipt = store.save(data)
        store.db.execute("INSERT INTO confirmations VALUES(?,?)", (receipt, command.revision))
        store.db.execute("UPDATE project SET confirmed=?", (receipt,))
        return data | {"receipt": receipt}

    draft, proof = propose(context, before, state["actor"], command.change)
    digest = canonical_hash(proof)
    if isinstance(command, Preview):
        return proof | {"preview": digest}
    if digest != command.preview:
        raise Fault("STALE_PREVIEW")
    return records.preserve(
        store,
        context.run,
        draft,
        context.knowledge,
        change=proof,
        review_hash=canonical_hash(draft.order.context.review),
    )
