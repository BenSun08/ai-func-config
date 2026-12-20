"""Release diagnostics against the durable queues and committed synthetic evidence."""

import json
from datetime import timedelta

import pytest

from busconfig.domain.contracts import SearchBudget
from busconfig.domain.serialization import canonical_hash
from busconfig.export.worker import ExportWorker
from busconfig.persistence import exports
from busconfig.persistence.records import Conflict
from busconfig.settings import Settings
from tests.workflow_cases import execute_run, setup_run


def test_monitor_keeps_claims_private_and_does_not_recover_expired_leases(
    db, release, native_bundle, load_case, tmp_path, monkeypatch, capsys
):
    from busconfig.operations import monitor

    settings = Settings()
    runner, request = setup_run(
        db, release, native_bundle, load_case, tmp_path / "objects", order_id="private-order"
    )
    request = request.model_copy(update={"key": "private-key", "actor": "private-actor"})
    run = runner.enqueue(request)
    assert monitor.summary(db, settings)["workflow"]["queued"] == 1
    first = runner.claim()
    with db.connect() as c:
        c.execute(
            "UPDATE workflow_run SET lease_until=timestamptz 'epoch' WHERE id=%s",
            (run.run_id,),
        )

    state = monitor.summary(db, settings)
    assert state["model"] == {"mode": "disabled", "status": "disabled", "inference_calls": 0}
    assert state["workflow"]["queue_depth"] == 1
    assert state["workflow"]["running"] == state["workflow"]["expired_leases"] == 1
    assert state["workflow"]["retries"] == state["workflow"]["expired_attempts"] == 0
    assert state["recent_runs"][0]["run_id"] == run.run_id
    assert runner.status(run.run_id).attempts[0].outcome == "RUNNING"

    second = runner.claim()
    assert second.number == 2
    with pytest.raises(Conflict, match="STALE_ATTEMPT"):
        runner.fail(first, "STORAGE_ERROR")
    runner.execute(second)
    result = execute_run(runner, request)
    assert result.status == "SUCCEEDED"
    after = monitor.summary(db, settings)
    assert after["workflow"]["queue_depth"] == after["workflow"]["expired_leases"] == 0
    assert after["workflow"]["retries"] == after["workflow"]["expired_attempts"] == 1
    assert after["workflow"]["stale_responses"] == 1
    assert after["workflow"]["unresolved_functions"] == 0

    monkeypatch.setattr(monitor.Database, "from_env", classmethod(lambda cls: db))
    monkeypatch.setattr(monitor, "load_settings", lambda: settings)
    assert monitor.main(["--run-id", run.run_id]) == 0
    stdout, stderr = capsys.readouterr()
    assert not stderr
    for private in ("private-", str(first.token), first.token.hex, str(second.token), "DIAL-A"):
        assert private not in stdout
    trace = json.loads(stdout)["run"]
    assert trace["result_revision_id"] == result.result_revision_id
    assert trace["order_snapshot_id"] == load_case("complete").order_snapshot_id
    assert trace["knowledge_snapshot_id"] == release.snapshot_id
    assert trace["order_ref"] == canonical_hash(request.order_id)
    assert trace["version"] == result.version and trace["input_generation"] == 0
    assert trace["selections"] == {canonical_hash("F-LEVEL"): canonical_hash("LEVEL-A.1")}
    assert [a["attempt_id"] for a in trace["attempts"]] == [a.attempt_id for a in result.attempts]
    assert [a["stage"] for a in trace["attempts"]] == [
        "INGEST",
        "INGEST",
        "ASSESS",
        "PLAN",
        "VALIDATE",
    ]
    assert trace["attempts"][0]["outcome"] == "EXPIRED"
    for item, saved in zip(trace["attempts"], result.attempts, strict=True):
        assert item["started_at"] == saved.started_at.isoformat()
        assert item["finished_at"] == saved.finished_at.isoformat()
        elapsed = (saved.finished_at - saved.started_at) / timedelta(milliseconds=1)
        assert item["elapsed_ms"] == (elapsed if elapsed >= 0 else None)

    # Exercise both clock directions even when the database clock happens to be stable.
    before, after, *rest = result.attempts
    early = before.model_copy(update={"finished_at": before.started_at - timedelta(seconds=2)})
    late = after.model_copy(update={"finished_at": after.started_at + timedelta(microseconds=375)})
    samples = result.model_copy(update={"attempts": (early, late, *rest)})
    with monkeypatch.context() as clock:
        clock.setattr(monitor.jobs, "status", lambda *_: samples)
        adjusted = monitor.summary(db, settings, run_id=run.run_id)["run"]["attempts"]
    assert adjusted[0]["elapsed_ms"] is None
    assert adjusted[1]["elapsed_ms"] == 0.375
    assert trace["checks"]["total"] > 0
    assert not trace["check_details_truncated"]
    monkeypatch.setattr(monitor, "_DETAILS", 1)
    limited = monitor.summary(db, settings, run_id=run.run_id)["run"]
    assert limited["check_details_truncated"] and len(limited["check_details"]) == 1
    assert limited["checks"] == trace["checks"]
    assert any(
        row["config_ref"] == canonical_hash("LEVEL-A.1")
        and row["function_ref"] == canonical_hash("F-LEVEL")
        and row["outcome"] == "PASS"
        for row in trace["check_details"]
    )
    assert runner.status(run.run_id) == result


