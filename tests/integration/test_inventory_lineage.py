"""Check the stored command and its inputs, including work that never finished."""

import pytest

from busconfig.domain.contracts import ReviewedChoice, ReviewState
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.knowledge.snapshots import compile_knowledge
from busconfig.orders import mica_v2
from busconfig.persistence.evidence import RevisionEvidence, input_snapshot
from busconfig.pipeline import run_pipeline
from busconfig.retrieval import candidates
from busconfig.retrieval.evidence import prepare_assessments
from busconfig.review.clarifications import apply_answer
from busconfig.review.commands import ConfirmDemandCommand
from busconfig.review.service import (
    clarify_fact,
    confirm_demand,
    replace_selection,
    verify_manually,
)
from busconfig.workflow import jobs
from busconfig.workflow.files import BlobStore
from tests.integration.test_binding_placeholders import _sources
from tests.integration.test_link_policy_intake import _old_reader
from tests.integration.test_native_profiles_http import run_sources
from tests.integration.test_release_inventory import inspect, rejected
from tests.integration.test_resume_clarification import offline
from tests.integration.test_review_evidence import correction, fact, manual_case, manual_command
from tests.integration.test_review_service import choose
from tests.review_cases import identity, start_order
from tests.workflow_cases import setup_run


def _store_inputs(store, bundle, name, source):
    for doc in source.documents:
        data = (bundle / "orders" / name / doc.original_path).read_bytes()
        assert store.put(data) == doc.byte_hash


@pytest.mark.parametrize("change", ["value", "basis", "assertion", "ledger", "documents"])
def test_pending_fact_must_come_from_the_exact_parent(
    db, release, load_case, native_bundle, tmp_path, change
):
    store = BlobStore(tmp_path)
    repo, parent = start_order(db, release, load_case("complete"))
    _store_inputs(store, native_bundle, "complete", repo.snapshot("DRAFT", 0))
    command = correction(parent, fact(parent, "ignore_asleep"), False)
    order, _ = apply_answer(command, repo.evidence(parent.decision_revision_id), release)
    source = input_snapshot("DRAFT", 1, order)
    data = source.model_dump(mode="json")
    answer = data["context"]["review"]["facts"][0]
    assert answer["request_hash"] == canonical_hash(command.mutation())
    assert answer["value"] is False
    if change == "documents":
        other = input_snapshot("DRAFT", 1, load_case("E01"))
        _store_inputs(store, native_bundle, "E01", other)
        assert other.documents != source.documents
        data["documents"] = other.model_dump(mode="json")["documents"]
    elif change == "ledger":
        data["context"]["linked_order_v1"] = canonical_hash("another linked order")
    elif change == "assertion":
        answer["assertion_ids"] = ["unrelated-claim"]
    elif change == "value":
        answer["value"] = 0
    else:
        answer["basis"] = "Another inspection"
    repo.advance(command.mutation(), source.model_validate_json(canonical_json(data)))
    assert repo.state("DRAFT").input_generation == 1
    assert repo.events("DRAFT")[-1].request == command.mutation()
    rejected(db, tmp_path)


@pytest.mark.parametrize("kind", ["manual", "demand"])
def test_pending_review_cannot_replace_the_recorded_answer(
    db, release, review_case, review_bundle, load_case, native_bundle, tmp_path, kind
):
    store = BlobStore(tmp_path)
    if kind == "manual":
        repo, parent = start_order(db, release, manual_case(review_case, review_bundle))
        _store_inputs(store, review_bundle, "review-manual", repo.snapshot("DRAFT", 0))
        command = manual_command(repo, parent)
        key, edit = "manual", {"conclusion": "FAIL"}
    else:
        repo, parent = start_order(db, release, load_case("E01"))
        _store_inputs(store, native_bundle, "E01", repo.snapshot("DRAFT", 0))
        command = ConfirmDemandCommand(
            **identity(parent), function_id="F-CALL", required=False, basis="Synthetic evidence"
        )
        key, edit = "demands", {"required": True}
    order, _ = apply_answer(command, repo.evidence(parent.decision_revision_id), release)
    source = input_snapshot("DRAFT", 1, order)
    data = source.model_dump(mode="json")
    data["context"]["review"][key][0].update(edit)
    repo.advance(command.mutation(), source.model_validate_json(canonical_json(data)))
    rejected(db, tmp_path)


