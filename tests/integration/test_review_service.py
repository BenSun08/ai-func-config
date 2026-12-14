"""Reviewer actions on native evidence and real PostgreSQL transactions."""

import pytest
from pydantic import ValidationError

from busconfig.persistence.records import Conflict
from busconfig.review.commands import ClearSelectionCommand, ReplaceSelectionCommand
from busconfig.review.service import clear_selection, preview_selection, replace_selection
from tests.review_cases import identity, start_order


def choose(before, config, key="first", owner="F-TAG"):
    return ReplaceSelectionCommand(
        **identity(before, key), function_id=owner, config_revision_id=config
    )


def test_replace_never_appends_second_choice(db, release, review_case):
    repo, base = start_order(db, release, review_case("review-tag"))
    assert not base.payload.selections
    assert not repo.report(base.decision_revision_id).approval_eligible
    first = replace_selection(choose(base, "INK.2"), repo)
    assert dict(first.payload.selections) == {"F-TAG": "INK.2"}
    assert repo.report(first.decision_revision_id).approval_eligible
    cmd = choose(first, "WAX.1", "second")
    impact = preview_selection(cmd, repo)
    assert repo.state(cmd.order_id).working_revision_id == first.decision_revision_id
    assert impact.before == {"F-TAG": "INK.2"} and impact.after == {"F-TAG": "WAX.1"}
    assert "F-TAG" in impact.affected_function_ids
    second = replace_selection(cmd, repo)
    assert second == replace_selection(cmd, repo)
    assert dict(second.payload.selections) == {"F-TAG": "WAX.1"}
    assert second.payload.parent_revision_id == first.decision_revision_id
    assert repo.revision(first.decision_revision_id) == first
    assert repo.report(second.decision_revision_id).approval_eligible
    assert repo.evidence(second.decision_revision_id).impact == impact
    last = repo.events(cmd.order_id)[-1]
    assert last.request.actor == "inspector" and last.request.reason == cmd.reason
    assert last.request.expected_revision_id == first.decision_revision_id
    with db.connect() as c:
        rows = c.execute(
            "SELECT * FROM selection WHERE decision_revision_id=%s", (second.decision_revision_id,)
        ).fetchall()
    assert len(rows) == 1 and rows[0]["config_revision_id"] == "WAX.1"
    with pytest.raises(Conflict, match="IDEMPOTENCY"):
        replace_selection(cmd.model_copy(update={"reason": "changed"}), repo)
    with pytest.raises(Conflict, match="STALE_REVISION"):
        replace_selection(choose(first, "INK.2", "later"), repo)


def test_clear_required_function_blocks_approval(db, release, load_case):
    repo, base = start_order(db, release, load_case("complete"))
    cmd = ClearSelectionCommand(**identity(base), function_id="F-LEVEL")
    child = clear_selection(cmd, repo)
    assert clear_selection(cmd, repo) == child
    assert not child.payload.selections
    report = repo.report(child.decision_revision_id)
    assert not report.approval_eligible
    assert "MISSING_REQUIRED_SELECTION" in {i.code for i in report.issues}
    assert repo.report(base.decision_revision_id).approval_eligible
    first = replace_selection(choose(child, "LEVEL-A.1", "restore", "F-LEVEL"), repo)
    assert dict(first.payload.selections) == dict(base.payload.selections)
    assert first.payload_hash != base.payload_hash


def test_wrong_function_choice_rejected(db, release, load_case):
    repo, base = start_order(db, release, load_case("complete"))
    for candidate, code in (
        ("WAX.1", "CONFIG_FUNCTION_MISMATCH"),
        ("missing", "CONFIG_NOT_IN_SNAPSHOT"),
        ("LEVEL-B.1", "INELIGIBLE_SELECTION"),
    ):
        with pytest.raises(Conflict, match=code):
            replace_selection(choose(base, candidate, "wrong", "F-LEVEL"), repo)
    with pytest.raises(Conflict, match="UNJUSTIFIED_SELECTION"):
        replace_selection(choose(base, "WAX.1"), repo)
    assert repo.state("DRAFT").working_revision_id == base.decision_revision_id
    assert len(repo.events("DRAFT")) == 2
    for invalid in (None, ["LEVEL-A.1", "LEVEL-B.1"], "LEVEL-A.1,LEVEL-B.1"):
        with pytest.raises(ValidationError):
            choose(base, invalid)


