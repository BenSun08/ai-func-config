"""Optional semantic comparison cannot interrupt a deterministic order."""

import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from busconfig.models.endpoint import SERVED
from busconfig.settings import Settings
from busconfig.workflow.records import Checkpoint
from busconfig.workflow.runner import Runner
from tests.workflow_cases import execute_run, setup_run


@contextmanager
def unavailable():
    calls = []
    entered, respond = threading.Event(), threading.Event()

    class Down(BaseHTTPRequestHandler):
        def do_GET(self):
            calls.append(self.path)
            entered.set()
            respond.wait(timeout=10)
            self.send_response(503)
            self.end_headers()
            self.wfile.write(b"unavailable-private-detail")

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Down) as server:
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            settings = Settings(
                model_mode="http",
                model_name=SERVED,
                model_base_url=f"http://127.0.0.1:{server.server_port}/v1",
                model_timeout_seconds=12,
            )
            yield settings, calls, entered, respond
        finally:
            respond.set()
            server.shutdown()
            thread.join(timeout=5)
            assert not thread.is_alive()


@pytest.fixture
def complete(db, release, native_bundle, load_case, tmp_path):
    return setup_run(db, release, native_bundle, load_case, tmp_path / "objects")


def test_worker_pins_model_before_io_and_keeps_deterministic_result(complete):
    base, request = complete
    with unavailable() as (settings, calls, entered, respond):
        runner = Runner(base.repo, base.store, settings=settings)
        run = runner.enqueue(request)
        assert run.model_pin and not calls
        assert runner.run_once() and not calls
        with ThreadPoolExecutor(max_workers=1) as pool:
            work = pool.submit(runner.run_once)
            try:
                assert entered.wait(timeout=10)
                state = base.status(run.run_id)
                assert state.status == "RUNNING" and state.attempts[-1].stage == "ASSESS"
                assert state.attempts[-1].outcome == "RUNNING"
            finally:
                respond.set()
            assert work.result(timeout=15)
        done = execute_run(base, request)
        assert done.model_failures == 1 and done.model_error_code == "MODEL_UNAVAILABLE"
        assert done.status == "SUCCEEDED" and done.error_code is None and calls == ["/v1/models"]
        assert "private" not in done.model_dump_json()
        assert base.repo.report(done.result_revision_id).approval_eligible
        assert dict(base.repo.revision(done.result_revision_id).payload.selections) == {
            "F-LEVEL": "LEVEL-A.1"
        }
        stage = Checkpoint.model_validate_json(base.store.read(done.attempts[1].output_hash))
        assert stage.advice.status == "MODEL_UNAVAILABLE"
        assert stage.advice.comparison is None
        assert stage.advice.packet_hash and stage.advice.function_id == "F-LEVEL"
        assert stage.advice.attempts == 1 and stage.advice.calls == 0


def test_late_model_reply_cannot_escape_cancellation(complete):
    base, request = complete
    with unavailable() as (settings, calls, entered, respond):
        runner = Runner(base.repo, base.store, settings=settings)
        run = runner.enqueue(request)
        assert runner.run_once()
        with ThreadPoolExecutor(max_workers=1) as pool:
            work = pool.submit(runner.run_once)
            try:
                assert entered.wait(timeout=10)
                assert base.cancel(run.run_id, "operator", "cancel").status == "CANCELLED"
            finally:
                respond.set()
            assert work.result(timeout=15)
        done = base.status(run.run_id)
        assert done.status == "CANCELLED" and done.stale_responses == 1
        assert not done.attempts[-1].output_hash and not done.result_revision_id
        assert len(base.repo.events(request.order_id)) == 1
        assert calls == ["/v1/models"]


def test_worker_profile_drift_never_contacts_new_endpoint(complete):
    base, request = complete
    with unavailable() as (settings, calls, _, respond):
        respond.set()
        runner = Runner(base.repo, base.store, settings=settings)
        initial = runner.enqueue(request)
        assert base.enqueue(request) == initial
        result = execute_run(base, request)
        assert result.status == "SUCCEEDED"
        assert result.model_error_code == "MODEL_PROFILE_MISMATCH" and not calls
        assert result.model_failures == 1
        child = request.model_copy(
            update={"expected_decision_revision_id": result.result_revision_id, "key": "next"}
        )
        base.enqueue(child)
        rerun = execute_run(runner, child)
        assert rerun.status == "SUCCEEDED" and rerun.model_pin is None
        assert not rerun.model_failures and not calls