def test_review_child_must_retain_its_parent_knowledge(
    db, release, review_bundle, review_case, native_bundle, tmp_path
):
    store = BlobStore(tmp_path)
    repo, parent = start_order(db, release, review_case("review-tag"))
    _store_inputs(store, review_bundle, "review-tag", repo.snapshot("DRAFT", 0))
    inputs = release.contents.inputs
    new = inputs.release_membership.model_copy(update={"reviewer": "Another synthetic reviewer"})
    other = compile_knowledge(
        inputs.model_copy(update={"release_membership": new}), directory=native_bundle / "knowledge"
    ).validated_snapshot()
    assert other.snapshot_id != release.snapshot_id
    repo.install(other)
    command = correction(parent, fact(parent, "socket"), "slate")
    order, _ = apply_answer(command, repo.evidence(parent.decision_revision_id), release)
    change = command.mutation()
    repo.advance(change, input_snapshot("DRAFT", 1, order))
    assert inspect(db, tmp_path)["orders"]["DRAFT"]["pending_clarification"] == canonical_hash(
        change
    )
    draft = run_pipeline(
        order,
        other,
        parent_revision_id=parent.decision_revision_id,
        input_generation=1,
        authorized_review_hash=canonical_hash(order.context.review),
    )
    repo.commit_revision(
        change.model_copy(update={"action": "REVIEW", "expected_generation": 1}),
        draft.decision,
        evidence=RevisionEvidence.from_draft(draft),
        report=draft.validation,
    )
    rejected(db, tmp_path)


@pytest.mark.parametrize("pending", [False, True])
def test_retired_answer_stays_bound_to_its_original_policy(
    db, site, tmp_path, release, monkeypatch, pending
):
    docs = _sources(tmp_path, "DIAL-A", mixed=False)
    with monkeypatch.context() as old, _old_reader(old):
        old.setattr(mica_v2, "placeholder", lambda value: False)
        _, _, parent = run_sources(site, release, docs)
        binding = next(f for f in parent["facts"] if f["property"] == "binding")
        command = dict(
            kind="fact",
            fact_id=binding["fact_id"],
            value="UNKNOWN",
            expected_generation=1,
            expected_decision_revision_id=parent["decision_revision_id"],
            reason="Retained old value",
            basis="Historical synthetic trial",
        )
        if pending:
            old.setattr("busconfig.review.service.run_pipeline", offline)
        site.post("/orders/TRIAL/clarifications", "old", command, 503 if pending else 200)
    repo = site.runner.repo
    before = repo.snapshot("TRIAL", 2)
    assert "link_policy" not in before.context
    assert before.context["review"]["facts"][0]["value"] == "UNKNOWN"
    saved = inspect(db, site.runner.store.root)["orders"]["TRIAL"]
    assert bool(saved["pending_clarification"]) == pending
    assert saved["snapshots"][2]["snapshot_hash"] == canonical_hash(before)
    assert repo.snapshot("TRIAL", 2) == before


@pytest.mark.parametrize(
    "change", ["row_limit", "candidate_pool", "execution", "passes", "scoring"]
)
def test_cancelled_assessment_honors_the_admitted_search(
    db, release, native_bundle, load_case, tmp_path, change
):
    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path)
    request = request.model_copy(update={"policy": "row"})
    run = runner.enqueue(request)
    assert runner.run_once()
    attempt = runner.claim()
    assert attempt.stage == "ASSESS"
    original = runner.process(attempt)
    trace, prep = original.discovery, original.preparation
    if change == "row_limit":
        prep = prep.model_copy(update={"row_limit": 1, "preparation_hash": None})
    elif change == "candidate_pool":
        prep = prepare_assessments(
            original.order,
            release,
            request.preparation_limit,
            discovery=trace,
            freeze_row_pool=True,
        )
    else:
        if change in {"execution", "passes"}:
            trace = candidates.discover_candidates(
                original.order, release, policy="row", row_limit=1
            )
            if change == "passes":
                trace = trace.model_copy(update={"row_limit": original.discovery.row_limit})
        else:
            trace = trace.model_copy(update={"scoring_version": "typed-exact-v1"})
        prep = prep.model_copy(
            update={
                "row_limit": trace.row_limit,
                "discovery_hash": canonical_hash(trace),
                "preparation_hash": None,
            }
        )
    output = original.model_copy(update={"discovery": trace, "preparation": prep})
    with db.connect() as c:
        jobs.finish(c, attempt, runner.store.put(canonical_json(output)))
    assert runner.cancel(run.run_id, "operator", "stop").status == "CANCELLED"
    rejected(db, tmp_path)


