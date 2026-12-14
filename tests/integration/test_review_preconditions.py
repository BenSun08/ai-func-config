"""A review action needs an uncontested target and a recorded, validated source."""

import json

import pytest

from busconfig.domain.contracts import ReviewedChoice, ReviewState
from busconfig.domain.serialization import canonical_hash
from busconfig.orders.native import load_native_order
from busconfig.persistence.evidence import RevisionEvidence, input_snapshot
from busconfig.persistence.records import Conflict, Mutation
from busconfig.persistence.repository import PostgresRepository
from busconfig.pipeline import run_pipeline
from busconfig.review.commands import ClearSelectionCommand, ConfirmDemandCommand
from busconfig.review.service import (
    clarify_fact,
    clear_selection,
    confirm_demand,
    preview_selection,
    replace_selection,
)
from synthetic.renderers.review import append_order, tag_inputs
from tests.integration.test_review_evidence import correction, fact
from tests.integration.test_review_service import choose
from tests.review_cases import identity, start_order


@pytest.mark.parametrize("case", ["connection", "absent", "other-row"])
def test_review_cannot_override_current_direction(db, release, tmp_path, case):
    tables = tag_inputs("slate")
    owner, label, required = "F-LEVEL", "Shelf light", False
    if case == "connection":
        tables["pins"] = [{"A": "Shelf dial", "B": "DIAL-A"}]
    else:
        owner, label, required = "F-TAG", "Route tag", True
        tables["logic"] = [{"A": label, "B": "SET socket = slate\nSET while_enabled = TRUE"}]
        if case == "absent":
            tables["logic"][0]["B"] += "\nFUNCTION F-TAG ABSENT"
        else:
            tables["logic"].append({"A": "Shelf light", "B": "FUNCTION F-TAG ABSENT"})
    tables["trim"] = [r for r in tables["trim"] if r["A"] != label]
    files = []
    append_order(tmp_path, "current", tables, files)
    (tmp_path / "manifest.json").write_text(json.dumps(dict(files=files)))
    order = load_native_order(tmp_path / "orders" / "current", release)
    root = next(a for a in order.root_demands if a.function_id == owner)
    assert root.demand_state == "UNDETERMINED" and root.resolution != "CONFLICT"
    repo, base = start_order(db, release, order)
    state = repo.state("DRAFT")
    cmd = ConfirmDemandCommand(
        **identity(base),
        function_id=owner,
        required=required,
        basis="Second inventory",
    )
    with pytest.raises(Conflict, match="DEMAND_CONFLICT"):
        confirm_demand(cmd, repo)
    assert repo.state("DRAFT") == state
    assert len(repo.events("DRAFT")) == 2
    # Confirming the same direction is still allowed.
    same = cmd.model_copy(update={"required": not required})
    child = confirm_demand(same, repo)
    assert child.payload.input_generation == 1
    with pytest.raises(Conflict, match="DEMAND_CONFLICT"):
        confirm_demand(
            ConfirmDemandCommand(
                **identity(child, "reverse"),
                function_id=owner,
                required=required,
                basis=cmd.basis,
            ),
            repo,
        )
    assert len(repo.events("DRAFT")) == 4


def _run(parent=None):
    return Mutation(
        order_id="DRAFT",
        actor="worker",
        key="another-run",
        action="RUN",
        expected_generation=0,
        expected_revision_id=parent,
        reason="Recompute",
        inputs={},
    )


@pytest.mark.parametrize("action", ["clarify", "preview", "replace", "clear"])
def test_review_requires_report_before_writing(db, release, review_case, load_case, action):
    order = load_case("complete") if action == "clear" else review_case("review-tag")
    repo = PostgresRepository(db)
    repo.install(release)
    repo.create(input_snapshot("DRAFT", 0, order), "editor", "start")
    draft = run_pipeline(order, release)
    base = draft.decision
    repo.commit_revision(_run(), base, evidence=RevisionEvidence.from_draft(draft))
    state = repo.state("DRAFT")
    if action == "clear":
        fn, cmd = clear_selection, ClearSelectionCommand(**identity(base), function_id="F-LEVEL")
    elif action == "clarify":
        fn, cmd = clarify_fact, correction(base, fact(base, "socket"), "slate")
    else:
        fn = preview_selection if action == "preview" else replace_selection
        cmd = choose(base, "INK.2")
    with pytest.raises(Conflict, match="VALIDATION_REQUIRED"):
        fn(cmd, repo)
    assert repo.state("DRAFT") == state
    assert len(repo.events("DRAFT")) == 2
    repo.attach_report("DRAFT", draft.validation)
    assert fn(cmd, repo)


