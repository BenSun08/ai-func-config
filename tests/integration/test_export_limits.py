"""A valid incomplete search still needs an inspectable draft."""

from io import BytesIO

import pytest

from busconfig.domain.contracts import SearchBudget
from busconfig.export.worker import ExportWorker
from busconfig.persistence.records import Conflict
from tests.integration.test_export_worker import job_for
from tests.integration.test_workbook_export import produce, read_tables
from tests.workflow_cases import execute_run, setup_run


@pytest.mark.parametrize(
    "case,budget,queued",
    [
        ("M40-r1", SearchBudget(max_nodes=1), False),
        ("complete", SearchBudget(max_nodes=0), True),
        ("complete", SearchBudget(timeout_seconds=0), False),
    ],
)
def test_budget_exhaustion_preserves_both_explanations(
    site, db, release, native_bundle, load_case, tmp_path, case, budget, queued
):
    runner, request = setup_run(
        db, release, native_bundle, load_case, site.runner.store.root, case, order_id="TRIAL"
    )
    run = execute_run(runner, request.model_copy(update={"budget": budget}))
    assert run.status == "WAITING_REVIEW"
    repo = runner.repo
    decision = repo.revision(run.result_revision_id)
    report = repo.report(run.result_revision_id)
    assert not report.approval_eligible and not decision.payload.selections
    planned = next(i for i in decision.payload.issues if i.code == "SEARCH_LIMIT_REACHED")
    checked = next(i for i in report.issues if i.issue_id == planned.issue_id)
    assert checked.message != planned.message
    if queued:
        info = site.get("/decisions/" + run.result_revision_id)
        path = job_for(site, info)
        outcome = ExportWorker(repo, runner.store).run_once()
        assert outcome.status == "READY", outcome
        response = site.client.get(path + "?download=true", headers=site.headers(role="viewer"))
        assert response.status_code == 200
        tables = read_tables(BytesIO(response.content), "DRAFT — UNRESOLVED", decision)
    else:
        tables = produce(repo, decision, tmp_path / "budget.xlsx")
    rows, _, issues, _, meta = tables
    assert not any(r["selected"] for r in rows)
    (entry,) = [r for r in issues if r["issue_id"] == planned.issue_id]
    assert entry["origin"].splitlines() == ["DECISION", "VALIDATION"]
    assert entry["message"].splitlines() == [
        "DECISION · " + planned.message,
        "VALIDATION · " + checked.message,
    ]
    assert entry["severity"] == "BLOCKING" and entry["resolution_target"] == "selection"
    assert len(issues) == next(r["value"] for r in meta if r["key"] == "issue_count")
    assert not any(r["section"] == "Approval" for r in meta)


@pytest.mark.parametrize("changed", ["resolution_target", "scope", "code", "evidence_ids"])
def test_mismatched_issue_still_blocks_export(
    db, release, native_bundle, load_case, tmp_path, changed
):
    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path / "objects")
    run = execute_run(runner, request.model_copy(update={"budget": SearchBudget(max_nodes=0)}))
    repo = runner.repo
    report = repo.report(run.result_revision_id)
    decision = repo.revision(run.result_revision_id)
    original = next(i for i in report.issues if i.code == "SEARCH_LIMIT_REACHED")
    value = (decision.payload.order_snapshot_id,) if changed == "evidence_ids" else "different"
    modified = original.model_copy(update={changed: value})
    other = report.model_copy(
        update={
            "report_id": "later-report",
            "report_hash": None,
            "issues": tuple(modified if i is original else i for i in report.issues),
            "evidence_ids": tuple(sorted(set(report.evidence_ids).union(modified.evidence_ids))),
        }
    )
    repo.attach_report(request.order_id, other)
    path = tmp_path / "existing.xlsx"
    path.write_bytes(b"earlier")
    with pytest.raises(Conflict, match="ISSUE_MISMATCH"):
        produce(repo, decision, path)
    assert path.read_bytes() == b"earlier"