@pytest.mark.parametrize(
    "field,value",
    [
        ("row_limit", 1),
        ("discovery_policy", "function"),
        ("candidate_pool", ()),
        ("preparation_limit", 1),
        ("order_content_hash", canonical_hash("other-order")),
        ("knowledge_hash", canonical_hash("other-knowledge")),
    ],
)
def test_failed_run_keeps_the_assessment_bindings_in_its_plan(
    db, release, native_bundle, load_case, tmp_path, field, value
):
    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path)
    run = runner.enqueue(request.model_copy(update={"policy": "row"}))
    assert runner.run_once() and runner.run_once()
    attempt = runner.claim()
    assert attempt.stage == "PLAN"
    original = runner.process(attempt)
    assert getattr(original.plan, field) != value
    wrong = original.plan.model_copy(update={field: value})
    output = original.model_copy(update={"plan": wrong})
    with db.connect() as c:
        jobs.finish(c, attempt, runner.store.put(canonical_json(output)))
    runner.fail(runner.claim(), "WORKER_ERROR")
    assert runner.status(run.run_id).status == "FAILED"
    rejected(db, tmp_path)


def test_older_run_keeps_its_own_search_limits(
    db, release, native_bundle, load_case, tmp_path, monkeypatch
):
    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path)
    with monkeypatch.context() as prior:
        prior.setattr(jobs, "VERSION", "workflow-v4")
        prior.setattr(candidates, "ROW_LIMIT", 1)
        run = runner.enqueue(request.model_copy(update={"policy": "row"}))
        assert runner.run_once() and runner.run_once() and runner.run_once()
        status = runner.cancel(run.run_id, "operator", "stop")
        assert status.stage == "VALIDATE" and status.status == "CANCELLED"
    assert candidates.ROW_LIMIT != 1
    saved = inspect(db, tmp_path)["runs"][run.run_id]
    assert saved["version"] == status.version and "row=1/" in saved["version"]
    assert saved["last_output"] == status.attempts[-1].output_hash


def test_wrong_reviewed_choice_cannot_be_an_authoritative_parent(
    db, release, review_bundle, review_case, tmp_path
):
    store = BlobStore(tmp_path)
    original = review_case("review-tag")
    repo, parent = start_order(db, release, original)
    _store_inputs(store, review_bundle, "review-tag", repo.snapshot("DRAFT", 0))
    change = choose(parent, "INK.2").mutation()
    wrong = ReviewedChoice(
        request_hash=canonical_hash(change),
        reviewer=change.actor,
        reason=change.reason,
        source_revision_id=parent.decision_revision_id,
        previous_revision_id=None,
        function_id="F-TAG",
        config_revision_id="WAX.1",
    )
    review = ReviewState(choices=(wrong,))
    context = original.context.model_copy(update={"review": review})
    order = original.model_copy(update={"context": context})
    draft = run_pipeline(
        order,
        release,
        parent_revision_id=parent.decision_revision_id,
        authorized_review_hash=canonical_hash(review),
    )
    assert draft.decision.payload.selections["F-TAG"] == "WAX.1"
    repo.commit_revision(
        change, draft.decision, evidence=RevisionEvidence.from_draft(draft), report=draft.validation
    )
    rejected(db, tmp_path)


def test_valid_choice_followed_by_material_changes_preserves_only_active_answers(
    db, release, review_case, review_bundle, tmp_path
):
    store = BlobStore(tmp_path)
    repo, base = start_order(db, release, review_case("review-missing"))
    _store_inputs(store, review_bundle, "review-missing", repo.snapshot("DRAFT", 0))
    original = fact(base, "Socket")
    first = clarify_fact(correction(base, original, "chalk"), repo)
    selected = replace_selection(choose(first, "INK.2"), repo)
    changed = clarify_fact(correction(selected, fact(selected, "socket"), "slate", "newer"), repo)
    data = inspect(db, tmp_path)
    assert data["orders"]["DRAFT"]["working_revision_id"] == changed.decision_revision_id
    assert data["orders"]["DRAFT"]["pending_clarification"] is None
    assert data["revisions"][selected.decision_revision_id]["selections"] == {"F-TAG": "INK.2"}
    assert data["revisions"][changed.decision_revision_id]["selections"] == {"F-TAG": "INK.1"}


