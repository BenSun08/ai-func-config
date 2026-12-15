"""Consume export jobs without a model, planner, input refresh or approval write."""

from busconfig.export import jobs
from busconfig.export.integrity import package, reopen
from busconfig.export.report import Projection
from busconfig.export.snapshot import resolve
from busconfig.export.text import physical
from busconfig.export.workbook import receipt
from busconfig.persistence import transactions as tx
from busconfig.persistence.exports import object_name
from busconfig.persistence.records import Conflict, Missing
from busconfig.workflow.files import digest

_SAFE = {
    "STALE_GENERATION",
    "STALE_REVISION",
    "STALE_VALIDATION",
    "STALE_PAYLOAD",
    "CURRENT_REVISION",
    "APPROVAL_REQUIRED",
    "EXPORT_REQUEST_MISMATCH",
    "STALE_ATTEMPT",
    "WORKBOOK_LIMIT",
    "WORKBOOK_MISMATCH",
    "MANIFEST_MISMATCH",
    "UNKNOWN_EVIDENCE",
    "ARTIFACT_MISMATCH",
    "ARTIFACT_TOO_LARGE",
    "EVIDENCE_MISMATCH",
    "SELECTION_MISMATCH",
}


class ExportWorker:
    def __init__(self, repo, store, *, lease_seconds=180):
        if type(lease_seconds) is not int or not 1 <= lease_seconds <= 900:
            raise ValueError("Invalid export lease")
        self.repo = repo
        self.store = store
        self.seconds = lease_seconds

    def claim(self):
        return jobs.claim(self.repo.db, self.seconds)

    def _project(self, attempt):
        ident, command = jobs.read_request(self.repo.db, attempt)
        decision = self.repo.revision(ident)
        report = self.repo.report(ident, command.validation_hash)
        snapshot = resolve(self.repo, decision, report, command.kind, command.scope)
        if command != snapshot.request:
            raise Conflict("EXPORT_REQUEST_MISMATCH")
        view = Projection(snapshot).build()
        return view, physical(view)

    def process(self, attempt):
        view, matrices = self._project(attempt)
        return package(view, matrices)

    def finish(self, attempt, data: bytes):
        # The computation result is not an authorization. Rebuild from the
        # immutable request, then check the actual private object before CAS.
        view, matrices = self._project(attempt)
        expected = package(view, matrices)
        if data != expected:
            raise Conflict("WORKBOOK_MISMATCH")
        pin = self.store.put(data)
        if pin != digest(expected):
            raise Conflict("ARTIFACT_MISMATCH")
        reopen(self.store.read(pin), expected, view, matrices)
        manifest = receipt(view.snapshot, data, object_name(pin))
        with tx.transaction(self.repo.db) as c:
            view.snapshot.check_current_scope(c)
            return jobs.finish(c, attempt, manifest=manifest)

    def execute(self, attempt):
        try:
            return self.finish(attempt, self.process(attempt))
        except Conflict as exc:
            code = str(exc) if str(exc) in _SAFE else "EXPORT_REJECTED"
        except Missing:
            code = "MISSING_INPUT"
        except OSError:
            code = "STORAGE_ERROR"
        except Exception:
            code = "EXPORT_ERROR"
        if code != "STALE_ATTEMPT":
            try:
                with tx.transaction(self.repo.db) as c:
                    return jobs.finish(c, attempt, error=code)
            except Conflict as exc:
                if str(exc) != "STALE_ATTEMPT":
                    raise
        return jobs.Outcome(attempt.export_id, "EXPIRED", attempt.number, "STALE_ATTEMPT")

    def run_once(self):
        attempt = self.claim()
        if isinstance(attempt, jobs.Attempt):
            return self.execute(attempt)
        return attempt
