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


def test_measurement_requires_dispatch(monkeypatch, tmp_path):
    from types import SimpleNamespace

    import httpx

    from busconfig.domain.serialization import canonical_hash
    from busconfig.models import client, endpoint
    from scripts import check_worker_advice

    clock = SimpleNamespace(seconds=0.0)
    clock.monotonic = lambda: clock.seconds
    monkeypatch.setattr(client, "time", clock)
    monkeypatch.setattr(endpoint, "time", clock)
    settings = Settings(
        model_mode="http", model_name=SERVED, model_base_url="http://127.0.0.1:18193/v1"
    )
    monkeypatch.setattr(check_worker_advice, "load_settings", lambda: settings)
    calls = []

    def measure(*_):
        clock.seconds = 31.0
        return 3, canonical_hash("preflight")

    def transport(request):
        calls.append(request.url.path)
        return httpx.Response(503)

    monkeypatch.setattr(endpoint.Endpoint, "measure", measure)
    monkeypatch.setattr(
        endpoint.Endpoint,
        "connection",
        lambda self: httpx.Client(base_url=self.root, transport=httpx.MockTransport(transport)),
    )
    with pytest.raises(AssertionError, match="NO_INFERENCE_DISPATCH"):
        check_worker_advice.measure(tmp_path)
    assert not calls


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
        trace = stage.advice.telemetry
        assert trace.model_pin == run.model_pin and trace.blocked == 1
        assert not trace.calls and trace.attempts[0].local_input is None
        assert trace.attempts[0].status == "MODEL_UNAVAILABLE"
        assert "private" not in stage.advice.model_dump_json()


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


@pytest.mark.parametrize(("elapsed", "status"), [(2.5, "INVALID_SCHEMA"), (30, "MODEL_TIMEOUT")])
def test_cancelled_worker_diagnostic_distinguishes_an_expired_reply(
    complete, monkeypatch, capsys, elapsed, status
):
    import json
    from contextlib import nullcontext
    from types import SimpleNamespace

    from busconfig.domain.serialization import canonical_hash
    from busconfig.models import client
    from busconfig.models.endpoint import Endpoint, Reply
    from busconfig.workflow import worker

    base, request = complete
    settings = Settings(
        data_dir=base.store.root,
        model_mode="http",
        model_name=SERVED,
        model_base_url="http://127.0.0.1:18193/v1",
    )
    runner = Runner(base.repo, base.store, settings=settings)
    run = runner.enqueue(request)
    assert runner.run_once()
    clock = SimpleNamespace(seconds=0.0)
    clock.monotonic = lambda: clock.seconds
    cancellations = []

    def infer(*_, dispatched):
        dispatched()
        cancellations.append(base.cancel(run.run_id, "operator", "cancel"))
        clock.seconds = elapsed
        return Reply("private invalid response", 30, 5)

    monkeypatch.setattr(client, "time", clock)
    monkeypatch.setattr(Endpoint, "connection", lambda self: nullcontext())
    monkeypatch.setattr(Endpoint, "measure", lambda *_: (30, canonical_hash("input")))
    monkeypatch.setattr(Endpoint, "infer", infer)
    monkeypatch.setattr(worker.Database, "from_env", lambda: base.repo.db)
    monkeypatch.setattr(worker, "load_settings", lambda: settings)
    assert worker.run_worker(once=True) == 0
    [confirmed] = cancellations
    done = base.status(run.run_id)
    assert done.status == "CANCELLED" and done.stale_responses == 1
    assert confirmed.stale_responses == 0 and done.attempts == confirmed.attempts
    attempt = done.attempts[-1]
    assert attempt.outcome == "CANCELLED" and attempt.finished_at < attempt.lease_until
    assert not attempt.output_hash and not done.result_revision_id
    assert len(base.repo.events(request.order_id)) == 1

    stdout, stderr = capsys.readouterr()
    assert not stderr and "private" not in stdout
    result = json.loads(stdout)
    assert result["status"] == "CANCELLED" and result["run_id"] == run.run_id
    sample = result["model_sample"]
    assert sample == dict(
        attempt_id=attempt.attempt_id,
        model_pin=run.model_pin,
        status=status,
        provider_input=30,
        provider_output=5,
        elapsed_ms=elapsed * 1000,
        timeout_seconds=30,
    )
    from scripts.drill_worker import _verify_sample
    from scripts.release_files import ReleaseError

    active = attempt.model_dump(mode="json")
    usage = {"prompt_tokens": 30, "completion_tokens": 5}
    if status == "MODEL_TIMEOUT":
        with pytest.raises(ReleaseError):
            _verify_sample(sample, active, run.model_pin, usage)
    else:
        _verify_sample(sample, active, run.model_pin, usage)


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


