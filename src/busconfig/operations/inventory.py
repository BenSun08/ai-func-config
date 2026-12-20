"""Read-only semantic inventory for an already quiesced installation.

The caller holds the database write barrier and inventories all database rows
and files separately. Only explicit object references are claimed here.
"""

from pathlib import Path

from busconfig.domain.contracts import ReviewState
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.operations import inventory_jobs
from busconfig.operations.inventory_sources import Objects, knowledge, preview, require, sources
from busconfig.persistence import approvals
from busconfig.persistence import transactions as tx
from busconfig.persistence.migrate import Database
from busconfig.persistence.repository import PostgresRepository
from busconfig.review.lineage import recorded_answer

_INPUTS = {"CREATE", "UPLOAD", "CONTEXT", "CLARIFY"}
_REVISIONS = {"RUN", "REPLACE", "CLEAR", "REVIEW", "VERIFY", "CONFIRM"}


def _projections(c):
    c.execute("SELECT check_projection(true,id,true) FROM decision_revision")
    c.execute("SELECT check_projection(false,id,true) FROM knowledge_snapshot")
    # Use the migration's exact registration encoding, without registering anything.
    mismatch = c.execute(
        """WITH expected AS (
               SELECT b.* FROM order_snapshot s, bindings('order_snapshot', s.body) b
               UNION ALL
               SELECT b.* FROM knowledge_snapshot s, bindings('knowledge_snapshot', s.body) b
               UNION ALL
               SELECT b.* FROM decision_evidence e, bindings('decision_evidence', e.body) b
           )
           SELECT 1 FROM expected b FULL JOIN identity_binding i
               ON (i.namespace,i.identifier)=(b.space,b.name)
            WHERE b.digest IS DISTINCT FROM i.fingerprint LIMIT 1"""
    ).fetchone()
    require(mismatch is None)


def _reports(c, rid):
    result = []
    for row in c.execute(
        """SELECT sequence,report_hash FROM validation_report
           WHERE decision_revision_id=%s ORDER BY sequence""",
        (rid,),
    ):
        report = tx.report(c, rid, row["report_hash"])
        result.append(
            {
                **row,
                "report_id": report.report_id,
                "validator_version": report.validator_version,
                "approval_eligible": report.approval_eligible,
            }
        )
    pending = c.execute(
        "SELECT 1 FROM validation_job WHERE decision_revision_id=%s", (rid,)
    ).fetchone()
    require(bool(pending) != bool(result))
    return result


def _review(review, requests):
    # Keep the original reply and idempotency key in PostgreSQL. A material
    # review record cites the CLARIFY digest even after the REVIEW commit.
    records = review.active_records()
    for record in records:
        original = requests[record.request_hash]
        require(
            record.source_revision_id == original.expected_revision_id
            and record.reviewer == original.actor
            and record.reason == original.reason
        )
    return {record.request_hash for record in records}


def _revision(history, event, source, requests):
    rid = event.revision_id
    revision = history.revision(rid)
    payload = revision.payload
    require(
        payload.parent_revision_id == event.request.expected_revision_id
        and payload.input_generation == event.generation
        and payload.order_snapshot_id == source.snapshot_id
    )
    row = history.connection.execute(
        "SELECT body_hash FROM decision_evidence WHERE decision_revision_id=%s", (rid,)
    ).fetchone()
    if row:
        proof = history.evidence(rid)
        proof.check(source, revision, history.knowledge(payload.knowledge_snapshot_id))
        if review := proof.order.context.review:
            _review(review, requests)
    else:
        require(not source.documents and "linked_order_v1" not in source.context)
    reports = _reports(history.connection, rid)
    return {
        "order_id": source.order_id,
        "order_snapshot_id": payload.order_snapshot_id,
        "input_generation": event.generation,
        "knowledge_snapshot_id": payload.knowledge_snapshot_id,
        "parent_revision_id": payload.parent_revision_id,
        "payload_hash": revision.payload_hash,
        "selections": dict(payload.selections),
        "evidence_hash": row["body_hash"] if row else None,
        "reports": reports,
        "validation_pending": not reports,
    }


def _approval(c, event, revision):
    signed = approvals.get(c, event.revision_id)
    request = event.request
    hashes = {"payload_hash": signed.payload_hash, "validation_hash": signed.validation_hash}
    require(
        request.actor == signed.reviewer
        and dict(request.inputs) == hashes
        and revision["payload_hash"] == signed.payload_hash
        and revision["input_generation"] == event.generation
        and revision["evidence_hash"] is not None
        and tx.report(c, event.revision_id, signed.validation_hash).approval_eligible
    )
    return {
        **hashes,
        "order_id": request.order_id,
        "reviewer_hash": canonical_hash(signed.reviewer),
        "request_hash": canonical_hash(request),
    }


