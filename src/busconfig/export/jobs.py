"""Claim immutable export requests and publish only under a still-current lease."""

from dataclasses import dataclass
from uuid import UUID, uuid4

from busconfig.domain.contracts import ExportManifest
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.persistence import exports
from busconfig.persistence import transactions as tx
from busconfig.persistence.records import Conflict
from busconfig.workflow.records import MAX_ATTEMPTS


@dataclass(frozen=True)
class Attempt:
    export_id: str
    number: int
    token: UUID


@dataclass(frozen=True)
class Outcome:
    export_id: str
    status: str
    attempt: int
    error_code: str | None = None


def export_first(db):
    """Choose the older ready queue, including across repeated --once processes."""
    with db.connect() as c:
        row = c.execute("""SELECT kind FROM (
        (SELECT 'order' AS kind,changed_at,id FROM workflow_run
            WHERE status='QUEUED' OR (status='RUNNING' AND lease_until<=clock_timestamp())
            ORDER BY changed_at,id LIMIT 1)
        UNION ALL
        (SELECT 'export' AS kind,changed_at,id FROM export_job
            WHERE status='QUEUED' OR (status='RUNNING' AND lease_until<=clock_timestamp())
            ORDER BY changed_at,id LIMIT 1)) ready
            ORDER BY changed_at,id LIMIT 1""").fetchone()
        return bool(row and row["kind"] == "export")


def claim(db, seconds):
    with tx.transaction(db) as c:
        row = c.execute("""SELECT j.id,j.attempt,q.version FROM export_job j
            JOIN export_request q USING(id) WHERE j.status='QUEUED' OR
            (j.status='RUNNING' AND j.lease_until<=clock_timestamp())
            ORDER BY j.changed_at,j.id LIMIT 1 FOR UPDATE OF j SKIP LOCKED""").fetchone()
        if not row:
            return None
        if row["version"] != exports.VERSION or row["attempt"] >= MAX_ATTEMPTS:
            code = "VERSION_MISMATCH" if row["version"] != exports.VERSION else "ATTEMPT_LIMIT"
            c.execute(
                """UPDATE export_job SET status='FAILED',lease_token=NULL,lease_until=NULL,
                error_code=%s,changed_at=clock_timestamp() WHERE id=%s""",
                (code, row["id"]),
            )
            return Outcome(row["id"], "FAILED", row["attempt"], code)
        token = uuid4()
        c.execute(
            """UPDATE export_job SET status='RUNNING',attempt=attempt+1,lease_token=%s,
            lease_until=clock_timestamp()+make_interval(secs=>%s),changed_at=clock_timestamp()
            WHERE id=%s""",
            (token, seconds, row["id"]),
        )
        return Attempt(row["id"], row["attempt"] + 1, token)


def read_request(db, attempt):
    with db.connect() as c:
        row = c.execute(
            """SELECT q.* FROM export_job j JOIN export_request q USING(id)
                   WHERE j.id=%s AND j.status='RUNNING' AND j.attempt=%s AND j.lease_token=%s
                   AND j.lease_until>clock_timestamp()""",
            (attempt.export_id, attempt.number, attempt.token),
        ).fetchone()
        if not row:
            raise Conflict("STALE_ATTEMPT")
        command = exports.ExportRequest(
            expected_generation=row["input_generation"],
            kind=row["kind"],
            scope=row["scope"],
            payload_hash=row["payload_hash"],
            validation_hash=row["validation_hash"],
        )
        if (
            row["version"] != exports.VERSION
            or canonical_hash((row["decision_revision_id"], command, row["actor"]))
            != row["request_hash"]
        ):
            raise Conflict("EXPORT_REQUEST_MISMATCH")
        return row["decision_revision_id"], command


def finish(c, attempt: Attempt, *, manifest: ExportManifest | None = None, error=None):
    status = "READY" if manifest else "FAILED"
    # Check the server clock after any wait for this job's row lock.
    c.execute("SELECT id FROM export_job WHERE id=%s FOR UPDATE", (attempt.export_id,))
    row = c.execute(
        """UPDATE export_job SET status=%s,lease_token=NULL,lease_until=NULL,
                    error_code=%s,file_hash=%s,manifest=%s,manifest_hash=%s,changed_at=clock_timestamp()
                WHERE id=%s AND status='RUNNING' AND attempt=%s AND lease_token=%s
                AND lease_until>clock_timestamp() RETURNING id""",
        (
            status,
            error,
            manifest.file_hash if manifest else None,
            canonical_json(manifest) if manifest else None,
            canonical_hash(manifest) if manifest else None,
            attempt.export_id,
            attempt.number,
            attempt.token,
        ),
    ).fetchone()
    if not row:
        raise Conflict("STALE_ATTEMPT")
    return Outcome(attempt.export_id, status, attempt.number, error)