@pytest.mark.parametrize("reject", [False, True])
def test_reclaimed_assessment_keeps_only_current_attempt_after_restart(
    complete, db, monkeypatch, reject
):
    import json
    from contextlib import nullcontext

    from busconfig.domain.serialization import canonical_hash, canonical_json
    from busconfig.models.endpoint import Endpoint, Reply
    from busconfig.persistence.records import Conflict
    from busconfig.workflow.files import BlobStore
    from tests.integration.test_workflow_api import expire

    base, request = complete
    settings = Settings(
        model_mode="http", model_name=SERVED, model_base_url="http://127.0.0.1:18193/v1"
    )
    runner = Runner(base.repo, base.store, settings=settings)
    state = runner.enqueue(request)
    assert runner.run_once()
    response = json.dumps(
        dict(
            function_id="F-LEVEL",
            comparisons=[
                dict(
                    candidate_config_revision_id="LEVEL-A.1",
                    recommendation="SUPPORT",
                    findings=[dict(requirement="R1", outcome="AGREEMENT", evidence=["O1", "D1"])],
                )
            ],
        )
    )
    calls = []

    def infer(*_, dispatched):
        dispatched()
        calls.append(True)
        if len(calls) == 1:
            return Reply("private stale reply", 30, 5)
        return Reply("malformed" if reject else response, 30, None)

    monkeypatch.setattr(Endpoint, "connection", lambda self: nullcontext())
    monkeypatch.setattr(Endpoint, "measure", lambda *_: (30, canonical_hash("input")))
    monkeypatch.setattr(Endpoint, "infer", infer)

    old = runner.claim()
    assert old.stage == "ASSESS"
    abandoned = runner.process(old)
    expire(db, old)
    latest = runner.claim()
    assert latest.stage == "ASSESS" and latest.number == 2
    with pytest.raises(Conflict, match="STALE_ATTEMPT"):
        runner.finish(old, abandoned)
    result = runner.process(latest)
    mixed = result.model_copy(update={"advice": abandoned.advice})
    with pytest.raises(Conflict, match="CHECKPOINT_MISMATCH"):
        runner.finish(latest, mixed)
    runner.finish(latest, result)
    reopened = Runner(base.repo, BlobStore(base.store.root))
    done = execute_run(reopened, request)
    assert done.run_id == state.run_id and done.status == "SUCCEEDED"
    assert len(calls) == 2 and done.model_failures == int(reject)
    assert done.stale_responses == 1 and not done.attempts[1].output_hash
    assert done.attempts[1].outcome == "EXPIRED"
    assert done.attempts[2].attempt_id == latest.attempt_id
    for attempt in done.attempts[2:]:
        raw = reopened.store.read(attempt.output_hash)
        checkpoint = Checkpoint.model_validate_json(raw)
        assert canonical_json(checkpoint) == raw
        assert checkpoint.advice == result.advice
        assert b"private stale reply" not in raw and b"malformed" not in raw
        assert abandoned.advice.request_id.encode() not in raw
    trace = checkpoint.advice.telemetry
    assert trace.model_pin == state.model_pin
    assert trace.calls == 1 and trace.provider_output is None
    assert trace.provider_input == trace.input_tokens == 30
    assert trace.attempts[0].status == ("INVALID_SCHEMA" if reject else "VALID_PROPOSAL")
    assert (checkpoint.advice.comparison is None) == reject
    assert b"telemetry" not in canonical_json(done)
    assert checkpoint.validation.approval_eligible
    assert dict(checkpoint.decision.payload.selections) == {"F-LEVEL": "LEVEL-A.1"}
