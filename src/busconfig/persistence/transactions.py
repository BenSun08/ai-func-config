"""Primitives shared by the writers. A caller holds the root until context exit."""

from contextlib import contextmanager

import psycopg

from busconfig.domain.contracts import (
    DecisionPayload,
    DecisionRevision,
    OrderSnapshot,
    ValidationReport,
)
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.persistence.records import Conflict, Event, Missing, Mutation, OrderState


def require(cursor):
    row = cursor.fetchone()
    if row is None:
        raise Missing("NOT_FOUND")
    return row


def state(connection, order_id: str, *, lock=False) -> OrderState:
    query = """SELECT id AS order_id, input_generation,
                    working_decision_revision_id AS working_revision_id,
                    approved_decision_revision_id AS approved_revision_id
             FROM order_root WHERE id=%s"""
    if lock:
        query += " FOR UPDATE"
    return OrderState(**require(connection.execute(query, (order_id,))))


def snapshot(connection, order_id, generation):
    row = require(
        connection.execute(
            "SELECT body FROM order_snapshot WHERE order_id=%s AND input_generation=%s",
            (order_id, generation),
        )
    )
    return OrderSnapshot.model_validate_json(row["body"])


def revision(connection, revision_id):
    row = require(
        connection.execute(
            "SELECT payload, payload_hash FROM decision_revision WHERE id=%s", (revision_id,)
        )
    )
    return DecisionRevision(
        decision_revision_id=revision_id,
        payload=DecisionPayload.model_validate_json(row["payload"]),
        payload_hash=row["payload_hash"],
    )


def event(row) -> Event:
    return Event(
        row["sequence"],
        Mutation.model_validate_json(row["request_body"]),
        row["input_generation"],
        row["decision_revision_id"],
        row["occurred_at"],
    )


def clarification(connection, order_id: str, generation: int) -> Mutation | None:
    """Only CLARIFY advances a generation on behalf of an accepted review."""
    row = connection.execute(
        """SELECT * FROM change_event WHERE order_id=%s AND input_generation=%s
           AND action='CLARIFY' ORDER BY sequence DESC LIMIT 1""",
        (order_id, generation),
    ).fetchone()
    return event(row).request if row else None


def prior(connection, command: Mutation) -> Event | None:
    row = connection.execute(
        """SELECT * FROM change_event WHERE order_id=%s AND action=%s AND idempotency_key=%s""",
        (command.order_id, command.action, command.key),
    ).fetchone()
    if row is None:
        return None
    if row["request_hash"] != canonical_hash(command):
        raise Conflict("IDEMPOTENCY_CONFLICT")
    return event(row)


def record(connection, command: Mutation, generation: int, revision_id: str | None):
    connection.execute(
        """INSERT INTO change_event (order_id,action,idempotency_key,request_hash,request_body,
                                     input_generation,decision_revision_id)
           VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (
            command.order_id,
            command.action,
            command.key,
            canonical_hash(command),
            canonical_json(command),
            generation,
            revision_id,
        ),
    )


def check_expected(command: Mutation, current: OrderState):
    if current.input_generation != command.expected_generation:
        raise Conflict("STALE_GENERATION")
    if current.working_revision_id != command.expected_revision_id:
        raise Conflict("STALE_REVISION")


@contextmanager
def transaction(db):
    """Translate only expected conflicts, after rollback. Preserve operational failures."""
    try:
        with db.connect() as connection:
            yield connection
    except psycopg.errors.ForeignKeyViolation:
        raise Conflict("INVALID_REFERENCE") from None
    except psycopg.errors.UniqueViolation:
        raise Conflict("IDENTITY_CONFLICT") from None


@contextmanager
def locked(db, command: Mutation):
    with transaction(db) as connection:
        current = state(connection, command.order_id, lock=True)
        earlier = prior(connection, command)
        if earlier is None:
            check_expected(command, current)
        yield connection, earlier


def insert_snapshot(connection, item: OrderSnapshot):
    connection.execute(
        """INSERT INTO order_snapshot (order_id,input_generation,id,body)
           VALUES (%s,%s,%s,%s)""",
        (item.order_id, item.input_generation, item.snapshot_id, canonical_json(item)),
    )


def insert_revision(connection, order_id: str, item: DecisionRevision):
    data = item.payload
    connection.execute(
        """INSERT INTO decision_revision
           (id,order_id,order_snapshot_id,input_generation,knowledge_snapshot_id,
            parent_revision_id,payload,payload_hash)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            item.decision_revision_id,
            order_id,
            data.order_snapshot_id,
            data.input_generation,
            data.knowledge_snapshot_id,
            data.parent_revision_id,
            canonical_json(data),
            item.payload_hash,
        ),
    )
    if data.selections:
        connection.execute(
            """INSERT INTO selection
               SELECT %s,%s,* FROM unnest(%s::text[],%s::text[])""",
            (
                item.decision_revision_id,
                data.knowledge_snapshot_id,
                list(data.selections),
                list(data.selections.values()),
            ),
        )


def insert_report(connection, report):
    body = canonical_json(report.model_dump(mode="json", exclude={"report_hash"}))
    connection.execute(
        """INSERT INTO validation_report
           (report_id, decision_revision_id, payload_hash, report_hash, eligible, body)
           VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(report_hash) DO NOTHING""",
        (
            report.report_id,
            report.decision_revision_id,
            report.payload_hash,
            report.report_hash,
            report.approval_eligible,
            body,
        ),
    )
    connection.execute(
        "DELETE FROM validation_job WHERE decision_revision_id=%s", (report.decision_revision_id,)
    )


def report(connection, revision_id, report_hash=None):
    query = "SELECT body,report_hash FROM validation_report WHERE decision_revision_id=%s"
    args = [revision_id]
    if report_hash is not None:
        query += " AND report_hash=%s"
        args.append(report_hash)
    row = require(connection.execute(query + " ORDER BY sequence DESC LIMIT 1", args))
    item = ValidationReport.model_validate_json(row["body"])
    if item.report_hash != row["report_hash"]:
        raise Conflict("REPORT_HASH_MISMATCH")
    return item
