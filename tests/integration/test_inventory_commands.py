"""A self-consistent command or result must still belong to the stored parent."""

import pytest

from busconfig.domain.contracts import ManualVerification, ReviewState
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.persistence.evidence import input_snapshot
from busconfig.persistence.records import Conflict
from busconfig.review.clarifications import apply_answer
from busconfig.review.service import clarify_fact, resume_clarification
from busconfig.settings import Settings
from busconfig.workflow import advice, jobs
from busconfig.workflow.files import BlobStore
from busconfig.workflow.records import Advice
from tests.integration.test_inventory_lineage import _store_inputs
from tests.integration.test_release_inventory import inspect, rejected
from tests.integration.test_review_evidence import correction, fact, manual_case, manual_command
from tests.review_cases import start_order
from tests.workflow_cases import setup_run


def test_pending_verification_cannot_target_an_actual_hard_failure(
    db, release, review_case, review_bundle, tmp_path
):
    store = BlobStore(tmp_path)
    repo, parent = start_order(db, release, manual_case(review_case, review_bundle))
    _store_inputs(store, review_bundle, "review-manual", repo.snapshot("DRAFT", 0))
    command = manual_command(repo, parent, "INK.2", "EQ")
    order = repo.evidence(parent.decision_revision_id).order
    request = command.mutation()
    record = ManualVerification(
        **request.inputs,
        request_hash=canonical_hash(request),
        source_revision_id=parent.decision_revision_id,
        function_id="F-TAG",
        reviewer=command.actor,
        reason=command.reason,
        knowledge_snapshot_id=release.snapshot_id,
    )
    context = order.context.model_copy(update={"review": ReviewState(manual=(record,))})
    mixed = order.model_copy(update={"context": context})
    repo.advance(request, input_snapshot("DRAFT", 1, mixed))
    with pytest.raises(Conflict, match="INVALID_VERIFICATION"):
        resume_clarification(request, repo)
    rejected(db, tmp_path)


@pytest.mark.parametrize("value", [0, "false", False])
def test_pending_answer_type_must_match_the_recorded_parent_condition(
    db, release, native_bundle, load_case, tmp_path, monkeypatch, value
):
    store = BlobStore(tmp_path)
    repo, parent = start_order(db, release, load_case("complete"))
    _store_inputs(store, native_bundle, "complete", repo.snapshot("DRAFT", 0))
    cmd = correction(parent, fact(parent, "ignore_asleep"), value)
    proof = repo.evidence(parent.decision_revision_id)
    with monkeypatch.context() as writer:
        # Simulate an inconsistent writer that allowed the wrong type on input.
        writer.setattr("busconfig.review.clarifications.valid_order_value", lambda *_: True)
        order, _ = apply_answer(cmd, proof, release)
    change = cmd.mutation()
    repo.advance(change, input_snapshot("DRAFT", 1, order))
    if value is False:
        assert inspect(db, tmp_path)["orders"]["DRAFT"]["pending_clarification"] == canonical_hash(
            change
        )
        resume_clarification(change, repo)
        assert inspect(db, tmp_path)["orders"]["DRAFT"]["pending_clarification"] is None
    else:
        with pytest.raises(Conflict, match="INVALID_FACT"):
            resume_clarification(change, repo)
        rejected(db, tmp_path)


@pytest.mark.parametrize("stale", [True, False])
def test_second_answer_must_address_the_effective_fact(
    db, release, review_case, review_bundle, tmp_path, monkeypatch, stale
):
    store = BlobStore(tmp_path)
    order = review_case("review-missing")
    repo, first = start_order(db, release, order)
    _store_inputs(store, review_bundle, "review-missing", repo.snapshot("DRAFT", 0))
    blank = fact(first, "Socket", owner="F-TAG", order=order)
    parent = clarify_fact(correction(first, blank, "slate"), repo)
    current = fact(parent, "socket")
    assert current.fact_id != blank.fact_id and current.assertion_ids == blank.assertion_ids
    command = correction(parent, current, "chalk", "again")
    request = (
        correction(parent, blank, "chalk", "again").mutation() if stale else command.mutation()
    )
    proof = repo.evidence(parent.decision_revision_id)
    with monkeypatch.context() as writer:
        # Model a mixed writer that recorded a second answer under the
        # original blank's request, with all derived hashes matching it.
        if stale:
            writer.setattr(type(command), "mutation", lambda self: request)
        updated, _ = apply_answer(command, proof, release)
    repo.advance(request, input_snapshot("DRAFT", 2, updated))
    if stale:
        with pytest.raises(Conflict, match="INVALID_FACT"):
            resume_clarification(request, repo)
        rejected(db, tmp_path)
    else:
        saved = inspect(db, tmp_path)["orders"]["DRAFT"]
        assert saved["pending_clarification"] == canonical_hash(request)
        resume_clarification(request, repo)
        assert inspect(db, tmp_path)["orders"]["DRAFT"]["pending_clarification"] is None


