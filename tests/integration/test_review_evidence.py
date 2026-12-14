"""Recompute from reviewed inputs and the retained native ledger."""

import pytest

from busconfig.domain.contracts import ValueState
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.persistence.records import Conflict
from busconfig.review.commands import ClarifyFactCommand, ConfirmDemandCommand
from busconfig.review.service import clarify_fact, confirm_demand
from tests.review_cases import identity, start_order


def fact(base, key, *, owner=None, order=None):
    return next(
        f
        for f in base.payload.facts
        if f.property == key
        and (
            owner is None
            or any(
                i.instance_id == f.subject_id and i.function_id == owner for i in order.instances
            )
        )
    )


def correction(base, source, value, key="new"):
    return ClarifyFactCommand(
        **identity(base, key),
        fact_id=source.fact_id,
        value=value,
        basis="Current inspection sheet 52, row 7.",
    )


def test_clarification_retains_native_ledger_and_rechecks_every_alternative(
    db, release, review_case
):
    order = review_case("review-tag")
    repo, base = start_order(db, release, order)
    old = fact(base, "socket")
    cmd = correction(base, old, "slate")
    result = clarify_fact(cmd, repo)
    assert clarify_fact(cmd, repo) == result
    assert dict(result.payload.selections) == {"F-TAG": "INK.1"}
    assert result.payload.parent_revision_id == base.decision_revision_id
    assert repo.report(result.decision_revision_id).approval_eligible
    assert repo.state("DRAFT").input_generation == result.payload.input_generation == 1
    proof = repo.evidence(result.decision_revision_id)
    assert proof.order.source_blocks == order.source_blocks
    assert proof.order.assertions == order.assertions
    updated = fact(result, "socket")
    assert updated.assertion_ids == old.assertion_ids
    assert updated.review_state == "CONFIRMED" and updated.value == "slate"
    (edit,) = proof.order.context.review.facts
    assert edit.request_hash == canonical_hash(cmd.mutation())
    assert edit.basis == cmd.basis
    assert edit.request_hash in result.payload.evidence_ids
    assert proof.impact.changed_check_ids and "F-TAG" in proof.impact.affected_function_ids
    assert any(
        edit.request_hash in check.evidence_ids
        for check in repo.report(result.decision_revision_id).checks
    )
    assert canonical_json(repo.snapshot("DRAFT", 0)) != canonical_json(repo.snapshot("DRAFT", 1))
    assert fact(repo.revision(base.decision_revision_id), "socket").value == "chalk"
    restored = clarify_fact(correction(result, updated, "chalk", "back"), repo)
    assert restored.payload.input_generation == 2
    assert not restored.payload.selections
    assert clarify_fact(cmd, repo) == result
    with pytest.raises(Conflict, match="IDEMPOTENCY_CONFLICT"):
        clarify_fact(cmd.model_copy(update={"value": "chalk"}), repo)


def test_missing_fact_never_infers_false_and_accepts_a_scoped_answer(db, release, review_case):
    order = review_case("review-missing")
    repo, base = start_order(db, release, order)
    old = fact(base, "Socket", owner="F-TAG", order=order)
    assert old.value_state == ValueState.MISSING and old.value is None
    assert not base.payload.selections
    child = clarify_fact(correction(base, old, "slate"), repo)
    assert dict(child.payload.selections) == {"F-TAG": "INK.1"}
    assert fact(child, "socket").assertion_ids == old.assertion_ids
    assert repo.report(child.decision_revision_id).approval_eligible
    assert all(f.value is None for f in child.payload.facts if f.property == "Socket")


def test_resolved_dispute_retains_both_sources(db, load_case, release):
    order = load_case("E19")
    repo, base = start_order(db, release, order)
    old = fact(base, "binding")
    assert old.value_state == ValueState.CONFLICT and len(old.assertion_ids) == 2
    child = clarify_fact(correction(base, old, "DIAL-A"), repo)
    changed = fact(child, "binding")
    assert changed.value == "DIAL-A" and changed.assertion_ids == old.assertion_ids
    proof = repo.evidence(child.decision_revision_id)
    assert proof.order.assertions == order.assertions
    assert "SOURCE_CONFLICT" not in {i.code for i in proof.order.issues}
    assert dict(child.payload.selections) == {"F-LEVEL": "LEVEL-A.1"}
    assert not repo.report(child.decision_revision_id).approval_eligible


def test_correction_is_typed_and_does_not_overwrite_signatures(db, release, load_case):
    repo, base = start_order(db, release, load_case("complete"))
    for prop, val in [
        ("ignore_asleep", 0),
        ("ignore_asleep", "false"),
        ("binding", " "),
        ("Signed by", "somebody"),
        ("Fitted", False),
        ("binding", False),
    ]:
        with pytest.raises(Conflict, match="INVALID_FACT"):
            clarify_fact(correction(base, fact(base, prop), val), repo)
    assert repo.state("DRAFT").input_generation == 0
    updated = clarify_fact(correction(base, fact(base, "ignore_asleep"), False), repo)
    assert fact(updated, "ignore_asleep").value is False
    assert not repo.report(updated.decision_revision_id).approval_eligible


