"""Coordinate pure computation and committed PostgreSQL stage transitions."""

from busconfig.domain.serialization import canonical_json
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.persistence import transactions as tx
from busconfig.persistence.evidence import RevisionEvidence
from busconfig.persistence.records import Conflict, Missing
from busconfig.settings import Settings
from busconfig.workflow import advice, jobs, stages, telemetry
from busconfig.workflow.records import Cancel, Checkpoint

_ERRORS = frozenset(
    {
        "MISSING_INPUT",
        "STORAGE_ERROR",
        "PROCESSING_ERROR",
        "INVALID_DOCUMENT",
        "WORKBOOK_POLICY_CHANGED",
        "WORKBOOK_READER_CHANGED",
        "WORKER_ERROR",
        "INPUT_MISMATCH",
        "EVIDENCE_MISMATCH",
        "UNVERIFIED_REVIEW",
        "ARTIFACT_TOO_LARGE",
        "ARTIFACT_MISMATCH",
        "CHECKPOINT_MISMATCH",
        "VERSION_MISMATCH",
        "STALE_REVISION",
        "STALE_GENERATION",
        "IDEMPOTENCY_CONFLICT",
        "INVALID_REFERENCE",
        "IDENTITY_CONFLICT",
        "KNOWLEDGE_CONTENT_CONFLICT",
        "KNOWLEDGE_REVIEW_REQUIRED",
        "REPORT_HASH_MISMATCH",
    }
)


def model_sample(attempt, output):
    """Project a single dispatched assessment, including transport failures."""
    if (
        attempt.stage != "ASSESS"
        or output.stage != attempt.stage
        or output.run_id != attempt.run_id
        or output.attempt_id != attempt.attempt_id
        or output.input_hash != attempt.input_hash
        or not output.advice
        or not (report := output.advice.telemetry)
        or report.calls != 1
        or report.model_pin != attempt.model_pin
        or not telemetry.matches(attempt, output.preparation, output.advice)
    ):
        return None
    return dict(
        attempt_id=attempt.attempt_id,
        model_pin=report.model_pin,
        status=report.attempts[0].status,
        provider_input=report.provider_input,
        provider_output=report.provider_output,
        elapsed_ms=report.elapsed_ms,
        timeout_seconds=report.settings.model_timeout_seconds,
    )


class Runner:
    def __init__(self, repo, store, *, capacity=64, lease_seconds=180, settings=None):
        if not (
            type(capacity) is int
            and type(lease_seconds) is int
            and 1 <= capacity <= 1024
            and 1 <= lease_seconds <= 900
        ):
            raise ValueError("Invalid queue bounds")
        self.repo = repo
        self.store = store
        self.capacity = capacity
        self.lease_seconds = lease_seconds
        self.settings = settings or Settings()
        self.model = advice.bounded(self.settings)

    def enqueue(self, request, *, server_budgets=False):
        return jobs.enqueue(
            self.repo.db,
            request,
            self.capacity,
            advice.pin(self.model),
            server_budgets=server_budgets,
        )

    def claim(self, *, include_failure=False):
        return jobs.claim(self.repo.db, self.lease_seconds, include_failure=include_failure)

    def status(self, run_id):
        with self.repo.db.connect() as c:
            return jobs.status(c, run_id)

    def cancel(self, run_id, actor, key):
        Cancel(run_id=run_id, actor=actor, key=key)
        return jobs.cancel(self.repo.db, run_id, actor, key)

    def _check(self, attempt):
        with self.repo.db.connect() as c:
            jobs.verify(c, attempt)

    def process(self, attempt):
        self._check(attempt)
        request = attempt.request
        tx.check_expected(jobs.mutation(attempt.run_id, request), self.repo.state(request.order_id))
        output = stages.process(self.repo, self.store, attempt)
        if attempt.stage == "ASSESS" and attempt.model_pin:
            self._check(attempt)
            comparison = advice.advise(self.model, attempt.model_pin, output.preparation)
            bound = telemetry.bind(attempt, output.preparation, comparison)
            output = output.model_copy(update={"advice": bound})
        return output

    def _record_late(self, attempt):
        with self.repo.db.connect() as c:
            c.execute(
                """UPDATE workflow_run SET stale_responses=stale_responses+1
                WHERE id=%s AND EXISTS (SELECT 1 FROM workflow_attempt
                      WHERE token=%s AND run_id=%s)""",
                (attempt.run_id, attempt.token, attempt.run_id),
            )

    def _attach(self, attempt, output, code):
        if output is None:
            with tx.transaction(self.repo.db) as c:
                jobs.verify(c, attempt, lock=True, version_failure=code == "VERSION_MISMATCH")
                jobs.finish(c, attempt, None, code=code)
            return
        self._check(attempt)
        output = Checkpoint.model_validate(output)
        if (
            output.run_id != attempt.run_id
            or output.stage != attempt.stage
            or output.attempt_id != attempt.attempt_id
            or output.input_hash != attempt.input_hash
        ):
            raise Conflict("CHECKPOINT_MISMATCH")
        stages.check_output(self.repo, self.store, attempt, output)
        digest = self.store.put(canonical_json(output))
        if attempt.stage != "VALIDATE":
            with tx.transaction(self.repo.db) as c:
                jobs.verify(c, attempt, lock=True)
                failure = (
                    output.advice.failure if output.stage == "ASSESS" and output.advice else None
                )
                jobs.finish(c, attempt, digest, model_error=failure)
            return
        draft = stages.to_draft(output)
        proof = RevisionEvidence.from_draft(draft)
        command = jobs.mutation(attempt.run_id, attempt.request)
        result = stages.summary(draft)
        with self.repo.publishing(
            command, draft.decision, report=draft.validation, evidence=proof
        ) as (c, _):
            jobs.verify(c, attempt, lock=True)
            jobs.finish(c, attempt, digest, result=result)

    def finish(self, attempt, output):
        try:
            self._attach(attempt, output, None)
        except Conflict as exc:
            if str(exc) == "STALE_ATTEMPT":
                self._record_late(attempt)
            raise

    def fail(self, attempt, code):
        try:
            self._attach(attempt, None, code if code in _ERRORS else "WORKER_ERROR")
        except Conflict as exc:
            if str(exc) == "STALE_ATTEMPT":
                self._record_late(attempt)
            raise

    def run_once(self):
        attempt = self.claim()
        if not attempt:
            return False
        self.execute(attempt)
        return True

    def execute(self, attempt):
        """Return optional model diagnostics only after a discarded stage result."""
        output = None
        try:
            try:
                output = self.process(attempt)
            except Conflict as exc:
                if str(exc) == "STALE_ATTEMPT":
                    self._record_late(attempt)
                    return
                raise
            self.finish(attempt, output)
            return
        except Conflict as exc:
            code = str(exc)
            if code == "STALE_ATTEMPT":
                # finish already recorded the stale response. Diagnostics must
                # never retry, attach or change that transaction's outcome.
                try:
                    return model_sample(attempt, output) if output is not None else None
                except Exception:
                    return None
        except Missing:
            code = "MISSING_INPUT"
        except OSError:
            code = "STORAGE_ERROR"
        except ArchiveGuardError:
            code = "INVALID_DOCUMENT"
        except (ValueError, OverflowError, RecursionError, TypeError):
            code = "PROCESSING_ERROR"
        except Exception:
            # Stage exceptions may contain source or transport details.
            # Failure of the database write itself propagates for lease recovery.
            code = "WORKER_ERROR"
        try:
            self.fail(attempt, code)
        except Conflict as exc:
            if str(exc) != "STALE_ATTEMPT":
                raise
