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


@pytest.mark.parametrize("case", ["connection", "absent", "other-row", "matching-row"])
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
            item = label if case == "matching-row" else "Shelf light"
            tables["logic"].append({"A": item, "B": "FUNCTION F-TAG ABSENT"})
    tables["trim"] = [r for r in tables["trim"] if r["A"] != label]
    files = []
    append_order(tmp_path, "current", tables, files)
    (tmp_path / "manifest.json").write_text(json.dumps(dict(files=files)))
    order = load_native_order(tmp_path / "orders" / "current", release)
    root = next(a for a in order.root_demands if a.function_id == owner)
    assert root.demand_state == "UNDETERMINED"
    assert (root.resolution == "CONFLICT") == (case == "other-row")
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
    if case == "other-row":
        # A negative on another function's row cannot settle either owner.
        assert {i.resolution_target for i in order.issues if i.code == "SOURCE_CONFLICT"} == {
            "F-LEVEL",
            "F-TAG",
        }
        for target in ("F-LEVEL", "F-TAG"):
            for value in (False, True):
                with pytest.raises(Conflict, match="DEMAND_CONFLICT"):
                    confirm_demand(
                        cmd.model_copy(update={"function_id": target, "required": value}), repo
                    )
        assert repo.state("DRAFT") == state
        assert len(repo.events("DRAFT")) == 2
        return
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


def test_order_wide_parse_loss_cannot_confirm_a_local_gap(db, release, tmp_path):
    from hashlib import sha256

    from openpyxl import load_workbook

    from busconfig.domain.contracts import GapConfirmation, ReviewState
    from busconfig.review.commands import ConfirmGapCommand
    from busconfig.review.service import confirm_gap

    tables = tag_inputs("basalt")
    tables["pins"] = [{"A": "Shelf dial", "B": None}]
    files = []
    append_order(tmp_path, "missing", tables, files)
    pins = next(item for item in files if item["role"] == "pins")
    filename = tmp_path / pins["path"]
    book = load_workbook(filename)
    book.create_sheet("extra").append(["Route tag", "other socket"])
    book.save(filename)
    book.close()
    pins["sha256"] = sha256(filename.read_bytes()).hexdigest()
    (tmp_path / "manifest.json").write_text(json.dumps(dict(files=files)))
    order = load_native_order(tmp_path / "orders" / "missing", release)
    assert not order.residual_demands
    assert any(i.code == "PARSE_INCOMPLETE" and i.severity == "BLOCKING" for i in order.issues)
    repo, base = start_order(db, release, order)
    proof = repo.evidence(base.decision_revision_id)
    packet = proof.preparation.packets["F-TAG"]
    search = packet.candidates.search
    assert search.complete and proof.plan.search.complete and not packet.context.issues
    cmd = ConfirmGapCommand(
        **identity(base), function_id="F-TAG", expected_search_hash=canonical_hash(search)
    )
    before = repo.state("DRAFT")
    with pytest.raises(Conflict, match="INVALID_GAP"):
        confirm_gap(cmd, repo)
    assert repo.state("DRAFT") == before
    assert len(repo.events("DRAFT")) == 2
    # Replaying a stored confirmation must apply the same global check.
    record = GapConfirmation(
        request_hash=canonical_hash(cmd.mutation()),
        source_revision_id=base.decision_revision_id,
        reviewer=cmd.actor,
        reason=cmd.reason,
        function_id="F-TAG",
        knowledge_snapshot_id=release.snapshot_id,
        expected_search_hash=cmd.expected_search_hash,
    )
    context = order.context.model_copy(update={"review": ReviewState(gaps=(record,))})
    replay = run_pipeline(order.model_copy(update={"context": context}), release)
    assert all(a.resolution != "LIBRARY_GAP_CONFIRMED" for a in replay.plan.assessments)
    assert not replay.validation.approval_eligible


@pytest.mark.parametrize(
    "source", ["logic", "current", "no-signature", "blank", "historical", "planned"]
)
def test_current_binding_and_signed_exclusion_have_one_rule(db, release, tmp_path, source):
    from busconfig.review.service import approve_decision
    from tests.integration.test_review_approval import request

    tables = tag_inputs("slate")
    if source in {"logic", "no-signature"}:
        tables["logic"].append({"A": "Shelf light", "B": "SET binding = DIAL-A"})
        if source == "no-signature":
            tables["trim"] = [r for r in tables["trim"] if r["A"] != "Shelf light"]
    else:
        pins = {"A": "Shelf dial", "B": None}
        if source != "blank":
            pins[{"current": "B", "historical": "D", "planned": "E"}[source]] = "DIAL-A"
        tables["pins"] = [pins]
    files = []
    append_order(tmp_path, "wiring", tables, files)
    (tmp_path / "manifest.json").write_text(json.dumps(dict(files=files)))
    order = load_native_order(tmp_path / "orders" / "wiring", release)
    repo, base = start_order(db, release, order)
    report = repo.report(base.decision_revision_id)
    assessment = next(a for a in base.payload.assessments if a.function_id == "F-LEVEL")
    if source in {"historical", "planned", "blank"}:
        assert assessment.resolution == "EXCLUDED"
        assert report.approval_eligible
        assert approve_decision(request(repo, base), repo) == repo.current_approval("DRAFT")
        return
    if source == "no-signature":
        answer = ConfirmDemandCommand(
            **identity(base), function_id="F-LEVEL", required=False, basis="Second inventory"
        )
        with pytest.raises(Conflict, match="DEMAND_CONFLICT"):
            confirm_demand(answer, repo)
    else:
        assert assessment.resolution == "CONFLICT"
        refs = {ref for f in order.facts if f.property == "binding" for ref in f.assertion_ids}
        assert refs and any(
            issue.code == "SOURCE_CONFLICT"
            and issue.resolution_target == "F-LEVEL"
            and refs.issubset(issue.evidence_ids)
            for issue in report.issues
        )
    assert not report.approval_eligible
    with pytest.raises(Conflict, match="APPROVAL_BLOCKED"):
        approve_decision(request(repo, base), repo)
    assert repo.current_approval("DRAFT") is None
    assert len(repo.events("DRAFT")) == 2