def _order(history, objects, order_id, releases, revisions, signatures):
    c = history.connection
    root = tx.state(c, order_id)
    events, snapshots, requests = [], [], {}
    working = approved = pending = None
    generation = 0
    for row in c.execute(
        "SELECT * FROM change_event WHERE order_id=%s ORDER BY sequence", (order_id,)
    ):
        event = tx.event(row)
        request = event.request
        action = request.action
        rid = event.revision_id
        digest = canonical_hash(request)
        require(
            (not events) == (action == "CREATE")
            and digest == row["request_hash"]
            and request.expected_revision_id == working
            and request.expected_generation == generation
        )
        requests[digest] = request
        if action in _INPUTS:
            generation = len(snapshots)
            require(rid is None)
            source = history.snapshot(order_id, generation)
            item = sources(source, objects)
            pin = source.context.get("knowledge_snapshot_id") if action == "CREATE" else None
            pending = None
            if action == "CREATE":
                require(request.inputs["snapshot_hash"] == item["snapshot_hash"])
            elif action in {"UPLOAD", "CONTEXT"}:
                pin = request.inputs.get("knowledge_snapshot_id")
                item["preview"] = preview(source, request.inputs, objects)
            elif "linked_order_v1" in source.context:
                require(working and revisions[working]["input_generation"] == generation - 1)
                recorded_answer(request)
                review = ReviewState.model_validate_json(canonical_json(source.context["review"]))
                require(digest in _review(review, requests))
                pending = request
                pin = revisions[working]["knowledge_snapshot_id"]
            require(pin is None or pin in releases)
            item["knowledge_snapshot_id"] = pin
            snapshots.append(item)
        elif action == "APPROVE":
            require(rid == working and rid not in signatures)
            signatures[rid] = _approval(c, event, revisions[rid])
            approved = rid
        else:
            require(action in _REVISIONS and rid is not None and rid not in revisions)
            if pending:
                expected = pending.model_copy(
                    update={"action": "REVIEW", "expected_generation": generation}
                )
                require(canonical_json(request) == canonical_json(expected))
                pending = None
            elif action == "REVIEW":
                require("linked_order_v1" not in source.context)
            revisions[rid] = _revision(history, event, source, requests)
            working = rid
        require(event.generation == generation)
        events.append(
            {
                "sequence": event.sequence,
                "action": action,
                "request_hash": digest,
                "input_generation": generation,
                "decision_revision_id": rid,
            }
        )
    require(
        snapshots
        and root.input_generation == generation
        and root.working_revision_id == working
        and root.approved_revision_id == approved
    )
    current = approvals.current(c, order_id)
    return {
        "input_generation": generation,
        "working_revision_id": working,
        "approved_revision_id": approved,
        "current_approval": current.decision_revision_id if current else None,
        "pending_clarification": canonical_hash(pending) if pending else None,
        "snapshots": snapshots,
        "events": events,
    }


def _inventory(db, root):
    objects = Objects(root)
    repo = PostgresRepository(db)
    with repo.history() as history:
        c = history.connection
        _projections(c)
        releases, imports = knowledge(history, objects)
        revisions, signatures = {}, {}
        orders = {
            row["id"]: _order(history, objects, row["id"], releases, revisions, signatures)
            for row in c.execute("SELECT id FROM order_root ORDER BY id")
        }
        counts = c.execute(
            """SELECT (SELECT count(*) FROM order_snapshot) AS snapshots,
                      (SELECT count(*) FROM decision_revision) AS revisions,
                      (SELECT count(*) FROM approval) AS signatures"""
        ).fetchone()
        require(
            counts["snapshots"] == sum(len(o["snapshots"]) for o in orders.values())
            and counts["revisions"] == len(revisions)
            and counts["signatures"] == len(signatures)
        )
        return {
            "orders": orders,
            "knowledge": releases,
            "imports": imports,
            "revisions": revisions,
            "approvals": signatures,
            "runs": inventory_jobs.runs(repo, c, objects, orders, revisions),
            "exports": inventory_jobs.workbooks(repo, c, objects),
            "referenced_objects": sorted(objects.references),
        }


def inventory(db: Database, root: Path) -> dict:
    """Return a comparable, private JSON inventory. Never echo a failing input."""
    try:
        return _inventory(db, root)
    except Exception:
        # Driver, archive, filesystem and domain diagnostics may contain private data.
        raise ValueError("INVENTORY_MISMATCH") from None
