"""Replay only a composition verifier bound by the original revision."""

import pytest

from busconfig.export.workbook import render_workbook, verify_workbook
from busconfig.export.worker import ExportWorker
from busconfig.persistence.records import Conflict
from busconfig.persistence.repository import PostgresRepository
from busconfig.validation import behavior, candidate, composition, order
from tests.http_cases import start
from tests.integration.test_export_api import approve_request
from tests.integration.test_export_worker import job_for
from tests.integration.test_workbook_proof import supplement
from tests.review_cases import start_order


@pytest.mark.parametrize("new_label", [True, False])
def test_attached_report_cannot_retarget_connected_checks(
    site, db, release, load_case, tmp_path, monkeypatch, new_label
):
    repo, rev = start_order(db, release, load_case("M40-r1"), order_id="TRIAL")
    rep = repo.report(rev.decision_revision_id)
    old = composition.VERSION
    monkeypatch.setattr(composition, "VERSION", old + "-next")
    checks = [
        c.model_copy(update={"comparator": composition.VERSION}) if c.comparator == old else c
        for c in rep.checks
    ]
    assert sum(c.comparator == composition.VERSION for c in checks) == 10
    changed = supplement(rep, checks).model_copy(
        update={
            "report_hash": None,
            "validator_version": order.report_version() if new_label else rep.validator_version,
        }
    )
    added = repo.attach_report("TRIAL", changed)
    view = site.get("/decisions/" + rev.decision_revision_id)
    assert view["validation_hash"] == added.report_hash
    url = job_for(site, view)
    job = ExportWorker(repo, site.runner.store).run_once()
    assert (job.status, job.error_code) == ("FAILED", "EXPORT_REJECTED")
    status = site.get(url)
    assert status["file_hash"] is None and status["manifest"] is None
    destination = tmp_path / "original.xlsx"
    destination.write_bytes(b"prior")
    with pytest.raises(Conflict, match="CHECK_MISMATCH"):
        render_workbook(rev, added, destination, repo=repo)
    assert destination.read_bytes() == b"prior"


def test_connected_draft_reopens_after_component_update(
    db, release, load_case, tmp_path, monkeypatch
):
    repo, rev = start_order(db, release, load_case("M40-r1"))
    rep = repo.report(rev.decision_revision_id)
    path = tmp_path / "draft.xlsx"
    receipt = render_workbook(rev, rep, path, repo=repo)
    monkeypatch.setattr(composition, "VERSION", composition.VERSION + "-next")
    assert not rep.approval_eligible and rep.validator_version != order.report_version()
    cold = PostgresRepository(db)
    assert verify_workbook(path, rev, rep, receipt, repo=cold)["label"] == "DRAFT — UNRESOLVED"
    assert render_workbook(rev, rep, path, repo=cold) == receipt


def test_signed_connection_replays_at_original_and_historical_scope(
    site, db, release, review_bundle, tmp_path, monkeypatch
):
    view = start(site, release, review_bundle, "M40-r1")
    for owner in ("F-TAG", "F-BEACON", "F-LEVEL"):
        updated = site.post(
            "/orders/TRIAL/clarifications",
            owner,
            dict(
                kind="demand",
                expected_decision_revision_id=view["decision_revision_id"],
                expected_generation=view["input_generation"],
                reason="Review schedule",
                function_id=owner,
                required=False,
                basis="Synthetic connected order",
            ),
        )
        view = site.get("/decisions/" + updated["decision_revision_id"])
    approval = approve_request(site, view)
    ident = view["decision_revision_id"]
    repo = site.runner.repo
    rev = repo.revision(ident)
    rep = repo.report(ident)
    assert dict(rev.payload.selections) == {"F-CALL": "SEND.1", "F-LAMP": "PULSE.1"}
    assert approval["validation_hash"] == rep.report_hash
    current = tmp_path / "current.xlsx"
    first = render_workbook(rev, rep, current, repo=repo, kind="APPROVED")
    with monkeypatch.context() as patch:
        patch.setattr(composition, "VERSION", composition.VERSION + "-next")
        original = job_for(site, view, kind="APPROVED", key="reprint-current")
        assert ExportWorker(PostgresRepository(db), site.runner.store).run_once().status == "READY"
        assert site.get(original)["file_hash"] == first.file_hash
    site.request(
        "PUT",
        "/orders/TRIAL/functions/F-CALL/selection",
        key="later",
        json=dict(
            config_revision_id="SEND.1", expected_decision_revision_id=ident, reason="Review"
        ),
    )
    historical = tmp_path / "history.xlsx"
    saved = render_workbook(rev, rep, historical, repo=repo, kind="APPROVED", scope="HISTORICAL")
    for part in (candidate, behavior, composition):
        with monkeypatch.context() as patch:
            patch.setattr(part, "VERSION", part.VERSION + "-next")
            cold = PostgresRepository(db)
            assert site.get("/decisions/" + ident)["validation_outdated"]
            assert approve_request(site, view) == approval
            assert verify_workbook(current, rev, rep, first, repo=cold)["label"] == "APPROVED"
            assert (
                verify_workbook(historical, rev, rep, saved, repo=cold, scope="HISTORICAL")["scope"]
                == "HISTORICAL"
            )
            if part is composition:
                url = job_for(site, view, kind="APPROVED", scope="HISTORICAL", key="reprint")
                assert ExportWorker(cold, site.runner.store).run_once().status == "READY"
                job = site.get(url)
                assert job["file_hash"] == saved.file_hash
                response = site.client.get(
                    url + "?download=true", headers=site.headers(role="viewer")
                )
                assert response.status_code == 200 and response.content == historical.read_bytes()
    assert repo.report(ident) == rep
    assert not site.get("/orders/TRIAL")["current_approval"]


@pytest.mark.parametrize("max_nodes", [0, 1])
def test_incomplete_allocation_preserves_its_draft_on_upgrade(
    db, release, native_bundle, load_case, tmp_path, monkeypatch, max_nodes
):
    from busconfig.domain.contracts import SearchBudget
    from tests.workflow_cases import execute_run, setup_run

    runner, request = setup_run(
        db, release, native_bundle, load_case, tmp_path / "sources", "M40-r1"
    )
    run = execute_run(
        runner, request.model_copy(update={"budget": SearchBudget(max_nodes=max_nodes)})
    )
    assert run.status == "WAITING_REVIEW"
    repo = runner.repo
    rev = repo.revision(run.result_revision_id)
    rep = repo.report(run.result_revision_id)
    assert not rev.payload.selections and not rep.approval_eligible
    assert any(i.code == "SEARCH_LIMIT_REACHED" for i in rep.issues)
    assert repo.evidence(run.result_revision_id).preparation.allocations
    path = tmp_path / "incomplete.xlsx"
    original = render_workbook(rev, rep, path, repo=repo)
    monkeypatch.setattr(composition, "VERSION", composition.VERSION + "-next")
    assert render_workbook(rev, rep, path, repo=PostgresRepository(db)) == original
