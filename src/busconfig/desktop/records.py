"""Freeze complete, independently checked revisions and reconstruct their native artifacts."""

from busconfig.desktop import SYSTEMS, triage
from busconfig.desktop.boundary import Fault
from busconfig.domain.contracts import (
    AssessmentPreparation,
    DecisionRevision,
    LinkedOrder,
    SelectionPlan,
    ValidationReport,
)
from busconfig.domain.invariants import validate_selection_rows
from busconfig.domain.schedule_facts import ScheduleFacts
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.pipeline import Draft
from busconfig.retrieval.candidates import DiscoveryTrace
from busconfig.validation.order import validate_order

PARTS = {
    "order": LinkedOrder,
    "discovery": DiscoveryTrace,
    "preparation": AssessmentPreparation,
    "plan": SelectionPlan,
    "decision": DecisionRevision,
}


def assignments(store, revision):
    return validate_selection_rows(
        [
            dict(function_id=r[0], config_revision_id=r[1])
            for r in store.db.execute(
                "SELECT function,choice FROM selections WHERE revision=? ORDER BY function",
                (revision,),
            )
        ]
    )


def summary(store, revision):
    row = store.db.execute(
        "SELECT r.*,u.generation,u.manifest FROM revisions r JOIN runs u ON r.run=u.id "
        "WHERE r.id=?",
        (revision,),
    ).fetchone()
    if row is None:
        raise Fault("UNKNOWN_REVISION")
    record = store.load(row["payload"])
    return {
        "revision": revision,
        "run": row["run"],
        "generation": row["generation"],
        "parent": row["parent"],
        "library": row["library"],
        "manifest": row["manifest"],
        "snapshot": row["payload"],
        "change": row["change"],
        **record["summary"],
    }


def verify(draft, knowledge, review_hash=None):
    draft.check_binding()
    report = validate_order(
        draft.order,
        draft.plan,
        knowledge,
        decision=draft.decision,
        authorized_review_hash=review_hash,
    )
    if canonical_json(report) != canonical_json(draft.validation):
        raise Fault("REPORT_MISMATCH")


def snapshot(draft, model):
    decision, report = draft.decision, draft.validation
    meta = {
        "eligible": report.approval_eligible,
        "payload": decision.payload_hash,
        "report": report.report_hash,
        "selected": len(decision.payload.selections),
        "issues": len(report.issues),
        "exhausted": draft.plan.search.budget_exhausted,
    }
    return {
        "summary": meta,
        "report": canonical_hash(report),
        "plan_hash": draft.validated_plan_hash,
        "model": model,
        "parts": {k: canonical_hash(getattr(draft, k)) for k in PARTS},
    }


def preserve(store, run, draft, knowledge, *, change=None, review_hash=None, model=None):
    """Called inside the same transaction as the event and pointer changes."""
    verify(draft, knowledge, review_hash)
    decision, report = draft.decision, draft.validation
    revision = decision.decision_revision_id
    parent = decision.payload.parent_revision_id
    state = store.state()
    if (
        state["run"] != run
        or state["revision"] != parent
        or state["library"] != knowledge.library
        or state["experience"] != knowledge.experience
        or decision.payload.input_generation != state["generation"]
    ):
        raise Fault("STALE_STATE")
    verified = store.save(report)
    for name in PARTS:
        store.save(getattr(draft, name))
    frozen = store.save(snapshot(draft, model))
    store.db.execute(
        "INSERT INTO revisions VALUES(?,?,?,?,?,?,?)",
        (
            revision,
            run,
            knowledge.library,
            parent,
            frozen,
            verified,
            store.save(change) if change else None,
        ),
    )
    store.db.executemany(
        "INSERT INTO selections VALUES(?,?,?,?)",
        ((revision, knowledge.library, f, c) for f, c in decision.payload.selections.items()),
    )
    if assignments(store, revision) != dict(decision.payload.selections):
        raise Fault("SELECTION_MISMATCH")
    store.db.execute("UPDATE project SET revision=?,confirmed=NULL", (revision,))
    return summary(store, revision)