def test_monitor_counts_unknown_conflicts_and_unresolved_from_prepared_candidates(
    db, release, native_bundle, load_case, tmp_path
):
    from busconfig.operations.monitor import summary

    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path / "objects", "E19")
    result = execute_run(runner, request)
    assert result.status == "WAITING_REVIEW"
    evidence = runner.repo.evidence(result.result_revision_id)
    checks = [
        check
        for group in evidence.preparation.assessments.values()
        for candidate in group
        for check in candidate.checks
    ]
    unknown = [check for check in checks if check.outcome == "UNKNOWN"]
    conflicts = [
        check
        for check in checks
        if check.operands
        and "CONFLICT" in (check.operands.order_state, check.operands.candidate_state)
    ]
    assert conflicts and unknown
    report = summary(db, Settings(), run_id=result.run_id)
    assert report["workflow"]["unresolved_count"] == result.unresolved_count
    assert report["workflow"]["unresolved_functions"] == sum(
        a.resolution not in {"EXCLUDED", "PROPOSED"} for a in evidence.plan.assessments
    )
    assert report["workflow"]["waiting_review"] == 1
    assert report["checks"]["total"] == len(checks)
    assert report["checks"]["unknown"] == len(unknown)
    assert report["checks"]["conflicting"] == len(conflicts)
    assert report["run"]["checks"] == report["checks"]
    assert "SOURCE_CONFLICT" in report["run"]["issue_codes"]
    assert not report["run"]["selections"]
    assert "DIAL-B" not in json.dumps(report)


def test_monitor_search_limits_and_export_failure_keep_their_own_scopes(
    db, release, native_bundle, load_case, tmp_path, monkeypatch
):
    from busconfig.operations.monitor import summary

    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path / "objects")
    request = request.model_copy(update={"budget": SearchBudget(max_nodes=0)})
    result = execute_run(runner, request)
    report = runner.repo.report(result.result_revision_id)
    command = exports.ExportRequest(
        expected_generation=0,
        payload_hash=report.payload_hash,
        validation_hash=report.report_hash,
        kind="DRAFT",
    )
    item = exports.enqueue(
        db, result.result_revision_id, command, "private-actor", "private-key", 1
    )
    worker = ExportWorker(runner.repo, runner.store)
    state = summary(db, Settings())
    assert state["workflow"]["search_limits"] == result.search_limits > 0
    assert state["exports"]["queued"] == state["exports"]["queue_depth"] == 1
    old = worker.claim()
    with db.connect() as c:
        c.execute(
            "UPDATE export_job SET lease_until=timestamptz 'epoch' WHERE id=%s",
            (old.export_id,),
        )
    assert summary(db, Settings())["exports"]["expired_leases"] == 1

    def fail(_):
        raise OSError("private-path")

    monkeypatch.setattr(worker, "process", fail)
    assert worker.run_once().status == "FAILED"
    state = summary(db, Settings())
    assert state["exports"]["failed"] == state["exports"]["retries"] == 1
    assert state["workflow"]["failed"] == state["workflow"]["retries"] == 0
    assert state["recent_exports"][0]["export_id"] == item["export_id"]
    assert state["recent_exports"][0]["error_code"] == "STORAGE_ERROR"
    assert "private-" not in json.dumps(state)


def test_monitor_separates_historical_model_errors_from_current_availability(
    db, release, native_bundle, load_case, tmp_path, monkeypatch
):
    from busconfig.operations.monitor import summary
    from busconfig.workflow import advice
    from busconfig.workflow.records import Advice

    runner, request = setup_run(
        db,
        release,
        native_bundle,
        load_case,
        tmp_path / "objects",
        settings=Settings(model_mode="http", model_name="unused", model_base_url="unused"),
    )
    runs = []
    for code in ("MODEL_UNAVAILABLE", "INVALID_SCHEMA"):
        monkeypatch.setattr(advice, "advise", lambda *_: Advice(status=code))
        result = execute_run(runner, request)
        assert result.model_error_code == code
        runs.append(result.run_id)
        request = request.model_copy(
            update={"key": "again", "expected_decision_revision_id": result.result_revision_id}
        )
    state = summary(db, Settings(), run_id=runs[0])
    assert state["run"]["working_scope"] == "HISTORICAL"
    assert state["run"]["model_error_code"] == "MODEL_UNAVAILABLE"
    assert state["run"]["checks"]["total"] * 2 == state["checks"]["total"]
    assert summary(db, Settings(), run_id=runs[1])["run"]["working_scope"] == "CURRENT"
    assert state["model"]["status"] == "disabled"
    assert state["workflow"]["model_failures"] == 2
    assert state["workflow"]["model_unavailable"] == state["workflow"]["model_invalid"] == 1
    assert state["workflow"]["model_errors"] == {"INVALID_SCHEMA": 1, "MODEL_UNAVAILABLE": 1}