def test_rejects_locally_valid_choice_with_unverified_signal_connection(db, release, review_case):
    repo, base = start_order(db, release, review_case("review-counter"))
    assert dict(base.payload.selections) == {"F-CALL": "STORE.1"}
    before = repo.evidence(base.decision_revision_id)
    assert any("RESOURCE_CONFLICT" in branch.reasons for branch in before.plan.rejected_branches)
    cmd = choose(base, "SEND.1", "send", "F-CALL")
    for action in (preview_selection, replace_selection):
        with pytest.raises(Conflict, match="SELECTION_CONFLICT"):
            action(cmd, repo)
    assert repo.state("DRAFT").working_revision_id == base.decision_revision_id
    assert len(repo.events("DRAFT")) == 2


def test_removed_parent_drops_conditional_demand(db, release, load_case):
    repo, base = start_order(db, release, load_case("M42-r2"))
    child = replace_selection(choose(base, "STORE.1", "local", "F-CALL"), repo)
    proof = repo.evidence(child.decision_revision_id)
    (parent,) = proof.order.context.selection_sources
    assert parent.scope == "HISTORICAL_REFERENCE" and "FOLLOW.1" in parent.parent_rules
    assert {r.config_revision_id for r in parent.rows} == {"SEND.1", "PULSE.1"}
    assert dict(child.payload.selections) == {"F-CALL": "STORE.1"}
    assert not proof.plan.active_derived_requirements and not proof.plan.dependency_edges
    assert (
        next(a for a in proof.plan.assessments if a.function_id == "F-LAMP").demand_state
        == "UNDETERMINED"
    )


def test_live_replacement_drops_conditional_child(db, review_bundle, review_case, tmp_path):
    import shutil

    from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
    from synthetic.renderers.review import render_indicator_rules

    src = shutil.copytree(review_bundle / "knowledge", tmp_path / "knowledge")
    inputs = KnowledgeInputs.model_validate_json(render_indicator_rules(src).read_bytes())
    knowledge = compile_knowledge(inputs, directory=src).validated_snapshot()
    repo, base = start_order(db, knowledge, review_case("review-indicator"))
    first = replace_selection(choose(base, "INK.2"), repo)
    assert dict(first.payload.selections) == {"F-TAG": "INK.2", "F-LAMP": "DC.1"}
    cmd = choose(first, "WAX.1", "wax")
    preview = preview_selection(cmd, repo)
    assert set(preview.affected_function_ids) >= {"F-TAG", "F-LAMP"}
    assert "INDICATOR.1" in preview.removed_rules
    child = replace_selection(cmd, repo)
    assert dict(child.payload.selections) == {"F-TAG": "WAX.1"}
    proof = repo.evidence(child.decision_revision_id)
    assert not proof.plan.dependency_edges
    assert not proof.plan.active_derived_requirements
    assert (
        next(a for a in proof.plan.assessments if a.function_id == "F-LAMP").demand_state
        == "UNDETERMINED"
    )


def test_clear_leaves_independent_selections(db, release, load_case):
    repo, base = start_order(db, release, load_case("M41-r1"))
    assert dict(base.payload.selections) == {"F-CALL": "STORE.1", "F-LAMP": "DC.1"}
    child = clear_selection(ClearSelectionCommand(**identity(base), function_id="F-CALL"), repo)
    assert dict(child.payload.selections) == {"F-LAMP": "DC.1"}
    proof = repo.evidence(child.decision_revision_id)
    assert not proof.impact.approval_eligible
    assert "F-CALL" in proof.impact.affected_function_ids
    cmd = ClearSelectionCommand(**identity(child, "second"), function_id="F-CALL")
    with pytest.raises(Conflict, match="NO_SELECTION"):
        clear_selection(cmd, repo)


