"""Worker checkpoints must match the implementation and search limits at admission."""

import pytest

from busconfig.domain.serialization import canonical_hash
from busconfig.persistence.records import Conflict
from busconfig.retrieval import candidates
from busconfig.retrieval.evidence import prepare_assessments
from busconfig.validation import order as validator
from busconfig.validation import source_behavior
from busconfig.workflow import jobs, stages
from tests.integration.test_workflow_api import claim_final
from tests.workflow_cases import execute_run, setup_run


@pytest.fixture
def work(db, release, native_bundle, load_case, tmp_path):
    return setup_run(db, release, native_bundle, load_case, tmp_path)


def check_rejected(runner, attempt, wrong):
    with pytest.raises(Conflict, match="CHECKPOINT_MISMATCH"):
        runner.finish(attempt, wrong)
    status = runner.status(attempt.run_id)
    assert status.status == "RUNNING" and status.attempts[-1].output_hash is None
    assert runner.repo.state(attempt.request.order_id).working_revision_id is None
    assert len(runner.repo.events(attempt.request.order_id)) == 1


def test_assess_rejects_alternate_row_limit(work, release):
    runner, request = work
    request = request.model_copy(update={"policy": "row"})
    runner.enqueue(request)
    assert runner.run_once()
    attempt = runner.claim()
    original = runner.process(attempt)
    assert original.discovery.row_limit == candidates.ROW_LIMIT == 20
    trace = candidates.discover_candidates(original.order, release, policy="row", row_limit=1)
    prep = prepare_assessments(original.order, release, request.preparation_limit, discovery=trace)
    assert not trace.complete and original.discovery.complete
    check_rejected(
        runner, attempt, original.model_copy(update={"discovery": trace, "preparation": prep})
    )
    # Rehashing an old trace or relabelling a truncated search cannot make it current.
    for other in (
        trace.model_copy(update={"row_limit": candidates.ROW_LIMIT}),
        original.discovery.model_copy(update={"scoring_version": "typed-exact-v1"}),
    ):
        changed = original.preparation.model_copy(
            update={"discovery_hash": canonical_hash(other), "preparation_hash": None}
        )
        check_rejected(
            runner,
            attempt,
            original.model_copy(update={"discovery": other, "preparation": changed}),
        )
    runner.finish(attempt, original)
    result = execute_run(runner, request)
    assert runner.repo.evidence(result.result_revision_id).plan.row_limit == candidates.ROW_LIMIT


def test_validate_rejects_different_order_validator(work, monkeypatch):
    runner, request = work
    attempt, original = claim_final(runner, request)
    with monkeypatch.context() as patch:
        patch.setattr(validator, "VERSION", "whole-order-archived")
        wrong = stages.process(runner.repo, runner.store, attempt)
    assert wrong.validation.report_hash != original.validation.report_hash
    check_rejected(runner, attempt, wrong)
    runner.finish(attempt, original)
    result = runner.status(attempt.run_id)
    assert result.status == "SUCCEEDED"
    assert runner.repo.report(result.result_revision_id) == original.validation


def test_assess_and_plan_check_the_recorded_limits(work, release):
    runner, request = work
    request = request.model_copy(update={"policy": "row"})
    runner.enqueue(request)
    assert runner.run_once()
    attempt = runner.claim()
    original = runner.process(attempt)
    prep = original.preparation
    trace = original.discovery
    other = prep.model_copy(update={"row_limit": 1, "preparation_hash": None})
    check_rejected(runner, attempt, original.model_copy(update={"preparation": other}))
    frozen = prepare_assessments(
        original.order, release, request.preparation_limit, discovery=trace, freeze_row_pool=True
    )
    check_rejected(runner, attempt, original.model_copy(update={"preparation": frozen}))
    runner.finish(attempt, original)
    attempt = runner.claim()
    planned = runner.process(attempt)
    wrong = planned.plan.model_copy(update={"row_limit": 1})
    check_rejected(runner, attempt, planned.model_copy(update={"plan": wrong}))
    runner.finish(attempt, planned)
    assert execute_run(runner, request).status == "SUCCEEDED"