def test_verified_answers_and_incremental_demands_remain_readable(
    db, release, review_case, review_bundle, load_case, native_bundle, tmp_path
):
    store = BlobStore(tmp_path)
    repo, base = start_order(db, release, manual_case(review_case, review_bundle))
    _store_inputs(store, review_bundle, "review-manual", repo.snapshot("DRAFT", 0))
    child = verify_manually(manual_command(repo, base), repo)
    repo, current = start_order(db, release, load_case("E01"), order_id="SCHEDULE")
    _store_inputs(store, native_bundle, "E01", repo.snapshot("SCHEDULE", 0))
    for owner in ("F-CALL", "F-LAMP"):
        current = confirm_demand(
            ConfirmDemandCommand(
                **identity(current, owner, order_id="SCHEDULE"),
                function_id=owner,
                required=False,
                basis="Signed schedule",
            ),
            repo,
        )
    orders = inspect(db, tmp_path)["orders"]
    assert orders["DRAFT"]["working_revision_id"] == child.decision_revision_id
    assert orders["SCHEDULE"]["working_revision_id"] == current.decision_revision_id


@pytest.mark.parametrize("omit", [False, True])
def test_cancelled_run_inherits_the_exact_reviewed_choices(
    db, release, review_case, review_bundle, tmp_path, omit
):
    from busconfig.workflow.records import StartRun
    from busconfig.workflow.runner import Runner

    store = BlobStore(tmp_path)
    repo, base = start_order(db, release, review_case("review-tag"))
    _store_inputs(store, review_bundle, "review-tag", repo.snapshot("DRAFT", 0))
    selected = replace_selection(choose(base, "INK.2"), repo)
    runner = Runner(repo, store)
    run = runner.enqueue(
        StartRun(
            order_id="DRAFT",
            actor="operator",
            expected_decision_revision_id=selected.decision_revision_id,
            expected_generation=0,
            knowledge_snapshot_id=release.snapshot_id,
            key="recompute",
        )
    )
    attempt = runner.claim()
    output = runner.process(attempt)
    assert output.order.context.review.choices[0].config_revision_id == "INK.2"
    if omit:
        context = output.order.context.model_copy(update={"review": None})
        order = output.order.model_copy(update={"context": context})
        assert input_snapshot("DRAFT", 0, order) == repo.snapshot("DRAFT", 0)
        output = output.model_copy(update={"order": order})
    with db.connect() as c:
        jobs.finish(c, attempt, store.put(canonical_json(output)))
    assert runner.cancel(run.run_id, "operator", "stop").status == "CANCELLED"
    if omit:
        rejected(db, tmp_path)
    else:
        assert inspect(db, tmp_path)["runs"][run.run_id]["status"] == "CANCELLED"


def test_legacy_search_without_explicit_execution_limits_stays_readable(
    db, release, native_bundle, load_case, tmp_path, monkeypatch
):
    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path)
    with monkeypatch.context() as old:
        old.setattr(jobs, "execution_version", lambda: "workflow-v1")
        run = runner.enqueue(request.model_copy(update={"policy": "row"}))
        assert runner.run_once() and runner.run_once()
        assert runner.cancel(run.run_id, "operator", "stop").stage == "PLAN"
    assert inspect(db, tmp_path)["runs"][run.run_id]["version"] == "workflow-v1"


def test_gap_and_clear_preserve_their_original_revision_inputs(
    db, release, review_case, review_bundle, native_bundle, load_case, tmp_path
):
    from busconfig.review.commands import ClearSelectionCommand, ConfirmGapCommand
    from busconfig.review.service import clear_selection, confirm_gap

    store = BlobStore(tmp_path)
    repo, base = start_order(db, release, review_case("review-gap"))
    _store_inputs(store, review_bundle, "review-gap", repo.snapshot("DRAFT", 0))
    search = repo.evidence(base.decision_revision_id).preparation.packets["F-TAG"].candidates.search
    gap = confirm_gap(
        ConfirmGapCommand(
            **identity(base), function_id="F-TAG", expected_search_hash=canonical_hash(search)
        ),
        repo,
    )
    repo, current = start_order(db, release, load_case("complete"), order_id="OTHER")
    _store_inputs(store, native_bundle, "complete", repo.snapshot("OTHER", 0))
    clear = clear_selection(
        ClearSelectionCommand(**identity(current, order_id="OTHER"), function_id="F-LEVEL"), repo
    )
    data = inspect(db, tmp_path)
    assert data["orders"]["DRAFT"]["working_revision_id"] == gap.decision_revision_id
    assert data["orders"]["OTHER"]["working_revision_id"] == clear.decision_revision_id