def test_monitor_bounds_recent_rows_without_hiding_totals_or_leaking_untrusted_errors(
    db, release, native_bundle, load_case, tmp_path, monkeypatch, capsys
):
    from busconfig.operations import monitor

    monkeypatch.setattr(monitor.Database, "from_env", classmethod(lambda cls: db))
    monkeypatch.setattr(monitor, "load_settings", Settings)
    monkeypatch.setattr(monitor, "_RECENT", 2)
    missing = "RUN-" + "0" * 32
    assert monitor.main(["--run-id", missing]) != 0
    out, err = capsys.readouterr()
    assert not err and json.loads(out) == {"error": "RUN_NOT_FOUND"}

    runner, request = setup_run(
        db, release, native_bundle, load_case, tmp_path / "objects", order_id="private-order"
    )
    for key in range(3):
        run = runner.enqueue(request.model_copy(update={"key": str(key)}))
    # A legacy or unfamiliar writer may persist an unconstrained error string.
    with db.connect() as c:
        c.execute(
            """
            UPDATE workflow_run SET status='FAILED', error_code='private-error',
                model_error_code='private-model-error', model_failures=1 WHERE id=%s
        """,
            (run.run_id,),
        )
    original = monitor.jobs.status

    def inspect(c, run_id):
        assert c.execute("SHOW transaction_read_only").fetchone()["transaction_read_only"] == "on"
        isolation = c.execute("SHOW transaction_isolation").fetchone()["transaction_isolation"]
        assert isolation == "repeatable read"
        return original(c, run_id)

    monkeypatch.setattr(monitor.jobs, "status", inspect)
    state = monitor.summary(db, Settings(), run_id=run.run_id)
    assert state["workflow"]["total"] == 3 and len(state["recent_runs"]) == 2
    assert state["workflow"]["queue_depth"] == 2
    assert state["workflow"]["failed"] == 1
    assert state["run"]["error_code"] == "OTHER"
    assert state["run"]["model_error_code"] == "MODEL_ERROR"
    assert "private-" not in json.dumps(state)


def test_monitor_preserves_initial_workflow_blockers_after_a_later_report(
    db, release, tmp_path, monkeypatch, capsys
):
    from busconfig.operations import monitor
    from tests.integration.test_allocation_clarification import BOTH
    from tests.integration.test_native_profiles import read
    from tests.integration.test_negative_activation import _relay

    def load(name):
        folder = tmp_path / "orders" / name
        folder.mkdir(parents=True)
        return read(release, *_relay(folder, BOTH + "\nprivate-clause", "v1"))

    runner, request = setup_run(db, release, tmp_path, load, tmp_path / "objects", "joint")
    result = execute_run(runner, request)
    assert result.status == "WAITING_REVIEW"
    initial = runner.repo.report(result.result_revision_id)
    codes = {issue.code for issue in initial.issues}
    assert {
        "ALLOCATION_FIELD_CONFLICT",
        "MISSING_ASSESSMENT_CONTEXT",
        "INCOMPLETE_PREPARATION",
        "RESIDUAL_DEMAND",
        "UNPARSED_REQUIREMENT",
    } <= codes
    later = initial.model_copy(update={"report_id": "later", "issues": (), "report_hash": None})
    runner.repo.attach_report(request.order_id, later)
    assert runner.repo.report(result.result_revision_id) == later

    monkeypatch.setattr(monitor.Database, "from_env", classmethod(lambda cls: db))
    monkeypatch.setattr(monitor, "load_settings", Settings)
    assert monitor.main(["--run-id", result.run_id]) == 0
    out, err = capsys.readouterr()
    assert not err and "private-clause" not in out and "F-LAMP" not in out
    assert json.loads(out)["run"]["issue_codes"] == sorted(codes)

    # An older monitor must mask all unfamiliar codes, even plausible uppercase names.
    newer = {"ALLOCATION_FIELD_CONFLICT", "RESIDUAL_DEMAND"}
    monkeypatch.setattr(monitor, "_ISSUES", monitor._ISSUES - newer)
    assert monitor.main(["--run-id", result.run_id]) == 0
    out, err = capsys.readouterr()
    assert not err and all(code not in out for code in newer)
    assert json.loads(out)["run"]["issue_codes"] == sorted((codes - newer) | {"OTHER"})