def load_draft(store, revision):
    head = summary(store, revision)
    record = store.load(head["snapshot"])
    stored = store.db.execute("SELECT report FROM revisions WHERE id=?", (revision,)).fetchone()[0]
    if stored != record["report"]:
        raise Fault("REPORT_MISMATCH")
    draft = Draft(
        **{
            name: cls.model_validate_json(store.get(record["parts"][name]))
            for name, cls in PARTS.items()
        },
        validation=ValidationReport.model_validate_json(store.get(stored)),
        validated_plan_hash=record["plan_hash"],
    )
    draft.check_binding()
    decision = draft.decision
    if (
        decision.decision_revision_id != revision
        or decision.payload_hash != head["payload"]
        or decision.payload.parent_revision_id != head["parent"]
        or decision.payload.input_generation != head["generation"]
        or draft.validation.report_hash != head["report"]
        or draft.validation.approval_eligible != head["eligible"]
        or dict(decision.payload.selections) != assignments(store, revision)
    ):
        raise Fault("REVISION_MISMATCH")
    return draft


def coverage(draft, details):
    by_function = {a.function_id: a for a in draft.plan.assessments}
    owners = {r["function"]: r for r in details["rows"]}
    inventory = dict(draft.discovery.families)
    pending = set(draft.preparation.pending_function_ids)
    rows = []
    for system in SYSTEMS:
        for function in sorted(f for f, row in owners.items() if row["system"] == system):
            answer = by_function.get(function)
            candidates = answer.candidate_revision_ids if answer else ()
            selected = draft.plan.selections.get(function)
            registered = {}
            if family := inventory.get(function):
                registered = {
                    "registered_count": len(family.revision_ids),
                    "reach": family.reach,
                    "comparison": "PENDING"
                    if function in pending
                    else "COMPARED"
                    if candidates
                    else family.reach
                    if family.reach in {"EXCLUDED", "NO_CLUE"}
                    else "NO_MATCH_FOUND",
                }
            rows.append(
                {
                    **registered,
                    "system": system,
                    "function": function,
                    "name": owners[function]["name"],
                    "choice": selected,
                    "demand": answer.demand_state if answer else "UNVERIFIED",
                    "status": answer.resolution if answer else "UNVERIFIED",
                    "questions": list(answer.unresolved_questions) if answer else [],
                    "candidate_count": len(candidates),
                    "candidates": list(candidates) if len(candidates) <= 100 else None,
                }
            )
    return rows


def alternatives(draft):
    """Keep thousands of long alternative IDs out of a single coverage row."""
    for answer in draft.plan.assessments:
        function = answer.function_id
        selected = draft.plan.selections.get(function)
        packet = draft.preparation.packets.get(function)
        eligible = set()
        if packet and answer.demand_state == "REQUIRED":
            eligible = {
                a.config_revision_id
                for a in packet.assessments
                if a.eligible and a.config_revision_id != selected
            }
        candidates = answer.candidate_revision_ids
        for offset in range(0, len(candidates), 32):
            keys = candidates[offset : offset + 32]
            yield {
                "function": function,
                "offset": offset,
                "candidates": list(keys),
                "replaceable": [key for key in keys if key in eligible],
            }


def choices(draft, details):
    checked = {
        a.config_revision_id: a
        for packet in draft.preparation.packets.values()
        for a in packet.assessments
    }
    for row in details["rows"]:
        item = checked.get(row["choice"])
        packet = draft.preparation.packets.get(row["function"])
        hints = packet.context.review_hints if packet else {}
        yield (
            row
            | ({"scoped": True} if draft.order.context.schedule else {})
            | (
                {"hints": dict(sorted(hints.items())[:3]), "hint_count": len(hints)}
                if hints
                else {}
            )
            | {
                "selected": draft.plan.selections.get(row["function"]) == row["choice"],
                "eligible": item.eligible if item else None,
                "checks": [c.model_dump(mode="json") for c in item.checks] if item else [],
            }
        )


