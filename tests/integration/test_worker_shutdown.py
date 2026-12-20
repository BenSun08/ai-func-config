"""A maintenance stop completes the current stage and does not claim the next one."""

import json
import os
import subprocess
import sys

import pytest

from tests.workflow_cases import setup_run


@pytest.mark.parametrize("active", [True, False])
def test_worker_finishes_the_current_step_before_sigterm_exit(
    db, release, native_bundle, load_case, tmp_path, active
):
    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path)
    if active:
        run = runner.enqueue(request)
    # Send SIGTERM only to this disposable CLI subprocess, during computation or idle.
    script = """
import os
import signal
from busconfig.cli import main
from busconfig.persistence.migrate import Database
from busconfig.workflow import worker
from tests.postgres import _test_database_url
db=Database(_test_database_url(),os.environ['TEST_SCHEMA'])
Database.from_env=classmethod(lambda cls:db)
previous=signal.getsignal(signal.SIGTERM)
if os.environ['TEST_ACTIVE']=='1':
    process=worker.Runner.process
    def intercept(self,attempt):
        result=process(self,attempt)
        assert attempt.stage=='INGEST'
        signal.raise_signal(signal.SIGTERM)
        return result
    worker.Runner.process=intercept
else:
    def idle(seconds):
        signal.raise_signal(signal.SIGTERM)
    worker.time.sleep=idle
code=main(['worker'])
assert signal.getsignal(signal.SIGTERM)==previous
raise SystemExit(code)
"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("BUSCONFIG_")}
    env.update(
        BUSCONFIG_TEST_DATABASE_URL=db.url,
        TEST_SCHEMA=db.schema,
        TEST_ACTIVE=str(int(active)),
        BUSCONFIG_DATA_DIR=str(tmp_path),
        BUSCONFIG_MODEL_MODE="disabled",
    )
    completed = subprocess.run(
        [sys.executable, "-B", "-c", script], env=env, capture_output=True, text=True, timeout=40
    )
    assert completed.returncode == 0, f"worker exited with {completed.returncode}"
    assert not completed.stderr
    if active:
        result = json.loads(completed.stdout)
        assert result["stage"] == "INGEST" and result["status"] == "QUEUED"
        info = runner.status(run.run_id)
        assert info.stage == "ASSESS" and info.status == "QUEUED" and len(info.attempts) == 1
        assert info.attempts[0].outcome == "SUCCEEDED"
    else:
        assert not completed.stdout
