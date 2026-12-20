"""Resolve the exact domain records, relational rows and audit history for an export."""

from dataclasses import dataclass

from busconfig.domain.contracts import DecisionRevision, ExportManifest, ValidationReport
from busconfig.domain.invariants import validate_selection_rows
from busconfig.domain.serialization import canonical_json
from busconfig.persistence import transactions as tx
from busconfig.persistence.artifacts import DecisionArtifacts, load_artifacts
from busconfig.persistence.exports import ExportRequest, check_scope
from busconfig.persistence.records import Conflict, Event
from busconfig.persistence.repository import PostgresRepository


@dataclass(frozen=True)
class Snapshot:
    artifacts: DecisionArtifacts
    request: ExportRequest
    approval_event: Event | None
    run: dict | None
    retained_receipt: ExportManifest | None = None

    @property
    def title(self):
        return "APPROVED" if self.request.kind == "APPROVED" else "DRAFT — UNRESOLVED"

    def check_current_scope(self, connection):
        data = self.artifacts
        return check_scope(
            connection, data.state.order_id, data.decision.decision_revision_id, self.request
        )


def resolve(
    repo: PostgresRepository,
    decision: DecisionRevision,
    report: ValidationReport,
    kind: str,
    scope: str,
    *,
    for_read: bool = False,
) -> Snapshot:
    ident = decision.decision_revision_id
    request = ExportRequest(
        expected_generation=decision.payload.input_generation,
        payload_hash=decision.payload_hash,
        validation_hash=report.report_hash,
        kind=kind,
        scope=scope,
    )
    data = load_artifacts(repo, ident, report.report_hash)
    if canonical_json(data.decision) != canonical_json(decision):
        raise Conflict("STALE_PAYLOAD")
    if canonical_json(data.report) != canonical_json(report):
        raise Conflict("STALE_VALIDATION")
    if kind == "APPROVED" and (not data.approved or not report.approval_eligible):
        raise Conflict("APPROVAL_REQUIRED")
    with repo.db.connect() as c:
        if not for_read:
            check_scope(c, data.state.order_id, ident, request)
        rows = c.execute(
            """SELECT function_id,config_revision_id FROM selection
            WHERE decision_revision_id=%s ORDER BY function_id""",
            (ident,),
        ).fetchall()
        if validate_selection_rows(rows) != dict(decision.payload.selections):
            raise Conflict("SELECTION_MISMATCH")
        approval = None
        if kind == "APPROVED":
            approval = tx.event(
                tx.require(
                    c.execute(
                        """SELECT * FROM change_event
                WHERE decision_revision_id=%s AND action='APPROVE'""",
                        (ident,),
                    )
                )
            )
            if (
                approval.request.actor != data.approval.reviewer
                or approval.request.inputs["validation_hash"] != report.report_hash
                or approval.request.inputs["payload_hash"] != decision.payload_hash
            ):
                raise Conflict("APPROVAL_REQUIRED")
        run = c.execute(
            """SELECT id,version,model_pin,model_error_code
            FROM workflow_run WHERE result_revision_id=%s""",
            (ident,),
        ).fetchone()
    return Snapshot(data, request, approval, run)