@pytest.mark.parametrize(
    "module,field,value",
    [
        (candidates, "ROW_LIMIT", 1),
        (candidates, "BROAD_LIMIT", 21),
        (validator, "VERSION", "other"),
        (source_behavior, "VERSION", "alternative-source-policy"),
    ],
)
def test_recovery_rejects_different_worker_without_changing_request(
    work, monkeypatch, module, field, value
):
    runner, request = work
    queued = runner.enqueue(request)
    assert runner.run_once()
    before = runner.status(queued.run_id)
    assert before.stage == "ASSESS"
    monkeypatch.setattr(module, field, value)
    assert runner.enqueue(request, server_budgets=True) == before
    assert runner.claim() is None
    failed = runner.status(queued.run_id)
    assert failed.status == "FAILED" and failed.error_code == "VERSION_MISMATCH"
    assert failed.attempts == before.attempts
    assert runner.enqueue(request) == failed
    fresh = runner.enqueue(request.model_copy(update={"key": "new"}))
    assert fresh.version != queued.version


def test_recovery_requires_both_link_readers_even_before_the_first_stage(work, monkeypatch):
    runner, request = work
    active = jobs.execution_version()
    parts = active.split("/")
    assert parts.count("order-link-v9") == parts.count("order-link-v11") == 1
    earlier = "/".join(p for p in parts if p != "order-link-v11")
    with monkeypatch.context() as prior:
        prior.setattr(jobs, "execution_version", lambda: earlier)
        queued = runner.enqueue(request)
    assert runner.enqueue(request) == queued
    assert runner.claim() is None
    failed = runner.status(queued.run_id)
    assert failed.error_code == "VERSION_MISMATCH" and not failed.attempts
    assert not failed.result_revision_id
    assert runner.enqueue(request.model_copy(update={"key": "fresh"})).version == active


def test_worker_change_after_claim_fails_incompatible_attempt(work, monkeypatch):
    runner, request = work
    queued = runner.enqueue(request)
    attempt = runner.claim()
    monkeypatch.setattr(validator, "VERSION", "other")
    runner.execute(attempt)
    failed = runner.status(queued.run_id)
    assert failed.status == "FAILED" and failed.error_code == "VERSION_MISMATCH"
    assert failed.attempts[-1].outcome == "FAILED"
    assert failed.attempts[-1].output_hash is None
    assert failed.stale_responses == 0


def test_legacy_receipts_are_readable_but_unfinished_v1_cannot_resume(work, monkeypatch):
    runner, request = work
    with monkeypatch.context() as patch:
        patch.setattr(jobs, "execution_version", lambda: "workflow-v1")
        completed = execute_run(runner, request)
        pending = request.model_copy(
            update={"key": "pending", "expected_decision_revision_id": completed.result_revision_id}
        )
        queued = runner.enqueue(pending)
    assert runner.status(completed.run_id) == completed
    assert runner.enqueue(request, server_budgets=True) == completed
    assert runner.repo.report(completed.result_revision_id).approval_eligible
    assert runner.enqueue(pending) == queued
    assert runner.claim() is None
    failed = runner.status(queued.run_id)
    assert failed.error_code == "VERSION_MISMATCH" and not failed.attempts
    assert runner.repo.state(request.order_id).working_revision_id == completed.result_revision_id


@pytest.mark.parametrize(
    "old_version,checkpoint",
    [
        ("workflow-v2", "ASSESS"),
        ("workflow-v3", "ASSESS"),
        ("workflow-v4", "ASSESS"),
        ("workflow-v4", "PLAN"),
        ("workflow-v4", "VALIDATE"),
    ],
)
def test_source_evidence_upgrade_does_not_resume_an_old_assessment(
    work, monkeypatch, old_version, checkpoint
):
    runner, request = work
    with monkeypatch.context() as previous:
        previous.setattr(jobs, "VERSION", old_version)
        old = runner.enqueue(request)
        assert runner.run_once()
        if checkpoint in {"PLAN", "VALIDATE"}:
            assert runner.run_once()
        if checkpoint == "VALIDATE":
            assert runner.run_once()
        admitted = runner.status(old.run_id)
        assert admitted.stage == checkpoint
    assert runner.enqueue(request) == admitted
    assert runner.claim() is None
    failed = runner.status(old.run_id)
    assert failed.error_code == "VERSION_MISMATCH"
    assert failed.attempts == admitted.attempts
    assert runner.enqueue(request) == failed
    fresh = runner.enqueue(request.model_copy(update={"key": "new-reading"}))
    assert fresh.version.startswith("workflow-v5/")
    assert fresh.version.removeprefix("workflow-v5/") == old.version.removeprefix(old_version + "/")
