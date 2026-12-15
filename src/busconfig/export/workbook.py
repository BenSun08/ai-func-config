"""Create a literal workbook using only an exact persisted decision and report."""

from hashlib import sha256
from pathlib import Path

from busconfig.domain.contracts import DecisionRevision, ExportManifest, ValidationReport
from busconfig.export.layout import build_book
from busconfig.export.report import Projection
from busconfig.export.snapshot import resolve
from busconfig.export.text import physical
from busconfig.persistence.migrate import Database
from busconfig.persistence.repository import PostgresRepository


def render_workbook(
    decision: DecisionRevision,
    report: ValidationReport,
    destination: Path,
    *,
    repo: PostgresRepository | None = None,
    kind: str = "DRAFT",
    scope: str = "CURRENT",
) -> ExportManifest:
    repo = repo or PostgresRepository(Database.from_env())
    snapshot = resolve(repo, decision, report, kind, scope)
    projection = Projection(snapshot).build()
    book = build_book(projection, physical(projection))
    try:
        book.save(destination)
    finally:
        book.close()
    return ExportManifest(
        decision_revision_id=decision.decision_revision_id,
        payload_hash=decision.payload_hash,
        validation_hash=report.report_hash,
        destination=destination.name,
        label=kind,
        file_hash="sha256:" + sha256(destination.read_bytes()).hexdigest(),
    )