def test_unrecorded_parent_cannot_authorize_new_actions(db, release, review_case):
    original = review_case("review-tag")
    repo, base = start_order(db, release, original)
    choice = ReviewedChoice(
        request_hash=canonical_hash("missing-event"),
        source_revision_id=base.decision_revision_id,
        reviewer="unrecorded",
        reason="Test",
        function_id="F-TAG",
        previous_revision_id=None,
        config_revision_id="INK.2",
    )
    context = original.context.model_copy(update={"review": ReviewState(choices=(choice,))})
    draft = run_pipeline(
        original.model_copy(update={"context": context}),
        release,
        parent_revision_id=base.decision_revision_id,
    )
    assert "UNVERIFIED_REVIEW" in {i.code for i in draft.validation.issues}
    current = draft.decision
    repo.commit_revision(
        _run(base.decision_revision_id),
        current,
        report=draft.validation,
        evidence=RevisionEvidence.from_draft(draft),
    )
    state = repo.state("DRAFT")
    cmd = choose(current, "WAX.1")
    answer = correction(current, fact(current, "socket"), "slate")
    for action, attempted in [
        (preview_selection, cmd),
        (replace_selection, cmd),
        (clarify_fact, answer),
    ]:
        with pytest.raises(Conflict, match="UNVERIFIED_REVIEW"):
            action(attempted, repo)
    assert repo.state("DRAFT") == state
    assert len(repo.events("DRAFT")) == 3


def test_clarification_replays_entire_generation(db, release, load_case, tmp_path):
    from busconfig.review.clarifications import apply_answer
    from busconfig.review.service import approve_decision
    from tests.integration.test_review_approval import request

    original = load_case("E01")
    repo, base = start_order(db, release, original)
    cmd = ConfirmDemandCommand(
        **identity(base),
        function_id="F-CALL",
        required=False,
        basis="Signed schedule",
    )
    expected, _ = apply_answer(cmd, repo.evidence(base.decision_revision_id), release)
    tables = tag_inputs("slate")
    tables["trim"] = [row for row in tables["trim"] if row["A"] != "Stop request"]
    files = []
    append_order(tmp_path, "other", tables, files)
    (tmp_path / "manifest.json").write_text(json.dumps(dict(files=files)))
    other = load_native_order(tmp_path / "orders" / "other", release)
    different, _ = apply_answer(
        cmd,
        RevisionEvidence.from_draft(run_pipeline(other, release)),
        release,
    )
    assert expected.context.review == different.context.review
    assert expected.order_snapshot_id != different.order_snapshot_id
    # Simulate a stored worker mix-up. Neither hashing the answer alone nor
    # rechecking the second order's engineering can detect the lost parent.
    change = cmd.mutation()
    repo.advance(change, input_snapshot("DRAFT", 1, different))
    draft = run_pipeline(
        different,
        release,
        parent_revision_id=base.decision_revision_id,
        input_generation=1,
        authorized_review_hash=canonical_hash(different.context.review),
    )
    assert draft.validation.approval_eligible
    repo.commit_revision(
        change.model_copy(update={"action": "REVIEW", "expected_generation": 1}),
        draft.decision,
        evidence=RevisionEvidence.from_draft(draft),
        report=draft.validation,
    )
    with pytest.raises(Conflict, match="UNVERIFIED_REVIEW"):
        approve_decision(request(repo, draft.decision), repo)
    assert repo.current_approval("DRAFT") is None
    assert len(repo.events("DRAFT")) == 4


def test_answer_cannot_change_parent_knowledge(db, release, review_case, review_bundle, tmp_path):
    import shutil

    from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
    from busconfig.review.clarifications import apply_answer
    from busconfig.review.service import approve_decision
    from synthetic.renderers.review import render_indicator_rules
    from tests.integration.test_review_approval import request

    src = shutil.copytree(review_bundle / "knowledge", tmp_path / "knowledge")
    inputs = KnowledgeInputs.model_validate_json(render_indicator_rules(src).read_bytes())
    second = compile_knowledge(inputs, directory=src).validated_snapshot()
    repo, base = start_order(db, release, review_case("review-tag"))
    repo.install(second)
    assert second.snapshot_id != release.snapshot_id
    cmd = correction(base, fact(base, "socket"), "slate")
    answer, _ = apply_answer(cmd, repo.evidence(base.decision_revision_id), release)
    change = cmd.mutation()
    repo.advance(change, input_snapshot("DRAFT", 1, answer))
    draft = run_pipeline(
        answer,
        second,
        parent_revision_id=base.decision_revision_id,
        input_generation=1,
        authorized_review_hash=canonical_hash(answer.context.review),
    )
    assert draft.validation.approval_eligible
    repo.commit_revision(
        change.model_copy(update={"action": "REVIEW", "expected_generation": 1}),
        draft.decision,
        evidence=RevisionEvidence.from_draft(draft),
        report=draft.validation,
    )
    with pytest.raises(Conflict, match="UNVERIFIED_REVIEW"):
        approve_decision(request(repo, draft.decision), repo)
    assert repo.current_approval("DRAFT") is None
