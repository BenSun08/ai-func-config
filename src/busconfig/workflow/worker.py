"""A durable worker with optional advisory comparison. One process handles one stage at a time."""

import json
import sys
import time

import psycopg

from busconfig.persistence.migrate import Database, SchemaError, check_current
from busconfig.persistence.records import Conflict
from busconfig.persistence.repository import PostgresRepository
from busconfig.settings import load_settings
from busconfig.workflow.files import BlobStore
from busconfig.workflow.records import ClaimFailure
from busconfig.workflow.runner import Runner


def run_worker(*, once=False, drain=False):
    try:
        db = Database.from_env()
        check_current(db)
        settings = load_settings()
        runner = Runner(PostgresRepository(db), BlobStore(settings.data_dir), settings=settings)
        failed = False
        while True:
            attempt = runner.claim(include_failure=True)
            if attempt is None:
                if once or drain:
                    print(json.dumps({"status": "IDLE"}), flush=True)
                    return 3 if failed else 0
                time.sleep(1)
                continue
            if not isinstance(attempt, ClaimFailure):
                runner.execute(attempt)
            status = runner.status(attempt.run_id)
            print(
                json.dumps(
                    dict(
                        run_id=attempt.run_id,
                        stage=attempt.stage,
                        attempt=None if isinstance(attempt, ClaimFailure) else attempt.number,
                        status=status.status,
                        error_code=status.error_code,
                    )
                ),
                flush=True,
            )
            failed |= status.status == "FAILED"
            if once:
                return 3 if failed else 0
    except KeyboardInterrupt:
        return 130
    except (psycopg.Error, SchemaError, OSError, ValueError) as exc:
        print(
            "WORKER_UNAVAILABLE: check database, schema, data directory and settings.",
            file=sys.stderr,
        )
        return 2 if isinstance(exc, ValueError) and not isinstance(exc, Conflict) else 3
