"""Consume one durable order stage or verified workbook export at a time."""

import json
import signal
import sys
import threading
import time
from dataclasses import asdict

import psycopg

from busconfig.export.jobs import export_first
from busconfig.export.worker import ExportWorker
from busconfig.persistence.migrate import Database, SchemaError, check_current
from busconfig.persistence.records import Conflict
from busconfig.persistence.repository import PostgresRepository
from busconfig.settings import load_settings
from busconfig.workflow.files import BlobStore
from busconfig.workflow.records import STAGES, ClaimFailure
from busconfig.workflow.runner import Runner


def _attempt_result(attempt, run):
    """Another worker may already have processed later stages."""
    if isinstance(attempt, ClaimFailure):
        return run.status, run.error_code
    record = next((a for a in run.attempts if a.attempt_id == attempt.attempt_id), None)
    if record is None:
        raise Conflict("ATTEMPT_NOT_FOUND")
    if record.outcome in ("RUNNING", "EXPIRED"):
        # execute returned without committing. The next claimant records
        # EXPIRED in storage. A cancellation has its own terminal outcome.
        return "EXPIRED", "STALE_ATTEMPT"
    if record.outcome == "SUCCEEDED":
        return (run.status if attempt.stage == STAGES[-1] else "QUEUED"), None
    return record.outcome, record.error_code


def _order_step(runner):
    attempt = runner.claim(include_failure=True)
    if attempt is None:
        return None
    sample = None if isinstance(attempt, ClaimFailure) else runner.execute(attempt)
    status, error_code = _attempt_result(attempt, runner.status(attempt.run_id))
    result = dict(
        run_id=attempt.run_id,
        stage=attempt.stage,
        attempt=None if isinstance(attempt, ClaimFailure) else attempt.number,
        status=status,
        error_code=error_code,
    )
    if sample is not None:
        result["model_sample"] = sample
    return result


def _step(runner, exporter):
    # Claim from the older queue first. If another process got that job,
    # try the second queue in this iteration before reporting IDLE.
    first = export_first(runner.repo.db)
    for is_export in (first, not first):
        if is_export:
            if outcome := exporter.run_once():
                return dict(stage="EXPORT", **asdict(outcome))
        elif order := _order_step(runner):
            return order
    return None


def run_worker(*, once=False, drain=False):
    # As PID 1 the continuous worker must explicitly handle a normal Compose stop.
    # Only set a flag here. The current lease still owns its final transaction.
    stopping = False
    previous = None

    def finish_step(signum, frame):
        nonlocal stopping
        stopping = True

    try:
        if not (once or drain) and threading.current_thread() is threading.main_thread():
            previous = signal.signal(signal.SIGTERM, finish_step)
        db = Database.from_env()
        check_current(db)
        settings = load_settings()
        runner = Runner(PostgresRepository(db), BlobStore(settings.data_dir), settings=settings)
        exporter = ExportWorker(runner.repo, runner.store, lease_seconds=runner.lease_seconds)
        failed = False
        while not stopping:
            result = _step(runner, exporter)
            if result is None:
                if once or drain:
                    print(json.dumps({"status": "IDLE"}), flush=True)
                    return 3 if failed else 0
                time.sleep(1)
                continue
            print(json.dumps(result), flush=True)
            failed |= result["status"] in ("FAILED", "EXPIRED")
            if once:
                return 3 if failed else 0
        return 0
    except KeyboardInterrupt:
        return 130
    except (psycopg.Error, SchemaError, OSError, ValueError) as exc:
        print(
            "WORKER_UNAVAILABLE: check database, schema, data directory and settings.",
            file=sys.stderr,
        )
        return 2 if isinstance(exc, ValueError) and not isinstance(exc, Conflict) else 3
    finally:
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)