def test_resolved_exclusion_does_not_authorize_a_new_confirmation(
    db, release, native_bundle, load_case, tmp_path, monkeypatch
):
    from busconfig.domain.contracts import ReviewedDemand
    from busconfig.review.commands import ConfirmDemandCommand
    from tests.review_cases import identity

    store = BlobStore(tmp_path)
    repo, parent = start_order(db, release, load_case("complete"))
    _store_inputs(store, native_bundle, "complete", repo.snapshot("DRAFT", 0))
    proof = repo.evidence(parent.decision_revision_id)
    excluded = next(d for d in proof.order.root_demands if d.demand_state == "NOT_REQUIRED")
    cmd = ConfirmDemandCommand(
        **identity(parent), function_id=excluded.function_id, required=False, basis="Test record"
    )
    request = cmd.mutation()
    record = ReviewedDemand(
        **request.inputs,
        request_hash=canonical_hash(request),
        source_revision_id=parent.decision_revision_id,
        reviewer=cmd.actor,
        reason=cmd.reason,
    )
    with monkeypatch.context() as writer:
        # The same answer could be retained after a later correction, but a
        # first confirmation cannot target an already excluded function.
        writer.setattr(
            "busconfig.review.clarifications._demand",
            lambda *_: (record, {"demands": (record,)}),
        )
        order, _ = apply_answer(cmd, proof, release)
    repo.advance(request, input_snapshot("DRAFT", 1, order))
    with pytest.raises(Conflict, match="DEMAND_CONFLICT"):
        resume_clarification(request, repo)
    rejected(db, tmp_path)


@pytest.mark.parametrize("case", ["current", "swap", "missing", "legacy", "legacy_swap"])
def test_cancelled_advice_belongs_to_the_specific_worker_attempt(
    db, release, native_bundle, load_case, tmp_path, monkeypatch, case
):
    if case.startswith("legacy"):
        monkeypatch.setattr(jobs, "VERSION", "workflow-v2")
    monkeypatch.setattr(advice, "advise", lambda *_: Advice(status="NO_COMPARISON"))
    runner, request = setup_run(
        db,
        release,
        native_bundle,
        load_case,
        tmp_path,
        settings=Settings(model_mode="http", model_name="unused", model_base_url="unused"),
    )

    def assess(key):
        run = runner.enqueue(request.model_copy(update={"key": key}))
        assert run.model_pin and runner.run_once()
        claimed = runner.claim()
        assert claimed.stage == "ASSESS" and claimed.run_id == run.run_id
        return claimed, runner.process(claimed)

    attempt, original = assess("first")
    assert original.advice.attempt_binding
    if case in {"swap", "legacy_swap"}:
        assert runner.cancel(attempt.run_id, "operator", "cancel-first").status == "CANCELLED"
        second, output = assess("second")
        assert second.model_pin == attempt.model_pin
        assert output.preparation.preparation_hash == original.preparation.preparation_hash
        assert output.advice.attempt_binding != original.advice.attempt_binding
        attempt = second
        output = output.model_copy(update={"advice": original.advice})
    elif case in {"missing", "legacy"}:
        # Old v2 jobs can precede the lease-bound advice format.
        output = original.model_copy(update={"advice": Advice(status="NO_COMPARISON")})
    else:
        output = original
    with db.connect() as c:
        jobs.finish(c, attempt, runner.store.put(canonical_json(output)))
    assert runner.cancel(attempt.run_id, "operator", "stop").status == "CANCELLED"
    if case in {"current", "legacy"}:
        readback = inspect(db, tmp_path)
        assert readback["runs"][attempt.run_id]["status"] == "CANCELLED"
        assert b"attempt_binding" not in canonical_json(readback)
        assert str(attempt.token).encode() not in canonical_json(readback)
    else:
        rejected(db, tmp_path)
