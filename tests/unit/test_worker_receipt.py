"""Keep late-call diagnostics separate from business state and model content."""

import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
import test_advice_telemetry as telemetry_cases

from busconfig.domain.serialization import canonical_json
from busconfig.persistence.records import Conflict
from busconfig.workflow import telemetry, worker
from scripts import drill_checkpoint

profile = telemetry_cases.profile
assessment = telemetry_cases.assessment


def expected(attempt, output):
    return dict(
        attempt_id=attempt.attempt_id,
        model_pin=attempt.model_pin,
        status="VALID_PROPOSAL",
        provider_input=23,
        provider_output=3,
        elapsed_ms=output.advice.telemetry.elapsed_ms,
        timeout_seconds=30.0,
    )


def test_worker_only_reports_the_bound_sample_after_stale_finish(assessment, monkeypatch):
    runner, attempt, output = assessment
    record = SimpleNamespace(attempt_id=attempt.attempt_id, outcome="CANCELLED", error_code=None)
    runner.status = Mock(return_value=SimpleNamespace(attempts=[record]))
    runner.claim = Mock(return_value=attempt)
    runner._record_late = Mock()
    runner._attach = Mock(side_effect=Conflict("STALE_ATTEMPT"))
    runner.process = Mock(return_value=output)
    original = dict(run_id="trial", stage="ASSESS", attempt=1, status="CANCELLED", error_code=None)
    assert worker._order_step(runner) == {**original, "model_sample": expected(attempt, output)}
    runner._record_late.assert_called_once_with(attempt)
    with monkeypatch.context() as patch:
        patch.setattr(telemetry, "matches", Mock(side_effect=RuntimeError("private diagnostic")))
        assert worker._order_step(runner) == original
        assert runner.run_once() is True
        assert runner._record_late.call_count == 3

    runner.process.return_value = output.model_copy(update={"attempt_id": "other"})
    assert worker._order_step(runner) == original
    wrong = output.advice.model_copy(update={"attempt_binding": "0" * 64})
    runner.process.return_value = output.model_copy(update={"advice": wrong})
    assert worker._order_step(runner) == original
    runner.process.side_effect = Conflict("STALE_ATTEMPT")
    assert worker._order_step(runner) == original
    runner.process.side_effect = OSError("private")
    assert worker._order_step(runner) == original
    runner.process = Mock(return_value=output)
    runner._attach = Mock()
    record.outcome = "SUCCEEDED"
    assert worker._order_step(runner) == {**original, "status": "QUEUED"}
    assert runner.run_once() is True


@pytest.mark.parametrize("forged", [False, True])
def test_locked_checkpoint_requires_binding_to_the_active_attempt(
    assessment, monkeypatch, capsys, forged
):
    runner, attempt, output = assessment
    row = dict(
        run_id=attempt.run_id,
        attempt_id=attempt.attempt_id,
        input_hash=attempt.input_hash,
        token=uuid4() if forged else attempt.token,
        model_pin=attempt.model_pin,
        stage=attempt.stage,
    )
    connection = Mock()
    connection.execute.return_value.fetchone.return_value = row
    database = Mock()
    database.connect.return_value = nullcontext(connection)
    monkeypatch.setattr(drill_checkpoint.Database, "from_env", lambda: database)
    monkeypatch.setattr(drill_checkpoint, "DATA", runner.store.root)
    monkeypatch.setattr(
        drill_checkpoint, "sleep", lambda _: runner.store.put(canonical_json(output))
    )
    monkeypatch.setattr(drill_checkpoint, "select", Mock(select=Mock(return_value=([1], [], []))))
    monkeypatch.setattr(
        drill_checkpoint, "sys", Mock(stdin=Mock(readline=Mock(return_value="done\n")))
    )
    code = drill_checkpoint.observe(attempt.run_id, attempt.attempt_id)
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "locked"
    if forged:
        assert code == 1 and len(lines) == 1
    else:
        assert code == 0 and len(lines) == 2
        assert json.loads(lines[1]) == dict(
            digest=runner.store.put(canonical_json(output)),
            advice="VALID_PROPOSAL",
            model_sample=expected(attempt, output),
        )
