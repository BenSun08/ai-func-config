"""Enqueue an immutable workbook instruction against a validated decision."""

from typing import Annotated, Literal
from uuid import uuid4

from pydantic import Field

from busconfig.domain.contracts import Digest, DomainModel, ExportManifest
from busconfig.domain.serialization import canonical_hash
from busconfig.persistence import approvals
from busconfig.persistence import transactions as tx
from busconfig.persistence.artifacts import owner
from busconfig.persistence.records import Conflict, Missing

VERSION = "workbook-v5"
READ_VERSIONS = (VERSION, "workbook-v4", "workbook-v3", "workbook-v2", "workbook-v1")


class ExportRequest(DomainModel):
    expected_generation: Annotated[int, Field(ge=0, le=2**63 - 1)]
    payload_hash: Digest
    validation_hash: Digest
    kind: Literal["DRAFT", "APPROVED"]
    scope: Literal["CURRENT", "HISTORICAL"] = "CURRENT"


def _active(c, root, revision_id, generation, validation_hash, *, reports=None):
    if root.working_revision_id != revision_id or root.input_generation != generation:
        return False
    if reports is None:
        reports = {}
    if revision_id not in reports:
        reports[revision_id] = tx.report(c, revision_id).report_hash
    return reports[revision_id] == validation_hash


def check_scope(c, order_id, revision_id, command):
    """Lock a single order, then check this exact report, historical or current."""
    root = tx.state(c, order_id, lock=True)
    decision = tx.revision(c, revision_id)
    generation = decision.payload.input_generation
    if command.expected_generation != generation:
        raise Conflict("STALE_GENERATION")
    if decision.payload_hash != command.payload_hash:
        raise Conflict("STALE_PAYLOAD")
    try:
        report = tx.report(c, revision_id, command.validation_hash)
    except Missing:
        raise Conflict("STALE_VALIDATION") from None
    if report.payload_hash != command.payload_hash:
        raise Conflict("STALE_VALIDATION")
    if command.scope == "CURRENT":
        if root.input_generation != generation:
            raise Conflict("STALE_GENERATION")
        if root.working_revision_id != revision_id:
            raise Conflict("STALE_REVISION")
        if tx.report(c, revision_id).report_hash != command.validation_hash:
            raise Conflict("STALE_VALIDATION")
    elif _active(c, root, revision_id, generation, command.validation_hash):
        raise Conflict("CURRENT_REVISION")
    if command.kind == "APPROVED":
        try:
            approved = approvals.get(c, revision_id)
        except Missing:
            raise Conflict("APPROVAL_REQUIRED") from None
        if (
            not report.approval_eligible
            or approved.validation_hash != command.validation_hash
            or (command.scope == "CURRENT" and approvals.current(c, order_id) != approved)
        ):
            raise Conflict("APPROVAL_REQUIRED")
    return decision.payload.knowledge_snapshot_id