def test_reviewed_demand_only_resolves_unsettled_functions(db, release, load_case):
    repo, base = start_order(db, release, load_case("E01"))

    def resolve(current, owner, required):
        return confirm_demand(
            ConfirmDemandCommand(
                **identity(current, owner),
                function_id=owner,
                required=required,
                basis="Current signed inventory 2",
            ),
            repo,
        )

    with pytest.raises(Conflict, match="DEMAND_CONFLICT"):
        resolve(base, "F-LEVEL", False)
    current = base
    for owner in ("F-CALL", "F-LAMP", "F-TAG", "F-BEACON"):
        current = resolve(current, owner, False)
        assert (
            next(r for r in current.payload.assessments if r.function_id == owner).resolution
            == "EXCLUDED"
        )
    assert current.payload.input_generation == 4
    assert repo.report(current.decision_revision_id).approval_eligible
    assert not repo.report(base.decision_revision_id).approval_eligible


def test_accepted_clarification_before_crash_is_stale_and_retryable(
    db, release, review_case, monkeypatch
):
    repo, base = start_order(db, release, review_case("review-tag"))
    cmd = correction(base, fact(base, "socket"), "slate")

    def interrupt(*args, **kwargs):
        assert repo.state("DRAFT").input_generation == 1
        raise RuntimeError("interrupted")

    with monkeypatch.context() as patch:
        patch.setattr("busconfig.review.service.run_pipeline", interrupt)
        with pytest.raises(RuntimeError, match="interrupted"):
            clarify_fact(cmd, repo)
    assert repo.state("DRAFT").working_revision_id == base.decision_revision_id
    assert [e.request.action for e in repo.events("DRAFT")] == ["CREATE", "RUN", "CLARIFY"]
    child = clarify_fact(cmd, repo)
    assert clarify_fact(cmd, repo) == child
    assert child.payload.input_generation == 1
    assert [e.request.action for e in repo.events("DRAFT")] == [
        "CREATE",
        "RUN",
        "CLARIFY",
        "REVIEW",
    ]


def manual_case(review_case, review_bundle):
    from busconfig.orders import native
    from busconfig.orders.interpreter import interpret_order
    from busconfig.orders.linker import resolve_links

    raw = review_case("review-manual")
    source = review_bundle / "orders" / "review-manual"
    parsed = [
        native._parse(doc.model_copy(update={"original_path": str(source / doc.original_path)}))
        for doc in raw.source_documents
    ]
    ctx = raw.context.model_copy(update={"signal_ids": ("BUTTON", "LAMP")})
    return resolve_links(interpret_order(parsed, ctx), raw.registry)


def manual_command(repo, base, ref="INK.1", reason="UNVERIFIED_BEHAVIOR", conclusion="PASS"):
    from busconfig.review.commands import ManualVerificationCommand

    proof = repo.evidence(base.decision_revision_id)
    check = next(
        c
        for group in proof.preparation.assessments.values()
        for a in group
        if a.config_revision_id == ref
        for c in a.checks
        if c.reason == reason
    )
    return ManualVerificationCommand(
        **identity(base),
        check_id=check.check_id,
        config_revision_id=ref,
        expected_check_hash=canonical_hash(check),
        tested_scope="Both transitions on one route tag with signal BUTTON",
        basis="Bench report 7, observed LAMP asserted on press.",
        conclusion=conclusion,
    )


@pytest.mark.parametrize("conclusion", ["PASS", "FAIL"])
def test_scoped_manual_verification_is_replayed(
    db, release, review_case, review_bundle, conclusion
):
    from busconfig.review.service import verify_manually
    from busconfig.validation.order import validate_order

    repo, base = start_order(db, release, manual_case(review_case, review_bundle))
    assert not base.payload.selections
    cmd = manual_command(repo, base, conclusion=conclusion)
    child = verify_manually(cmd, repo)
    assert child == verify_manually(cmd, repo)
    assert child.payload.input_generation == 1
    proof = repo.evidence(child.decision_revision_id)
    report = validate_order(
        proof.order,
        proof.plan,
        release,
        decision=child,
        authorized_review_hash=canonical_hash(proof.order.context.review),
    )
    assert report == repo.report(child.decision_revision_id)
    assert report.approval_eligible is (conclusion == "PASS")
    assert dict(child.payload.selections) == ({"F-TAG": "INK.1"} if conclusion == "PASS" else {})
    check = next(
        c
        for group in proof.preparation.assessments.values()
        for a in group
        for c in a.checks
        if c.check_id == cmd.check_id
    )
    assert check.method == "MANUAL_REVIEW" and check.outcome == conclusion
    assert check.verification_scope == cmd.tested_scope
    assert canonical_hash(cmd.mutation()) in check.evidence_ids
    assert not repo.report(base.decision_revision_id).approval_eligible
    revised = clarify_fact(correction(child, fact(child, "socket"), "slate"), repo)
    assert not repo.report(revised.decision_revision_id).approval_eligible
    assert not repo.evidence(revised.decision_revision_id).order.context.review.manual