def test_reviewed_choices_require_external_attestation(db, release, review_case):
    from busconfig.domain.serialization import canonical_hash
    from busconfig.validation.order import validate_order

    repo, base = start_order(db, release, review_case("review-tag"))
    cmd = choose(base, "INK.2")
    child = replace_selection(cmd, repo)
    proof = repo.evidence(child.decision_revision_id)
    (choice,) = proof.order.context.review.choices
    assert choice.request_hash == canonical_hash(cmd.mutation())
    assert choice.request_hash in child.payload.evidence_ids
    assert choice.source_revision_id == base.decision_revision_id
    for invalid in (None, canonical_hash({"someone": "else"})):
        report = validate_order(
            proof.order, proof.plan, release, decision=child, authorized_review_hash=invalid
        )
        assert not report.approval_eligible
        assert "UNVERIFIED_REVIEW" in {i.code for i in report.issues}
    approved = validate_order(
        proof.order,
        proof.plan,
        release,
        decision=child,
        authorized_review_hash=canonical_hash(proof.order.context.review),
    )
    assert approved == repo.report(child.decision_revision_id)
    assert approved.approval_eligible


def test_retry_after_fast_read_uses_original_result(db, release, review_case, monkeypatch):
    repo, base = start_order(db, release, review_case("review-tag"))
    cmd = choose(base, "INK.2")
    original = replace_selection(cmd, repo)
    changed = replace_selection(choose(original, "WAX.1", "second"), repo)
    # Simulate another writer completing both commands between prior and state.
    real = type(repo).prior
    calls = []

    def delayed(self, request):
        calls.append(request)
        return None if len(calls) == 1 else real(self, request)

    monkeypatch.setattr(type(repo), "prior", delayed)
    assert replace_selection(cmd, repo) == original
    assert repo.state(cmd.order_id).working_revision_id == changed.decision_revision_id
    assert len(repo.events(cmd.order_id)) == 4


def test_same_review_key_in_two_sessions_returns_one_child(db, release, review_case, monkeypatch):
    from tests.integration.test_concurrency import simultaneous

    repo, base = start_order(db, release, review_case("review-tag"))
    command = choose(base, "WAX.1")

    def submit(other):
        return replace_selection(command, other)

    left, right = simultaneous(db, monkeypatch, [submit, submit])
    assert left == right
    assert repo.state("DRAFT").working_revision_id == left.decision_revision_id
    assert len(repo.events("DRAFT")) == 3


def test_impact_includes_non_dependency_rules_in_both_directions(
    db, review_case, review_bundle, tmp_path
):
    import shutil

    from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
    from busconfig.review.service import clarify_fact
    from synthetic.renderers.review import render_lamp_demand
    from tests.integration.test_review_evidence import correction, fact

    src = shutil.copytree(review_bundle / "knowledge", tmp_path / "knowledge")
    inputs = KnowledgeInputs.model_validate_json(render_lamp_demand(src).read_bytes())
    knowledge = compile_knowledge(inputs, directory=src).validated_snapshot()
    repo, base = start_order(db, knowledge, review_case("review-tag"))
    active = clarify_fact(correction(base, fact(base, "socket"), "slate"), repo)
    proof = repo.evidence(active.decision_revision_id)
    assert proof.plan.active_derived_requirements and not proof.plan.dependency_edges
    assert "DEPENDENCY_CONFLICT" in {
        issue.code for issue in repo.report(active.decision_revision_id).issues
    }
    assert proof.impact.added_rules == ("LIGHT.1",)
    assert not proof.impact.removed_rules
    assert {"F-LAMP", "F-TAG"} <= set(proof.impact.affected_function_ids)
    reset = clarify_fact(correction(active, fact(active, "socket"), "chalk", "reset"), repo)
    removed = repo.evidence(reset.decision_revision_id)
    assert not removed.plan.active_derived_requirements
    assert removed.impact.removed_rules == ("LIGHT.1",)
    assert not removed.impact.added_rules
    assert {"F-LAMP", "F-TAG"} <= set(removed.impact.affected_function_ids)
    assert set(proof.impact.changed_requirements) == set(removed.impact.changed_requirements)
