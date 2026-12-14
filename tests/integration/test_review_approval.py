"""Approval requires a current, independently reproduced result under the order lock."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from busconfig.domain.serialization import canonical_hash
from busconfig.persistence.evidence import RevisionEvidence, input_snapshot
from busconfig.persistence.records import Conflict, Missing, Mutation
from busconfig.pipeline import run_pipeline
from busconfig.review.commands import ApproveDecisionCommand, ClearSelectionCommand
from busconfig.review.service import (
    approve_decision,
    clarify_fact,
    clear_selection,
    replace_selection,
)
from tests.integration.test_concurrency import simultaneous
from tests.integration.test_review_evidence import correction, fact
from tests.integration.test_review_service import choose
from tests.review_cases import identity, start_order


def request(repo, base, key="approve", order_id="DRAFT"):
    return ApproveDecisionCommand(
        **identity(base, key, order_id=order_id),
        payload_hash=base.payload_hash,
        validation_hash=repo.report(base.decision_revision_id).report_hash,
    )


def upload(repo, base, source):
    change = Mutation(
        order_id="DRAFT",
        action="UPLOAD",
        actor="ingest",
        key="next",
        expected_revision_id=base.decision_revision_id,
        expected_generation=base.payload.input_generation,
        reason="New device inventory",
        inputs={"source": canonical_hash(source)},
    )
    return repo.advance(change, input_snapshot("DRAFT", change.expected_generation + 1, source))


def test_approval_requires_exact_hashes_and_is_idempotent(db, release, load_case):
    repo, base = start_order(db, release, load_case("complete"))
    cmd = request(repo, base)
    for field, code in (("payload_hash", "STALE_PAYLOAD"), ("validation_hash", "STALE_VALIDATION")):
        with pytest.raises(Conflict, match=code):
            approve_decision(cmd.model_copy(update={field: canonical_hash("another")}), repo)
    assert repo.current_approval("DRAFT") is None
    assert len(repo.events("DRAFT")) == 2
    approval = approve_decision(cmd, repo)
    assert approval == approve_decision(cmd, repo) == repo.current_approval("DRAFT")
    assert approval == repo.approval(base.decision_revision_id)
    assert (
        approval.payload_hash == cmd.payload_hash
        and approval.validation_hash == cmd.validation_hash
    )
    assert approval.timestamp and approval.reviewer == "inspector"
    assert repo.events("DRAFT")[-1].request == cmd.mutation()
    with pytest.raises(Conflict, match="IDEMPOTENCY_CONFLICT"):
        approve_decision(cmd.model_copy(update={"actor": "somebody"}), repo)
    with pytest.raises(Conflict, match="ALREADY_APPROVED"):
        approve_decision(request(repo, base, "other-key"), repo)
    assert len(repo.events("DRAFT")) == 3


def test_upload_before_approval_rejected_without_new_run(db, release, load_case):
    repo, base = start_order(db, release, load_case("complete"))
    cmd = request(repo, base)
    upload(repo, base, load_case("E19"))
    assert repo.state("DRAFT").working_revision_id == base.decision_revision_id
    for generation in (0, 1):
        with pytest.raises(Conflict, match="STALE_GENERATION"):
            approve_decision(cmd.model_copy(update={"expected_generation": generation}), repo)
    assert repo.state("DRAFT").approved_revision_id is None
    with pytest.raises(Missing):
        repo.approval(base.decision_revision_id)


def test_old_approved_revision_remains_historical(db, release, review_case):
    repo, base = start_order(db, release, review_case("review-tag"))
    first = replace_selection(choose(base, "INK.2"), repo)
    cmd = request(repo, first)
    approved = approve_decision(cmd, repo)
    second = replace_selection(choose(first, "WAX.1", "second"), repo)
    assert repo.current_approval("DRAFT") is None
    assert repo.state("DRAFT").approved_revision_id == first.decision_revision_id
    assert repo.approval(first.decision_revision_id) == approved == approve_decision(cmd, repo)
    with pytest.raises(Conflict, match="STALE_REVISION"):
        approve_decision(request(repo, first, "obsolete"), repo)
    latest = approve_decision(request(repo, second, "next"), repo)
    assert latest == repo.current_approval("DRAFT") and latest != approved
    assert repo.approval(first.decision_revision_id) == approved
    assert dict(repo.revision(first.decision_revision_id).payload.selections) == {"F-TAG": "INK.2"}


def test_evidence_edit_does_not_reuse_old_approval(db, release, load_case):
    repo, base = start_order(db, release, load_case("complete"))
    approved = approve_decision(request(repo, base), repo)
    child = clarify_fact(correction(base, fact(base, "binding"), "DIAL-A"), repo)
    assert child.payload.selections == base.payload.selections
    assert child.payload.input_generation == 1
    assert repo.approval(base.decision_revision_id) == approved
    assert repo.current_approval("DRAFT") is None
    with pytest.raises(Conflict, match="STALE_VALIDATION"):
        approve_decision(
            request(repo, child, "again").model_copy(
                update={"validation_hash": approved.validation_hash}
            ),
            repo,
        )
    assert approve_decision(request(repo, child, "again"), repo) != approved


@pytest.mark.parametrize("name", ["M35-r1", "M38-r1", "M39-r1", "E01", "E19"])
def test_engineering_and_unresolved_inputs_cannot_pass(db, release, load_case, name):
    repo, base = start_order(db, release, load_case(name))
    with pytest.raises(Conflict, match="APPROVAL_BLOCKED"):
        approve_decision(request(repo, base), repo)
    assert repo.state("DRAFT").approved_revision_id is None
    assert len(repo.events("DRAFT")) == 2


def test_fabricated_eligible_report_is_replayed(db, release, load_case):
    repo, base = start_order(db, release, load_case("complete"))
    child = clear_selection(ClearSelectionCommand(**identity(base), function_id="F-LEVEL"), repo)
    report = repo.report(child.decision_revision_id)
    assert not report.approval_eligible
    fake = report.model_copy(
        update={
            "report_hash": None,
            "checks": (),
            "issues": (),
            "approval_eligible": True,
            "report_id": "optimistic",
        }
    )
    repo.attach_report("DRAFT", fake)
    assert repo.report(child.decision_revision_id).approval_eligible
    with pytest.raises(Conflict, match="REPORT_REPLAY_MISMATCH"):
        approve_decision(request(repo, child), repo)
    assert repo.current_approval("DRAFT") is None


@pytest.mark.parametrize("winner", ["APPROVE", "UPLOAD"])
def test_approval_upload_race_locks_one_order(db, release, load_case, monkeypatch, winner):
    from contextlib import contextmanager

    from busconfig.persistence import transactions as tx

    repo, base = start_order(db, release, load_case("complete"))
    cmd = request(repo, base)
    locked = Event()
    waiting = Event()
    original = tx.locked

    @contextmanager
    def interleave(database, mutation):
        if mutation.action == winner:
            with original(database, mutation) as pair:
                locked.set()
                assert waiting.wait(15)
                yield pair
        else:
            assert locked.wait(15)
            waiting.set()
            with original(database, mutation) as pair:
                yield pair

    monkeypatch.setattr(tx, "locked", interleave)
    with ThreadPoolExecutor(max_workers=2) as pool:
        signing = pool.submit(approve_decision, cmd, repo)
        uploading = pool.submit(upload, repo, base, load_case("E01"))
        assert uploading.result(timeout=30).input_generation == 1
        if winner == "APPROVE":
            approval = signing.result(timeout=30)
            assert repo.approval(base.decision_revision_id) == approval
        else:
            with pytest.raises(Conflict, match="STALE_GENERATION"):
                signing.result(timeout=30)
            with pytest.raises(Missing):
                repo.approval(base.decision_revision_id)
    assert repo.current_approval("DRAFT") is None
    actions = [e.request.action for e in repo.events("DRAFT")][2:]
    assert actions == (["APPROVE", "UPLOAD"] if winner == "APPROVE" else ["UPLOAD"])


def test_parallel_approval_same_key_one_record(db, release, load_case, monkeypatch):
    repo, base = start_order(db, release, load_case("complete"))
    cmd = request(repo, base)

    def apply(other):
        return approve_decision(cmd, other)

    results = simultaneous(db, monkeypatch, [apply, apply])
    assert results[0] == results[1] == repo.current_approval("DRAFT")
    assert len(repo.events("DRAFT")) == 3


def test_latest_report_checked_after_replay_under_lock(db, release, load_case, monkeypatch):
    from contextlib import contextmanager

    from busconfig.persistence import transactions as tx

    repo, base = start_order(db, release, load_case("complete"))
    cmd = request(repo, base)
    original = tx.locked

    @contextmanager
    def changed(database, mutation):
        other = repo.report(base.decision_revision_id).model_copy(
            update={"report_hash": None, "report_id": "superseding", "approval_eligible": False}
        )
        repo.attach_report("DRAFT", other)
        with original(database, mutation) as pair:
            yield pair

    monkeypatch.setattr(tx, "locked", changed)
    with pytest.raises(Conflict, match="STALE_VALIDATION"):
        approve_decision(cmd, repo)
    assert repo.state("DRAFT").approved_revision_id is None


def test_approval_rollback_leaves_no_pointer_or_event(db, release, load_case, monkeypatch):
    from busconfig.persistence import transactions as tx

    repo, base = start_order(db, release, load_case("complete"))
    cmd = request(repo, base)

    def fail(*args):
        raise RuntimeError("audit write stopped")

    with monkeypatch.context() as mp:
        mp.setattr(tx, "record", fail)
        with pytest.raises(RuntimeError, match="audit write stopped"):
            approve_decision(cmd, repo)
    assert repo.state("DRAFT").approved_revision_id is None
    assert len(repo.events("DRAFT")) == 2
    with pytest.raises(Missing):
        repo.approval(base.decision_revision_id)
    assert approve_decision(cmd, repo) == repo.current_approval("DRAFT")


def test_unrecorded_choice_cannot_certify_itself(db, release, review_case):
    from busconfig.domain.contracts import ReviewedChoice, ReviewState

    source = review_case("review-tag")
    repo, base = start_order(db, release, source)
    cmd = choose(base, "INK.2")
    forged = ReviewedChoice(
        request_hash=canonical_hash(cmd.mutation()),
        source_revision_id=base.decision_revision_id,
        reviewer=cmd.actor,
        reason=cmd.reason,
        function_id=cmd.function_id,
        previous_revision_id=None,
        config_revision_id="INK.2",
    )
    state = ReviewState(choices=(forged,))
    order = source.model_copy(
        update={"context": source.context.model_copy(update={"review": state})}
    )
    draft = run_pipeline(
        order,
        release,
        parent_revision_id=base.decision_revision_id,
        authorized_review_hash=canonical_hash(state),
    )
    assert draft.validation.approval_eligible
    run = Mutation(
        order_id="DRAFT",
        actor="worker",
        key="run-again",
        action="RUN",
        expected_generation=0,
        expected_revision_id=base.decision_revision_id,
        reason="New run",
        inputs={},
    )
    repo.commit_revision(
        run, draft.decision, report=draft.validation, evidence=RevisionEvidence.from_draft(draft)
    )
    with pytest.raises(Conflict, match="UNVERIFIED_REVIEW"):
        approve_decision(request(repo, draft.decision), repo)
    assert repo.current_approval("DRAFT") is None


def test_storage_examples_and_pending_jobs_cannot_be_approved(db, release):
    from busconfig.domain.contracts import ValidationReport
    from tests.revision_cases import registered

    repo = registered(db, release)
    draft = repo.revision("R1")
    cmd = ApproveDecisionCommand(
        **identity(draft, order_id="MICA-37"),
        payload_hash=draft.payload_hash,
        validation_hash=canonical_hash("absent"),
    )
    with pytest.raises(Conflict, match="VALIDATION_REQUIRED"):
        approve_decision(cmd, repo)
    shell = ValidationReport(
        report_id="empty",
        decision_revision_id="R1",
        payload_hash=draft.payload_hash,
        validator_version="storage-test",
        checks=(),
        evidence_ids=(),
        issues=(),
        approval_eligible=True,
    )
    repo.attach_report(cmd.order_id, shell)
    with pytest.raises(Conflict, match="EVIDENCE_REQUIRED"):
        approve_decision(request(repo, draft, order_id=cmd.order_id), repo)
    assert repo.current_approval(cmd.order_id) is None


def test_manual_approval_replays_exact_scope_after_restart(db, release, review_bundle, review_case):
    from busconfig.persistence.repository import PostgresRepository
    from busconfig.review.service import verify_manually
    from tests.integration.test_review_evidence import manual_case, manual_command

    repo, base = start_order(db, release, manual_case(review_case, review_bundle))
    child = verify_manually(manual_command(repo, base), repo)
    restarted = PostgresRepository(db)
    approved = approve_decision(request(restarted, child), restarted)
    assert approved == repo.current_approval("DRAFT")
    assert approved.decision_revision_id == child.decision_revision_id


def test_new_report_hides_current_approval_without_erasing_record(db, release, load_case):
    repo, base = start_order(db, release, load_case("complete"))
    approved = approve_decision(request(repo, base), repo)
    old = repo.report(base.decision_revision_id)
    other = old.model_copy(
        update={"report_hash": None, "report_id": "revisited", "approval_eligible": False}
    )
    repo.attach_report("DRAFT", other)
    assert repo.current_approval("DRAFT") is None
    assert repo.approval(base.decision_revision_id) == approved