def test_hard_failure_not_overridable_by_review(db, release, review_case, review_bundle):
    from busconfig.review.service import verify_manually

    repo, base = start_order(db, release, manual_case(review_case, review_bundle))
    hard = manual_command(repo, base, "INK.2", "EQ")
    cmd = manual_command(repo, base)
    for rejected in (
        hard,
        cmd.model_copy(update={"check_id": "fake"}),
        cmd.model_copy(update={"config_revision_id": "INK.2"}),
        cmd.model_copy(update={"expected_check_hash": canonical_hash("stale")}),
    ):
        with pytest.raises(Conflict, match="INVALID_VERIFICATION"):
            verify_manually(rejected, repo)
    assert repo.state("DRAFT").input_generation == 0
    assert len(repo.events("DRAFT")) == 2


def test_resolved_gap_still_blocks_approval(db, release, review_case):
    from busconfig.review.commands import ConfirmGapCommand
    from busconfig.review.service import confirm_gap

    repo, base = start_order(db, release, review_case("review-gap"))
    search = repo.evidence(base.decision_revision_id).preparation.packets["F-TAG"].candidates.search
    cmd = ConfirmGapCommand(
        **identity(base), function_id="F-TAG", expected_search_hash=canonical_hash(search)
    )
    with pytest.raises(Conflict, match="INVALID_GAP"):
        confirm_gap(
            cmd.model_copy(update={"expected_search_hash": canonical_hash("incomplete")}), repo
        )
    result = confirm_gap(cmd, repo)
    assert confirm_gap(cmd, repo) == result
    assert not result.payload.selections and result.payload.input_generation == 0
    assessment = next(a for a in result.payload.assessments if a.function_id == "F-TAG")
    assert assessment.resolution == "LIBRARY_GAP_CONFIRMED"
    assert not repo.report(result.decision_revision_id).approval_eligible
    assert canonical_hash(cmd.mutation()) in result.payload.evidence_ids


def test_incomplete_requirements_cannot_confirm_a_gap(db, release, load_case):
    from busconfig.review.commands import ConfirmGapCommand
    from busconfig.review.service import confirm_gap

    repo, base = start_order(db, release, load_case("M35-r1"))
    search = (
        repo.evidence(base.decision_revision_id).preparation.packets["F-BEACON"].candidates.search
    )
    assert search.complete
    cmd = ConfirmGapCommand(
        **identity(base), function_id="F-BEACON", expected_search_hash=canonical_hash(search)
    )
    with pytest.raises(Conflict, match="INVALID_GAP"):
        confirm_gap(cmd, repo)
    assert len(repo.events("DRAFT")) == 2


def test_simultaneous_answers_advance_once(db, release, review_case, monkeypatch):
    from tests.integration.test_concurrency import simultaneous

    repo, base = start_order(db, release, review_case("review-tag"))
    cmd = correction(base, fact(base, "socket"), "slate")

    def apply(other):
        return clarify_fact(cmd, other)

    left, right = simultaneous(db, monkeypatch, [apply, apply])
    assert left == right and left.payload.input_generation == 1
    assert len(repo.events("DRAFT")) == 4
    assert repo.state("DRAFT").working_revision_id == left.decision_revision_id


def test_clarification_pins_cannot_be_stripped_on_a_later_choice(db, release, review_case):
    from busconfig.persistence.evidence import input_snapshot
    from busconfig.review.service import replace_selection
    from tests.integration.test_review_service import choose

    original = review_case("review-tag")
    repo, base = start_order(db, release, original)
    cmd = correction(base, fact(base, "socket"), "chalk")
    child = clarify_fact(cmd, repo)
    chosen = replace_selection(choose(child, "INK.2"), repo)
    proof = repo.evidence(chosen.decision_revision_id)
    assert proof.order.context.review.facts and proof.order.context.review.choices
    assert repo.report(chosen.decision_revision_id).approval_eligible
    source = repo.snapshot("DRAFT", 1)
    assert canonical_json(source) == canonical_json(input_snapshot("DRAFT", 1, proof.order))
    assert canonical_json(source) != canonical_json(input_snapshot("DRAFT", 1, original))
    stale = correction(base, fact(base, "socket"), "slate", "late")
    with pytest.raises(Conflict, match="STALE_GENERATION"):
        clarify_fact(stale, repo)
    assert repo.state("DRAFT").working_revision_id == chosen.decision_revision_id
