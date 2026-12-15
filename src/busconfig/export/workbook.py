"""Generate from immutable domain records. Never publish an unchecked file."""

import os
import stat
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.domain.contracts import DecisionRevision, ExportManifest, ValidationReport
from busconfig.export.integrity import package, reopen
from busconfig.export.report import Projection
from busconfig.export.snapshot import Snapshot, resolve
from busconfig.export.text import physical
from busconfig.persistence.exports import has_receipt, object_name
from busconfig.persistence.migrate import Database
from busconfig.persistence.records import Conflict
from busconfig.persistence.repository import PostgresRepository
from busconfig.workflow.files import MAX_OBJECT, digest


def receipt(snapshot: Snapshot, data: bytes, name: str) -> ExportManifest:
    request = snapshot.request
    return ExportManifest(
        decision_revision_id=snapshot.artifacts.decision.decision_revision_id,
        payload_hash=request.payload_hash,
        validation_hash=request.validation_hash,
        destination=name,
        label=request.kind,
        file_hash=digest(data),
    )


def _read(path: Path):
    if path.is_symlink():
        raise Conflict("INVALID_EXPORT_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_OBJECT:
            raise Conflict("INVALID_EXPORT_FILE")
        data = stream.read(info.st_size + 1)
        if len(data) != info.st_size:
            raise Conflict("WORKBOOK_MISMATCH")
        return data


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
    if destination.is_symlink() or (destination.exists() and not destination.is_file()):
        raise Conflict("INVALID_EXPORT_PATH")
    projection = Projection(snapshot).build()
    matrices = physical(projection)
    expected = package(projection, matrices)
    with TemporaryDirectory(dir=destination.parent, prefix=".export-") as directory:
        staged = Path(directory) / "workbook.xlsx"
        with staged.open("xb") as out:
            os.fchmod(out.fileno(), 0o600)
            out.write(expected)
            out.flush()
            os.fsync(out.fileno())
        data = _read(staged)
        reopen(data, expected, projection, matrices)
        result = receipt(snapshot, data, destination.name)
        with repo.db.connect() as c:
            snapshot.check_current_scope(c)
            os.replace(staged, destination)
    return result


def verify_workbook(
    path: Path,
    decision: DecisionRevision,
    report: ValidationReport,
    manifest: ExportManifest,
    *,
    repo: PostgresRepository | None = None,
    scope: str = "CURRENT",
) -> dict:
    """Verify a saved copy at its original scope, even after the order advances."""
    repo = repo or PostgresRepository(Database.from_env())
    snapshot = resolve(repo, decision, report, manifest.label, scope, for_read=True)
    data = _read(path)
    name = path.name
    if manifest.destination == object_name(manifest.file_hash) and has_receipt(
        repo, manifest, scope
    ):
        name = manifest.destination
    if manifest != receipt(snapshot, data, name):
        raise Conflict("MANIFEST_MISMATCH")
    projection = Projection(snapshot).build()
    matrices = physical(projection)
    return reopen(data, package(projection, matrices), projection, matrices)
