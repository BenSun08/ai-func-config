"""Use a bounded row lock to observe the worker's real file-before-commit window."""

import json
import re
import select
import sys
from time import monotonic, sleep
from types import SimpleNamespace

from busconfig.operations.config import DATA
from busconfig.persistence.migrate import Database
from busconfig.workflow.files import BlobStore
from busconfig.workflow.records import Checkpoint
from busconfig.workflow.runner import model_sample


def observe(run, attempt):
    store = BlobStore(DATA)
    with Database.from_env().connect() as c:
        row = c.execute(
            """
            SELECT a.run_id, a.attempt_id::text, a.stage, a.input_hash, a.token, w.model_pin
            FROM workflow_run w JOIN workflow_attempt a
               ON a.token=w.lease_token AND a.run_id=w.id AND a.number=w.attempt
            WHERE w.id=%s AND w.status='RUNNING' AND w.stage='ASSESS'
               AND a.outcome='RUNNING' AND a.stage=w.stage AND a.attempt_id=%s
               AND w.lease_until > clock_timestamp() FOR UPDATE OF w
        """,
            (run, attempt),
        ).fetchone()
        if not row:
            return 1
        known = set(store.directory.iterdir())
        print("locked", flush=True)
        end = monotonic() + 38
        while monotonic() < end:
            for path in set(store.directory.iterdir()) - known:
                if not re.fullmatch("[a-f0-9]{64}", path.name):
                    continue
                digest = "sha256:" + path.name
                saved = Checkpoint.model_validate_json(store.read(digest))
                sample = model_sample(SimpleNamespace(**row), saved)
                if sample:
                    receipt = dict(digest=digest, advice=sample["status"], model_sample=sample)
                    print(json.dumps(receipt), flush=True)
                    if (
                        select.select([sys.stdin], [], [], 10)[0]
                        and sys.stdin.readline() == "done\n"
                    ):
                        return 0
                    return 1
                return 1
            sleep(0.02)
    return 1


if __name__ == "__main__":
    try:
        code = observe(*sys.argv[1:])
    except Exception:
        code = 1
    raise SystemExit(code)