def scopes(order, owner):
    """Keep source navigation on the reviewed revision, even after rebinding."""
    if not order.context.schedule:
        return
    blocks = {b.block_id: b for b in order.source_blocks}
    for item in ScheduleFacts(order).trace(owner):
        cells = []
        for side in ("support", "contrary"):
            for ref in item[side]:
                if block := blocks.get(ref):
                    cells.append(
                        {
                            "block": ref,
                            "cell": block.locator.cells[0],
                            "side": side,
                            "label": item["property"]
                            if block.formatting["header"] == "要求"
                            else block.formatting["label"],
                        }
                    )
        yield item | {"cells": sorted(cells, key=lambda cell: cell["cell"])}


def baselines(store):
    """Keep a broken completed run visible instead of falling back to an older R0."""
    rows = store.db.execute(
        "SELECT u.generation,u.status,u.stage,r.id,e.revision,e.generation FROM runs u "
        "LEFT JOIN revisions r ON r.run=u.id AND r.parent IS NULL "
        "LEFT JOIN events e ON e.key='finish:' || u.id AND e.op='run.finish' "
        "WHERE u.library=? AND (u.status='complete' OR u.stage='complete' OR "
        "e.seq IS NOT NULL OR EXISTS(SELECT 1 FROM revisions WHERE run=u.id)) "
        # An unsequenced completion might be the most recent one.
        "ORDER BY e.seq IS NULL DESC,e.seq DESC,u.generation DESC,u.id",
        (store.state()["library"],),
    )
    for generation, status, stage, root, finished, recorded in rows:
        if root and root == finished and generation == recorded and status == stage == "complete":
            yield summary(store, root)
        else:
            yield {"generation": generation, "revision": None}


def read(store, query):
    if query.resource == "release_checks":
        from busconfig.desktop.rule_trace import compare_release

        if query.cursor or not query.target:
            raise Fault("INVALID_REQUEST")
        return [compare_release(store, query.target, query.revision)]
    revision = query.revision or store.state()["revision"]
    if query.resource == "revisions":
        if query.target == "baselines":
            return list(baselines(store))
        if query.revision:
            return [summary(store, revision)]
        return [
            summary(store, row[0])
            for row in store.db.execute("SELECT id FROM revisions ORDER BY rowid DESC")
        ]
    if not revision:
        return []
    header = summary(store, revision)
    draft = load_draft(store, revision)
    details = store.load(header["library"])
    if query.resource == "evidence":
        return [
            b.model_dump(mode="json")
            for b in draft.order.source_blocks
            if not query.target or b.block_id == query.target
        ]
    if query.resource == "coverage":
        return coverage(draft, details)
    if query.resource == "choices":
        return [
            r
            for r in choices(draft, details)
            if not query.target or query.target in (r["choice"], r["function"])
        ]
    if query.resource == "scopes":
        return list(scopes(draft.order, query.target))
    if query.resource == "rule_checks":
        from busconfig.desktop.rule_trace import RuleTrace

        trace = RuleTrace(store, header, draft)
        if query.target:
            if query.cursor:
                raise Fault("INVALID_REQUEST")
            return [trace.impact(query.target)]
        return list(trace.rows())
    if query.resource == "trace":
        if query.target == "alternatives":
            return list(alternatives(draft))
        record = store.load(header["snapshot"])
        traces = {
            "manifest": [store.load(header["manifest"])],
            "review": [store.load(header["change"])] if header["change"] else [],
            "model": [record["model"]] if record["model"] else [],
            "dependencies": draft.plan.dependency_edges,
            "rejected": draft.plan.rejected_branches,
            "claims": draft.plan.coverage_claims,
            "search": [draft.plan.search],
            "discovery": [draft.discovery],
            "facts": draft.order.facts,
            "rules": list(
                {
                    r.rule_revision_id: r
                    for packet in draft.preparation.packets.values()
                    for r in packet.rules
                }.values()
            ),
        }
        if query.target not in traces:
            raise Fault("UNKNOWN_TRACE")
        return [
            row if isinstance(row, dict) else row.model_dump(mode="json")
            for row in traces[query.target]
        ]
    if query.resource == "issues":
        return triage.issues(draft)
    if query.resource == "targets":
        return [
            row
            for row in triage.targets(draft)
            if not query.target or query.target == row["function"]
        ]
    raise Fault("UNAVAILABLE")
