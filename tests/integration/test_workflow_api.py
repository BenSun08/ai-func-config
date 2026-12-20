"""Durable worker acceptance on private files and a real PostgreSQL queue."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from busconfig.domain.contracts import SearchBudget
from busconfig.persistence.records import Conflict, Mutation
from busconfig.persistence.repository import PostgresRepository
from busconfig.workflow.files import BlobStore
from busconfig.workflow.runner import Runner
from tests.workflow_cases import execute_run, setup_run


@pytest.fixture
def work(db, release, native_bundle, load_case, tmp_path):
    return setup_run(db, release, native_bundle, load_case, tmp_path / "work")


def test_polling_status_does_not_hide_queued_work(db, work):
    from busconfig.workflow import jobs

    runner, request = work
    queued = runner.enqueue(request)
    # Keep a real poll open while a second connection drains the only runnable job.
    with db.connect() as reader:
        assert jobs.status(reader, queued.run_id) == queued
        attempt = runner.claim()
        assert attempt is not None and attempt.run_id == queued.run_id
        polled = jobs.status(reader, queued.run_id)
        assert polled.status == "RUNNING" and len(polled.attempts) == 1
        assert polled.stage == polled.attempts[0].stage == "INGEST"


def test_crash_after_stage_commit_does_not_duplicate_effect(db, work):
    runner, request = work
    queued = runner.enqueue(request)
    assert queued.status == "QUEUED" and queued.result_revision_id is None
    assert runner.enqueue(request) == queued
    with pytest.raises(Conflict, match="IDEMPOTENCY_CONFLICT"):
        runner.enqueue(request.model_copy(update={"actor": "someone"}))
    attempt = runner.claim()
    assert attempt.run_id == queued.run_id and attempt.stage == "INGEST"
    pending = runner.status(queued.run_id)
    assert pending.status == "RUNNING" and pending.attempts[0].outcome == "RUNNING"
    output = runner.process(attempt)
    runner.finish(attempt, output)
    # Simulate a lost reply after commit and start a fresh runner object.
    other = Runner(PostgresRepository(db), BlobStore(runner.store.root))
    with pytest.raises(Conflict, match="STALE_ATTEMPT"):
        other.finish(attempt, output)
    result = execute_run(other, request)
    assert result.status == "SUCCEEDED"
    assert [a.stage for a in result.attempts] == ["INGEST", "ASSESS", "PLAN", "VALIDATE"]
    assert all(
        a.outcome == "SUCCEEDED" and a.number == 1 and a.output_hash for a in result.attempts
    )
    assert len({a.input_hash for a in result.attempts}) == 4
    assert result == other.enqueue(request)
    assert result == runner.status(queued.run_id)
    repo = other.repo
    assert repo.state(request.order_id).working_revision_id == result.result_revision_id
    decision = repo.revision(result.result_revision_id)
    assert dict(decision.payload.selections) == {"F-LEVEL": "LEVEL-A.1"}
    assert repo.report(result.result_revision_id).approval_eligible
    assert len(repo.events(request.order_id)) == 2
    assert not other.run_once()


def expire(db, attempt):
    # A one-second offset can become a future lease after VM clock synchronization.
    with db.connect() as connection:
        changed = connection.execute(
            """UPDATE workflow_run SET lease_until=timestamptz 'epoch'
                        WHERE id=%s AND lease_token=%s""",
            (attempt.run_id, attempt.token),
        ).rowcount
        assert changed == 1


def test_lease_recovery_ignores_old_attempt(db, work):
    runner, request = work
    runner.enqueue(request)
    old = runner.claim()
    old_output = runner.process(old)
    assert runner.claim() is None
    expire(db, old)
    with pytest.raises(Conflict, match="STALE_ATTEMPT"):
        runner.finish(old, old_output)
    second = runner.claim()
    assert second.stage == old.stage and second.input_hash == old.input_hash
    assert second.number == 2 and second.token != old.token
    with pytest.raises(Conflict, match="STALE_ATTEMPT"):
        runner.finish(old, old_output)
    with pytest.raises(Conflict, match="STALE_ATTEMPT"):
        runner.fail(old, "WORKER_ERROR")
    runner.finish(second, runner.process(second))
    result = execute_run(runner, request)
    assert [a.outcome for a in result.attempts] == ["EXPIRED", *(["SUCCEEDED"] * 4)]
    assert len(runner.repo.events(request.order_id)) == 2


def claim_final(runner, request):
    runner.enqueue(request)
    for _ in range(3):
        assert runner.run_once()
    attempt = runner.claim()
    assert attempt.stage == "VALIDATE"
    return attempt, runner.process(attempt)


def test_cancel_prevents_commit(work):
    runner, request = work
    old, output = claim_final(runner, request)
    result = runner.cancel(old.run_id, "operator", "stop")
    assert result.status == "CANCELLED"
    assert result == runner.cancel(old.run_id, "operator", "stop")
    with pytest.raises(Conflict, match="STALE_ATTEMPT"):
        runner.finish(old, output)
    assert not runner.run_once()
    assert runner.repo.state(request.order_id).working_revision_id is None
    assert len(runner.repo.events(request.order_id)) == 1


def test_disk_failure_keeps_previous_artifact(work, monkeypatch):
    import os

    runner, request = work
    digest = runner.store.put(b"retained checkpoint")
    queued = runner.enqueue(request)

    published = []

    def fail(source, target, **options):
        published.append(target)
        raise OSError("storage full")

    monkeypatch.setattr(os, "link", fail)
    assert runner.run_once()
    result = runner.status(queued.run_id)
    assert result.status == "FAILED" and result.error_code == "STORAGE_ERROR"
    assert not result.attempts[-1].output_hash
    assert runner.store.read(digest) == b"retained checkpoint"
    assert len(published) == 1 and not (runner.store.directory / published[0]).exists()
    assert not list(runner.store.root.rglob("*.tmp"))
    assert runner.repo.state(request.order_id).working_revision_id is None


def test_busy_queue_bounded_and_only_one_claim(work):
    runner, request = work
    single = Runner(runner.repo, runner.store, capacity=1)
    first = single.enqueue(request)
    with pytest.raises(Conflict, match="QUEUE_FULL"):
        single.enqueue(request.model_copy(update={"key": "different"}))
    ready = Barrier(2, timeout=15)

    def claim(_):
        ready.wait()
        return single.claim()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(claim, range(2)))
    assert results.count(None) == 1
    assert next(item for item in results if item).run_id == first.run_id


def test_workflow_rejects_late_publish(work):
    runner, request = work
    attempt, prepared = claim_final(runner, request)
    updated = runner.repo.snapshot(request.order_id, 0).model_copy(update={"input_generation": 1})
    change = Mutation(
        order_id=request.order_id,
        actor="uploader",
        action="UPLOAD",
        key="reload",
        expected_generation=0,
        expected_revision_id=None,
        reason="Replace input",
        inputs={},
    )
    runner.repo.advance(change, updated)
    with pytest.raises(Conflict, match="STALE_GENERATION"):
        runner.finish(attempt, prepared)
    assert runner.repo.state(request.order_id).working_revision_id is None
    assert len(runner.repo.events(request.order_id)) == 2


def test_worker_reports_unresolved_instead_of_failure(
    db, release, native_bundle, load_case, tmp_path
):
    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path / "work", "M39-r1")
    result = execute_run(runner, request)
    assert result.status == "WAITING_REVIEW" and result.error_code is None
    assert result.unresolved_count > 0 and result.model_failures == 0
    assert not runner.repo.revision(result.result_revision_id).payload.selections
    assert not runner.repo.report(result.result_revision_id).approval_eligible


def test_expired_final_attempt_rolls_back_decision(db, work, monkeypatch):
    from busconfig.persistence import transactions as tx

    runner, request = work
    attempt, output = claim_final(runner, request)
    original = tx.record

    def interrupt(connection, *args):
        original(connection, *args)
        connection.execute(
            """UPDATE workflow_run SET lease_until=timestamptz 'epoch'
                           WHERE id=%s""",
            (attempt.run_id,),
        )

    with monkeypatch.context() as mp:
        mp.setattr(tx, "record", interrupt)
        with pytest.raises(Conflict, match="STALE_ATTEMPT"):
            runner.finish(attempt, output)
    assert runner.repo.state(request.order_id).working_revision_id is None
    assert len(runner.repo.events(request.order_id)) == 1
    expire(db, attempt)
    result = execute_run(runner, request)
    assert result.status == "SUCCEEDED" and result.attempts[-1].number == 2
    assert len(runner.repo.events(request.order_id)) == 2


def test_exhausted_attempts_fail_durably(db, work):
    runner, request = work
    queued = runner.enqueue(request)
    for number in (1, 2, 3):
        attempt = runner.claim()
        assert attempt.number == number
        expire(db, attempt)
    assert runner.claim() is None
    status = runner.status(queued.run_id)
    assert status.status == "FAILED" and status.error_code == "ATTEMPT_LIMIT"
    assert len(status.attempts) == 3 and all(a.outcome == "EXPIRED" for a in status.attempts)


def test_corrupt_input_is_not_processed(work):
    runner, request = work
    source = runner.repo.snapshot(request.order_id, 0).documents[0]
    runner.store.path(source.byte_hash).write_bytes(b"not a workbook")
    status = execute_run(runner, request)
    assert status.status == "FAILED" and status.error_code == "ARTIFACT_MISMATCH"
    assert not status.result_revision_id
    assert len(status.attempts) == 1
    assert runner.repo.state(request.order_id).working_revision_id is None


def test_blob_names_and_redirects_are_rejected(tmp_path):
    store = BlobStore(tmp_path / "private")
    outside = tmp_path / "elsewhere"
    outside.write_bytes(b"same")
    digest = store.put(b"same")
    for name in ("../elsewhere", "sha256:" + "../" * 10, "sha256:" + "0" * 65):
        with pytest.raises(ValueError):
            store.read(name)
    stored = store.path(digest)
    stored.unlink()
    stored.symlink_to(outside)
    with pytest.raises((ValueError, OSError)):
        store.read(digest)
    with pytest.raises((ValueError, OSError)):
        store.put(b"same")
    assert outside.read_bytes() == b"same"


def test_wrong_attempt_output_and_bounded_search(db, work):
    runner, request = work
    tight = request.model_copy(update={"key": "no-nodes", "budget": SearchBudget(max_nodes=0)})
    first = runner.enqueue(request)
    second = runner.enqueue(tight)
    a, b = runner.claim(), runner.claim()
    content = runner.process(a)
    assert a.run_id == first.run_id and b.run_id == second.run_id
    with pytest.raises(Conflict, match="CHECKPOINT_MISMATCH"):
        runner.finish(b, content)
    assert not runner.status(b.run_id).attempts[0].output_hash
    runner.cancel(first.run_id, "operator", "withdraw")
    runner.finish(b, runner.process(b))
    limited = execute_run(runner, tight)
    assert limited.status == "WAITING_REVIEW" and limited.search_limits > 0
    assert not runner.repo.report(limited.result_revision_id).approval_eligible
    with pytest.raises(Conflict, match="RUN_FINISHED"):
        runner.cancel(second.run_id, "operator", "late")
    with pytest.raises(Conflict, match="STALE_REVISION"):
        runner.enqueue(request.model_copy(update={"key": "third"}))


def test_reentry_verifies_checkpoint_integrity(work):
    runner, request = work
    queued = runner.enqueue(request)
    assert runner.run_once()
    checkpoint = runner.status(queued.run_id).attempts[0].output_hash
    runner.store.path(checkpoint).write_bytes(b"{}")
    result = execute_run(runner, request)
    assert result.status == "FAILED" and result.error_code == "ARTIFACT_MISMATCH"
    assert len(result.attempts) == 2 and result.attempts[1].outcome == "FAILED"
    assert runner.repo.state(request.order_id).working_revision_id is None


def test_new_worker_replays_reviewed_fact_and_choice(
    db, release, review_bundle, review_case, tmp_path
):
    from busconfig.review.service import approve_decision, clarify_fact, replace_selection
    from tests.integration.test_review_approval import request as approve
    from tests.integration.test_review_evidence import correction, fact
    from tests.integration.test_review_service import choose

    runner, request = setup_run(
        db, release, review_bundle, review_case, tmp_path / "work", "review-tag"
    )
    repo = runner.repo
    first = execute_run(runner, request)
    base = repo.revision(first.result_revision_id)
    cmd = choose(base, "WAX.1").model_copy(update={"order_id": request.order_id})
    selected = replace_selection(cmd, repo)
    again = request.model_copy(
        update={"key": "second", "expected_decision_revision_id": selected.decision_revision_id}
    )
    result = execute_run(runner, again)
    assert result.status == "SUCCEEDED"
    current = repo.revision(result.result_revision_id)
    assert dict(current.payload.selections) == {"F-TAG": "WAX.1"}
    edit = correction(current, fact(current, "socket"), "slate").model_copy(
        update={"order_id": request.order_id}
    )
    corrected = clarify_fact(edit, repo)
    third = again.model_copy(
        update={
            "key": "third",
            "expected_generation": 1,
            "expected_decision_revision_id": corrected.decision_revision_id,
        }
    )
    updated = execute_run(runner, third)
    assert updated.status == "SUCCEEDED"
    revised = repo.revision(updated.result_revision_id)
    assert dict(revised.payload.selections) == {"F-TAG": "INK.1"}
    assert revised.payload.input_generation == 1
    assert approve_decision(
        approve(repo, revised, order_id=request.order_id), repo
    ) == repo.current_approval(request.order_id)


def test_cancelled_or_expired_finals_cannot_mix_checkpoints(db, work):
    runner, request = work
    old, output = claim_final(runner, request)
    expire(db, old)
    replacement = runner.claim()
    assert replacement.input_hash == old.input_hash
    with pytest.raises(Conflict, match="CHECKPOINT_MISMATCH"):
        runner.finish(replacement, output)
    with pytest.raises(Conflict, match="STALE_ATTEMPT"):
        runner.finish(old, output)
    runner.finish(replacement, runner.process(replacement))
    result = runner.status(old.run_id)
    assert result.stale_responses == 1
    assert result.status == "SUCCEEDED"
    assert len(runner.repo.events(request.order_id)) == 2


def test_interrupted_clarification_requires_original_key(
    db, release, review_bundle, review_case, tmp_path, monkeypatch
):
    from busconfig.review.service import clarify_fact
    from tests.integration.test_review_evidence import correction, fact

    runner, request = setup_run(
        db, release, review_bundle, review_case, tmp_path / "work", "review-tag"
    )
    first = execute_run(runner, request)
    parent = runner.repo.revision(first.result_revision_id)
    change = correction(parent, fact(parent, "socket"), "slate").model_copy(
        update={"order_id": request.order_id}
    )

    def offline(*args, **kw):
        raise RuntimeError("Interrupted before publication")

    with monkeypatch.context() as mp:
        mp.setattr("busconfig.review.service.run_pipeline", offline)
        with pytest.raises(RuntimeError, match="Interrupted"):
            clarify_fact(change, runner.repo)
    resume = request.model_copy(
        update={
            "key": "resume",
            "expected_generation": 1,
            "expected_decision_revision_id": first.result_revision_id,
        }
    )
    with pytest.raises(Conflict, match="CLARIFICATION_PENDING"):
        runner.enqueue(resume)
    child = clarify_fact(change, runner.repo)
    successor = resume.model_copy(
        update={"expected_decision_revision_id": child.decision_revision_id}
    )
    assert execute_run(runner, successor).status == "SUCCEEDED"


def test_failed_stage_retains_only_typed_reason(work, monkeypatch):
    runner, request = work
    run = runner.enqueue(request)

    def unavailable(*args):
        raise RuntimeError("internal implementation detail")

    with monkeypatch.context() as mp:
        mp.setattr("busconfig.workflow.stages.process", unavailable)
        assert runner.run_once()
    result = runner.status(run.run_id)
    assert result.status == "FAILED" and result.error_code == "WORKER_ERROR"
    assert result.attempts[0].error_code == "WORKER_ERROR"
    assert "implementation" not in result.model_dump_json()
    assert len(runner.repo.events(request.order_id)) == 1


def test_worker_cli_resumes_in_new_process(db, work):
    from tests.workflow_cases import invoke_worker

    runner, request = work
    run = runner.enqueue(request)

    def invoke(flag):
        return invoke_worker(db, runner, flag)

    assert "INGEST" in invoke("--once")
    status = runner.status(run.run_id)
    assert status.stage == "ASSESS" and len(status.attempts) == 1
    assert "SUCCEEDED" in invoke("--drain")
    assert "IDLE" in invoke("--once")
    final = runner.status(run.run_id)
    assert final.status == "SUCCEEDED"
    assert [a.stage for a in final.attempts] == ["INGEST", "ASSESS", "PLAN", "VALIDATE"]
    assert len(runner.repo.events(request.order_id)) == 2
    decision = runner.repo.revision(final.result_revision_id)
    assert dict(decision.payload.selections) == {"F-LEVEL": "LEVEL-A.1"}
    assert runner.repo.report(final.result_revision_id).approval_eligible


def test_attempt_public_id_and_stale_counter(db, work):
    runner, request = work
    run = runner.enqueue(request)
    first = runner.claim()
    before = runner.status(run.run_id)
    assert str(first.token) not in before.model_dump_json()
    expire(db, first)
    second = runner.claim()
    runner.execute(first)
    status = runner.status(run.run_id)
    assert status.stale_responses == 1
    assert status.status == "RUNNING"
    assert [a.attempt_id for a in status.attempts] == [
        before.attempts[0].attempt_id,
        second.attempt_id,
    ]
    assert second.attempt_id != before.attempts[0].attempt_id
    assert str(second.token) not in status.model_dump_json()
    runner.execute(second)
    assert execute_run(runner, request).status == "SUCCEEDED"


def test_attempt_inputs_and_admission_are_bounded(work):
    runner, request = work
    for opts in ({"capacity": True}, {"lease_seconds": 1.5}, {"capacity": 0}):
        with pytest.raises(ValueError):
            Runner(runner.repo, runner.store, **opts)
    for budget in (SearchBudget(max_nodes=10001), SearchBudget(timeout_seconds=31)):
        with pytest.raises(ValueError):
            runner.enqueue(request.model_copy(update={"budget": budget}))
    with pytest.raises(ValueError):
        runner.cancel("missing", "two actors", "a")
    assert runner.claim() is None


def test_worker_error_cannot_publish_exception_details(work, monkeypatch):
    runner, request = work
    run = runner.enqueue(request)

    def poisoned(*args):
        raise Conflict("untrusted document text")

    monkeypatch.setattr("busconfig.workflow.stages.process", poisoned)
    assert runner.run_once()
    status = runner.status(run.run_id)
    assert status.error_code == status.attempts[0].error_code == "WORKER_ERROR"
    assert "untrusted" not in status.model_dump_json()


def test_final_event_and_checkpoint_are_bound_to_the_run(db, work):
    from psycopg import IntegrityError

    runner, request = work
    run = runner.enqueue(request)
    first = runner.claim()
    output = runner.process(first)
    assert str(first.token) not in output.model_dump_json()
    runner.finish(first, output)
    for query in (
        "UPDATE workflow_run SET stale_responses=-1",
        "UPDATE workflow_attempt SET stage='VALIDATE'",
        "UPDATE workflow_attempt SET output_hash=input_hash",
        "UPDATE workflow_run SET last_output=request_hash",
        "UPDATE workflow_run SET version='different'",
        "DELETE FROM workflow_attempt",
    ):
        with pytest.raises(IntegrityError), db.connect() as c:
            c.execute(query)
    completed = execute_run(runner, request)
    assert completed.status == "SUCCEEDED"
    other = request.model_copy(
        update={"key": "rerun", "expected_decision_revision_id": completed.result_revision_id}
    )
    latest = execute_run(runner, other)
    assert latest.result_revision_id != completed.result_revision_id
    with pytest.raises(IntegrityError), db.connect() as c:
        c.execute(
            "UPDATE workflow_run SET result_revision_id=%s WHERE id=%s",
            (latest.result_revision_id, run.run_id),
        )
    assert completed == runner.status(run.run_id)


def test_stage_artifact_shape_checked_before_publish(work):
    runner, request = work
    run = runner.enqueue(request)
    first = runner.claim()
    output = runner.process(first)
    runner.finish(first, output)
    second = runner.claim()
    assessed = runner.process(second)
    with pytest.raises(ValueError):
        runner.finish(second, assessed.model_copy(update={"preparation": None}))
    with pytest.raises(ValueError):
        runner.finish(second, assessed.model_copy(update={"discovery": None}))
    assert runner.status(run.run_id).attempts[-1].outcome == "RUNNING"
    runner.finish(second, assessed)
    assert execute_run(runner, request).status == "SUCCEEDED"


def test_logical_attempt_order_survives_clock_ties_and_reversal(db, work):
    runner, request = work
    run = runner.enqueue(request)
    # The schema is disposable. Give real inserts both a backwards clock
    # reading and a tie without rewriting a committed attempt or a lease.
    with db.connect() as c:
        c.execute("""ALTER TABLE workflow_attempt ALTER COLUMN started_at
                     SET DEFAULT TIMESTAMPTZ '2026-01-02 00:00:00+00'""")
    first = runner.claim()
    expire(db, first)
    with db.connect() as c:
        c.execute("""ALTER TABLE workflow_attempt ALTER COLUMN started_at
                     SET DEFAULT TIMESTAMPTZ '2026-01-01 00:00:00+00'""")
    second = runner.claim()
    runner.execute(second)
    third = runner.claim()
    state = runner.status(run.run_id)
    assert state.stage == third.stage == "ASSESS"
    assert [(a.stage, a.number, a.outcome) for a in state.attempts] == [
        ("INGEST", 1, "EXPIRED"),
        ("INGEST", 2, "SUCCEEDED"),
        ("ASSESS", 1, "RUNNING"),
    ]
    a, b, c = state.attempts
    assert a.started_at > b.started_at == c.started_at
    assert [a.attempt_id for a in state.attempts] == [
        first.attempt_id,
        second.attempt_id,
        third.attempt_id,
    ]
    runner.execute(third)
    done = execute_run(runner, request)
    assert done.status == "SUCCEEDED"
    assert [a.stage for a in done.attempts] == ["INGEST", "INGEST", "ASSESS", "PLAN", "VALIDATE"]
