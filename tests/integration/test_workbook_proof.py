"""Report attachment, proof identity and candidate vs validation evidence."""

import pytest

from busconfig.domain.serialization import canonical_json
from busconfig.export.workbook import render_workbook
from busconfig.persistence.records import Conflict
from tests.integration.test_workbook_export import produce
from tests.review_cases import start_order


def supplement(original, checks, *, refs=()):
    return original.model_copy(
        update=dict(
            report_id="later-validation",
            report_hash=None,
            checks=tuple(checks),
            evidence_ids=tuple(sorted(set(original.evidence_ids).union(refs))),
        )
    )


def altered(report, change):
    target = "sequence" if change == "sequence" else "ignore_asleep"
    old = next(c for c in report.checks if c.operands and c.operands.target == target)
    if change in ("bool", "sequence", "counterexample"):
        if change == "counterexample":
            new = old.model_copy(update={"counterexample": {"valid": [True, 0]}})
        else:
            value = (False, 2, 5, 0) if change == "sequence" else 1
            new = old.model_copy(
                update=dict(operands=old.operands.model_copy(update={"order_value": value}))
            )
        assert canonical_json(new) != canonical_json(old)
        return supplement(report, (new if c is old else c for c in report.checks))
    extra = old.model_copy(update={"check_id": "CHECK-EXTRA"})
    if change == "unbound":
        extra = extra.model_copy(
            update={"requirement_ids": ("REQ-GHOST",), "instance_id": "ROW-GHOST"}
        )
    elif change == "instance":
        extra = extra.model_copy(update={"instance_id": "ROW-GHOST"})
    elif change == "owner":
        extra = extra.model_copy(update={"config_revision_id": "SEND.1"})
    elif change == "self":
        extra = extra.model_copy(update={"evidence_ids": ("CHECK-EXTRA",)})
    elif change == "cycle":
        extra = extra.model_copy(update={"evidence_ids": ("CHECK-MIRROR",)})
        mirror = extra.model_copy(
            update={"check_id": "CHECK-MIRROR", "evidence_ids": ("CHECK-EXTRA",)}
        )
        return supplement(
            report, (*report.checks, extra, mirror), refs=("CHECK-EXTRA", "CHECK-MIRROR")
        )
    else:
        raise AssertionError(change)
    return supplement(report, (*report.checks, extra), refs=extra.evidence_ids)


@pytest.mark.parametrize(
    "change",
    ["bool", "sequence", "counterexample", "unbound", "instance", "owner", "self", "cycle"],
)
def test_invalid_validation_check_cannot_replace_a_file(db, release, load_case, tmp_path, change):
    repo, rev = start_order(db, release, load_case("complete"))
    original = repo.report(rev.decision_revision_id)
    added = repo.attach_report("DRAFT", altered(original, change))
    assert added.report_hash != original.report_hash
    path = tmp_path / "retained.xlsx"
    path.write_bytes(b"prior contents")
    with pytest.raises(Conflict, match="CHECK_MISMATCH|UNKNOWN_EVIDENCE"):
        render_workbook(rev, added, path, repo=repo)
    assert path.read_bytes() == b"prior contents"


def test_queued_invalid_proof_does_not_attach_an_object(site, release, review_bundle):
    from busconfig.export.worker import ExportWorker
    from tests.http_cases import start
    from tests.integration.test_export_worker import job_for

    info = start(site, release, review_bundle, "complete")
    repo = site.runner.repo
    revision = info["decision_revision_id"]
    bad = repo.attach_report("TRIAL", altered(repo.report(revision), "self"))
    info = site.get("/decisions/" + revision)
    assert info["validation_hash"] == bad.report_hash
    url = job_for(site, info)
    outcome = ExportWorker(repo, site.runner.store).run_once()
    assert outcome.status == "FAILED"
    job = site.get(url)
    assert job["status"] == "FAILED" and job["file_hash"] is None and job["manifest"] is None
    assert site.get(url + "?download=true", 409)["code"] == "EXPORT_NOT_READY"


@pytest.mark.parametrize("omit", ["all", "one"])
def test_missing_independent_checks_do_not_get_complete_grade(
    db, release, load_case, tmp_path, omit
):
    repo, rev = start_order(db, release, load_case("complete"))
    original = repo.report(rev.decision_revision_id)
    assert original.approval_eligible
    kept = (
        ()
        if omit == "all"
        else tuple(c for c in original.checks if not c.operands or c.operands.target != "binding")
    )
    assert len(kept) < len(original.checks)
    report = repo.attach_report("DRAFT", supplement(original, kept))
    rows, ev, _, cov, info = produce(repo, rev, tmp_path / "incomplete.xlsx")
    selected = next(r for r in rows if r["selected"])
    assert selected["evidence_grade"] == "REVIEW_REQUIRED"
    assert cov[0]["coverage_state"] == "UNKNOWN"
    assert "验证" in selected["decision_summary"]
    assert len([r for r in ev if r["scope"] == "VALIDATION"]) == len(kept)
    assert next(r["value"] for r in info if r["key"] == "validation_hash") == report.report_hash
    assert not any(r["section"] == "Approval" for r in info)


def test_results_link_each_participants_validation_checks(db, release, load_case, tmp_path):
    repo, rev = start_order(db, release, load_case("M40-r1"))
    rows, ev, _, cov, _ = produce(repo, rev, tmp_path / "links.xlsx")
    shared = next(r for r in cov if r["entry_kind"] == "ORIGINAL")
    assert shared["coverage_state"] == "VERIFIED"
    selected = [r for r in rows if r["selected"]]
    assert len(selected) == 2
    for row in selected:
        checks = [
            e
            for e in ev
            if e["scope"] == "VALIDATION" and e["config_revision_id"] == row["config_revision_id"]
        ]
        assert len(checks) == 9
        assert {c["evidence_key"] for c in checks} <= set(row["evidence_keys"].split())
        assert "EVENT_TRACE" in row["decision_summary"]
        joint = next(c for c in checks if c["method"] == "EVENT_TRACE")
        assert joint["evidence_key"] in shared["evidence_keys"].split()


def test_missing_connection_test_downgrades_only_that_participant(db, release, load_case, tmp_path):
    repo, rev = start_order(db, release, load_case("M40-r1"))
    original = repo.report(rev.decision_revision_id)
    drop = next(
        c
        for c in original.checks
        if c.config_revision_id == "PULSE.1"
        and c.operands
        and c.operands.target.endswith("/timing")
    )
    repo.attach_report("DRAFT", supplement(original, [c for c in original.checks if c != drop]))
    _, _, _, cov, _ = produce(repo, rev, tmp_path / "port.xlsx")
    joint = next(r for r in cov if r["entry_kind"] == "ORIGINAL")
    assert joint["coverage_state"] == "PARTIAL" and joint["covered_revisions"] == "SEND.1"