def enqueue(db, revision_id, command, actor, key, capacity):
    command = ExportRequest.model_validate(command)
    fingerprint = canonical_hash((revision_id, command, actor))
    with tx.transaction(db) as c:
        order_id = owner(c, revision_id)
        tx.state(c, order_id, lock=True)
        prior = c.execute(
            """SELECT id,request_hash FROM export_request
                  WHERE order_id=%s AND idempotency_key=%s""",
            (order_id, key),
        ).fetchone()
        if prior:
            if prior["request_hash"] != fingerprint:
                raise Conflict("IDEMPOTENCY_CONFLICT")
            return status(c, prior["id"])
        pin = check_scope(c, order_id, revision_id, command)
        c.execute("SELECT pg_advisory_xact_lock(7362504,hashtext(current_schema()))")
        count = c.execute("""SELECT count(*) AS n FROM export_job
                 WHERE status IN ('QUEUED','RUNNING')""").fetchone()["n"]
        if count >= capacity:
            raise Conflict("QUEUE_FULL")
        export_id = "EX-" + uuid4().hex
        c.execute(
            """INSERT INTO export_request(id, order_id, decision_revision_id,input_generation,
           knowledge_snapshot_id,payload_hash,validation_hash,kind,scope,approval_id,
           actor,idempotency_key,request_hash,version) VALUES
           (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                export_id,
                order_id,
                revision_id,
                command.expected_generation,
                pin,
                command.payload_hash,
                command.validation_hash,
                command.kind,
                command.scope,
                revision_id if command.kind == "APPROVED" else None,
                actor,
                key,
                fingerprint,
                VERSION,
            ),
        )
        c.execute("INSERT INTO export_job(id) VALUES(%s)", (export_id,))
        return status(c, export_id)


def object_name(file_hash):
    return "objects/" + file_hash.removeprefix("sha256:")


def has_receipt(repo, manifest, scope):
    """An HTTP download may be renamed. Require an actual READY attachment."""
    with repo.db.connect() as c:
        row = c.execute(
            """SELECT 1 FROM export_request q JOIN export_job j USING(id)
            WHERE q.decision_revision_id=%s AND q.scope=%s AND q.kind=%s
              AND q.validation_hash=%s AND q.payload_hash=%s AND j.status='READY'
              AND j.manifest_hash=%s AND j.file_hash=%s LIMIT 1""",
            (
                manifest.decision_revision_id,
                scope,
                manifest.label,
                manifest.validation_hash,
                manifest.payload_hash,
                canonical_hash(manifest),
                manifest.file_hash,
            ),
        ).fetchone()
        return row is not None


def _current(c, root, job, current_approval, *, reports=None):
    """A signed copy also needs a live approval for this exact revision and report."""
    if job["kind"] == "APPROVED":
        return (
            current_approval is not None
            and job["decision_revision_id"] == current_approval.decision_revision_id
            and job["validation_hash"] == current_approval.validation_hash
            and job["input_generation"] == root.input_generation
        )
    return _active(
        c,
        root,
        job["decision_revision_id"],
        job["input_generation"],
        job["validation_hash"],
        reports=reports,
    )


def status(c, identity):
    result = tx.require(
        c.execute(
            """SELECT q.id AS export_id,q.order_id,q.decision_revision_id,
       q.input_generation,q.payload_hash,q.knowledge_snapshot_id,q.validation_hash,q.kind,
       q.scope,q.actor,q.version,q.created_at,e.status,e.attempt,e.changed_at,e.error_code,
       e.file_hash,e.manifest_hash,e.manifest
       FROM export_request q JOIN export_job e USING(id) WHERE q.id=%s""",
            (identity,),
        )
    )
    root = tx.state(c, result["order_id"])
    active = approvals.current(c, root.order_id) if result["kind"] == "APPROVED" else None
    result["current"] = _current(c, root, result, active)
    if result["manifest"] is not None:
        try:
            manifest = ExportManifest.model_validate_json(result["manifest"])
        except ValueError:
            raise Conflict("MANIFEST_MISMATCH") from None
        if (
            canonical_hash(manifest) != result["manifest_hash"]
            or manifest.label != result["kind"]
            or manifest.destination != object_name(manifest.file_hash)
            or any(
                result[field] != getattr(manifest, field)
                for field in (
                    "decision_revision_id",
                    "payload_hash",
                    "validation_hash",
                    "file_hash",
                )
            )
        ):
            raise Conflict("MANIFEST_MISMATCH")
        result["manifest"] = manifest.model_dump(mode="json")
    return result


def history(c, root, current_approval):
    rows = c.execute(
        """SELECT q.id AS export_id,q.decision_revision_id,q.kind,q.scope,q.created_at,
       q.validation_hash,q.input_generation,e.status,e.file_hash,e.error_code,e.attempt
       FROM export_request q JOIN export_job e USING(id)
       WHERE q.order_id=%s ORDER BY q.created_at DESC LIMIT 100""",
        (root.order_id,),
    ).fetchall()
    # The order view supplies the root and signature from the same read snapshot.
    reports = {}
    for item in rows:
        item["current"] = _current(c, root, item, current_approval, reports=reports)
    return rows
