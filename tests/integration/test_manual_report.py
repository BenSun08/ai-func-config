"""Every displayed manual PASS must match the subject that the reviewer checked."""

import pytest

from busconfig.domain.reviews import manual_report_mismatch
from busconfig.export.workbook import render_workbook
from busconfig.persistence.records import Conflict
from tests.integration.test_manual_versions import _approve, _create, _run, _submit
from tests.integration.test_workbook_proof import supplement


def manual_pass(site, review_bundle, release):
    _create(site, release, review_bundle)
    first = _run(site, release, 1)
    rid = _submit(site, first, "PASS")["decision_revision_id"]
    assert site.get("/decisions/" + rid)["can_approve"]
    report = site.runner.repo.report(rid)
    (check,) = [c for c in report.checks if c.method == "MANUAL_REVIEW"]
    return report, check


def changed_check(report, check, **changes):
    changed = check.model_copy(update=changes)
    return supplement(
        report, (changed if c.check_id == check.check_id else c for c in report.checks)
    )


def test_manual_pass_requires_the_original_check(site, review_bundle, release, tmp_path):
    original, check = manual_pass(site, review_bundle, release)
    repo = site.runner.repo
    rid = original.decision_revision_id
    decision = repo.revision(rid)
    review = repo.evidence(rid).order.context.review
    selected = decision.payload.selections

    def mismatch(report):
        return manual_report_mismatch(review, selected, report)

    # The same ID, tested scope and request hash do not identify the original
    # comparison when its instance, requirement or typed inputs have changed.
    assert not mismatch(original)
    subjects = (
        ("instance_id", "P-OTHER"),
        ("requirement_ids", ("REQ-OTHER",)),
        ("comparator", "another-comparator"),
    )
    for field, value in (
        *subjects,
        ("evidence_ids", (*check.evidence_ids, "EXTRA-SOURCE")),
        ("operands", check.operands.model_copy(update={"order_value": False})),
        ("applicable", None),
        ("reason", "DIFFERENT_SCOPE"),
        ("counterexample", {"value": 0}),
        ("verification_scope", "different recorded test"),
    ):
        updated = changed_check(original, check, **{field: value})
        assert updated.report_hash != original.report_hash
        assert mismatch(updated), field

    # A duplicate with a new ID is not an independent verification.
    extra = check.model_copy(update={"check_id": "EXTRA-MANUAL"})
    legacy = extra.model_copy(
        update={
            "method": None,
            "comparator": "MANUAL_REVIEW",
            "reason": None,
            "evidence_ids": ("S1",),
        }
    )
    assert legacy.effective_method == extra.effective_method == "MANUAL_REVIEW"
    # A manual request cannot also count as independent automated evidence.
    relabelled = extra.model_copy(update={"method": "EXACT_FIELD", "reason": "SAME_VALUE"})
    for additional in (extra, legacy, relabelled):
        assert additional.independently_supported
        assert mismatch(supplement(original, (*original.checks, additional)))
    assert manual_report_mismatch(None, selected, original)

    for field, value in subjects:
        attached = repo.attach_report("TRIAL", changed_check(original, check, **{field: value}))
        info = site.get("/decisions/" + rid)
        assert info["validation_hash"] == attached.report_hash and info["approval_eligible"]
        assert info["state"] == "DRAFT" and not info["can_approve"] and info["manual_mismatch"]
        assert _approve(site, info, field, 409)["code"] == "REPORT_REPLAY_MISMATCH"
        with pytest.raises(Conflict, match="CHECK_MISMATCH"):
            render_workbook(decision, attached, tmp_path / "invalid.xlsx", repo=repo)

    assert not (tmp_path / "invalid.xlsx").exists()
    assert site.get("/orders/TRIAL")["current_approval"] is None


def test_ineligible_supplement_must_still_identify_a_claimed_manual_pass(
    site, review_bundle, release, tmp_path
):
    from tests.integration.test_workbook_export import produce

    original, check = manual_pass(site, review_bundle, release)
    repo = site.runner.repo
    rid = original.decision_revision_id
    decision = repo.revision(rid)
    path = "/decisions/" + rid

    def attach(report):
        draft = report.model_copy(update={"approval_eligible": False, "report_hash": None})
        attached = repo.attach_report("TRIAL", draft)
        info = site.get(path)
        assert info["validation_hash"] == attached.report_hash
        assert info["state"] == "DRAFT" and not info["can_approve"]
        return info, attached

    # A partial draft that does not claim a reviewed PASS remains printable.
    for name, checks in (("intact", original.checks), ("omitted", ())):
        info, _ = attach(supplement(original, checks))
        assert not info["manual_mismatch"]
        results, *_ = produce(repo, decision, tmp_path / (name + ".xlsx"))
        if name == "omitted":
            selected = next(row for row in results if row["selected"])
            assert selected["evidence_grade"] == "REVIEW_REQUIRED"

    # A changed PASS must not look like the original, even in a draft.
    info, changed = attach(changed_check(original, check, instance_id="P-OTHER"))
    with pytest.raises(Conflict, match="CHECK_MISMATCH"):
        render_workbook(decision, changed, tmp_path / "invalid.xlsx", repo=repo)
    assert not (tmp_path / "invalid.xlsx").exists()
    assert info["manual_mismatch"]
