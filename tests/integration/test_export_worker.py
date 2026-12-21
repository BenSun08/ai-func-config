"""Publish workbooks against a committed order and a live, expiring export lease."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO

import pytest

from busconfig.domain.serialization import canonical_hash
from busconfig.persistence.records import Conflict
from tests.http_cases import start
from tests.integration.test_export_api import approve_request, export_request
from tests.integration.test_workbook_export import read_tables
from tests.workflow_cases import invoke_worker


def job_for(site, info, *, kind="DRAFT", scope="CURRENT", key="file"):
    url = "/decisions/" + info["decision_revision_id"] + "/exports"
    item = site.post(url, key, export_request(info, kind, scope), 202)
    return "/exports/" + item["export_id"]


def expire(db, attempt):
    with db.connect() as c:
        count = c.execute(
            """UPDATE export_job SET lease_until=timestamptz 'epoch'
                WHERE id=%s AND lease_token=%s""",
            (attempt.export_id, attempt.token),
        ).rowcount
        assert count == 1


def test_worker_download_receipt_and_idempotency(site, release, review_bundle, db):
    view = start(site, release, review_bundle, "complete")
    sign = approve_request(site, view)
    endpoint = job_for(site, view, kind="APPROVED")
    log = invoke_worker(db, site.runner, "--drain")
    assert "READY" in log
    item = site.get(endpoint, role="viewer")
    assert item["status"] == "READY" and item["attempt"] == 1
    (listed,) = site.get("/orders/TRIAL")["exports"]
    assert listed["file_hash"] == item["file_hash"]
    assert item["current"] and listed["current"]
    assert item["manifest_hash"] == canonical_hash(item["manifest"])
    assert item["manifest"]["validation_hash"] == sign["validation_hash"]
    assert item["manifest"]["payload_hash"] == sign["payload_hash"]
    assert item["manifest"]["decision_revision_id"] == view["decision_revision_id"]
    assert item["manifest"]["label"] == "APPROVED"
    url = endpoint + "?download=true"
    assert site.client.get(url).status_code == 401
    raw = site.client.get(url, headers=site.headers(role="viewer"))
    assert raw.status_code == 200 and raw.headers["etag"] == f'"{item["file_hash"]}"'
    assert (
        item["file_hash"]
        == item["manifest"]["file_hash"]
        == "sha256:" + sha256(raw.content).hexdigest()
    )
    assert str(site.runner.store.root) not in str(item)
    revision = site.runner.repo.revision(item["decision_revision_id"])
    rows, *_ = read_tables(BytesIO(raw.content), "APPROVED", revision)
    assert {r["function_id"]: r["config_revision_id"] for r in rows if r["selected"]} == view[
        "selections"
    ]
    assert job_for(site, view, kind="APPROVED") == endpoint
    assert site.get(endpoint) == item
    target = site.runner.store.path(item["file_hash"])
    target.write_bytes(b"bad")
    assert site.get(url, 409)["code"] == "ARTIFACT_MISMATCH"
    target.unlink()
    assert site.get(url, 503)["code"] == "STORAGE_UNAVAILABLE"
    assert site.get(endpoint) == item


@pytest.mark.parametrize("kind", ["DRAFT", "APPROVED"])
def test_download_reports_current_validity_for_the_pinned_report(
    site, release, review_bundle, kind
):
    from busconfig.export.worker import ExportWorker

    info = start(site, release, review_bundle, "complete")
    if kind == "APPROVED":
        approve_request(site, info)
    path = job_for(site, info, kind=kind)
    repo = site.runner.repo
    assert ExportWorker(repo, site.runner.store).run_once().status == "READY"
    job = site.get(path)
    assert job["current"] and job["scope"] == "CURRENT"
    url = path + "?download=true"
    before = site.client.get(url, headers=site.headers(role="viewer"))
    assert before.status_code == 200
    original = repo.report(info["decision_revision_id"])
    repo.attach_report(
        "TRIAL",
        original.model_copy(
            update={"report_id": "later", "report_hash": None, "approval_eligible": False}
        ),
    )
    assert site.get(path) == {**job, "current": False}
    after = site.client.get(url, headers=site.headers(role="viewer"))
    assert after.status_code == 200 and after.content == before.content
    assert after.headers["etag"] == before.headers["etag"] == f'"{job["file_hash"]}"'
    assert before.headers.get("X-Export-Current") == "true"
    assert after.headers.get("X-Export-Current") == "false"


def test_concurrent_claim_and_late_export_cannot_overwrite(site, db, release, review_bundle):
    from busconfig.export.worker import ExportWorker

    view = start(site, release, review_bundle)
    endpoint = job_for(site, view)
    worker = ExportWorker(site.runner.repo, site.runner.store)
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda i: worker.claim(), range(2)))
    assert claims.count(None) == 1
    old = next(a for a in claims if a is not None)
    assert site.get(endpoint)["status"] == "RUNNING"
    output = worker.process(old)
    expire(db, old)
    with pytest.raises(Conflict, match="STALE_ATTEMPT"):
        worker.finish(old, output)
    assert site.get(endpoint + "?download=true", 409)["code"] == "EXPORT_NOT_READY"
    current = worker.claim()
    assert current.number == 2 and current.token != old.token
    worker.execute(current)
    published = site.get(endpoint)
    assert published["status"] == "READY" and published["attempt"] == 2
    with pytest.raises(Conflict, match="STALE_ATTEMPT"):
        worker.finish(old, output)
    assert site.get(endpoint) == published and worker.claim() is None


def test_revision_change_between_render_and_attachment_blocks_current(
    site, db, release, review_bundle
):
    from busconfig.export.worker import ExportWorker

    view = start(site, release, review_bundle, "complete")
    approve_request(site, view)
    endpoint = job_for(site, view, kind="APPROVED")
    worker = ExportWorker(site.runner.repo, site.runner.store)
    attempt = worker.claim()
    rendered = worker.process(attempt)
    site.request(
        "PUT",
        "/orders/TRIAL/functions/F-LEVEL/selection",
        key="clear",
        json=dict(
            config_revision_id=None,
            expected_decision_revision_id=view["decision_revision_id"],
            reason="Check original",
        ),
    )
    with pytest.raises(Conflict, match="STALE_REVISION"):
        worker.finish(attempt, rendered)
    assert site.get(endpoint + "?download=true", 409)["code"] == "EXPORT_NOT_READY"
    expire(db, attempt)
    historical = job_for(site, view, kind="APPROVED", scope="HISTORICAL", key="historical")
    log = invoke_worker(db, site.runner, "--drain", expected_code=3)
    assert "READY" in log and "FAILED" in log
    assert site.get(endpoint)["error_code"] == "STALE_REVISION"
    job = site.get(historical)
    assert job["status"] == "READY" and not job["current"]
    assert not site.get("/orders/TRIAL")["current_approval"]


def test_write_failure_keeps_signature_and_retry_pins_exact_snapshot(
    site, release, review_bundle, monkeypatch
):
    from busconfig.export.worker import ExportWorker

    view = start(site, release, review_bundle, "complete")
    receipt = approve_request(site, view)
    old = job_for(site, view, kind="APPROVED")
    worker = ExportWorker(site.runner.repo, site.runner.store)

    def full(_):
        raise OSError("disk full, private details")

    with monkeypatch.context() as patch:
        patch.setattr(site.runner.store, "put", full)
        assert worker.run_once()
    failed = site.get(old)
    assert failed["status"] == "FAILED" and failed["error_code"] == "STORAGE_ERROR"
    assert failed["file_hash"] is failed["manifest"] is None
    assert "private details" not in str(failed)
    assert job_for(site, view, kind="APPROVED") == old
    assert (
        site.get("/orders/TRIAL")["current_approval"]["validation_hash"]
        == receipt["validation_hash"]
    )
    retry = job_for(site, view, kind="APPROVED", key="retry")
    assert retry != old and worker.run_once()
    assert site.get(retry)["manifest"]["validation_hash"] == receipt["validation_hash"]
    assert not worker.run_once() and site.get(old) == failed


def test_invalid_export_never_attaches_and_lease_limit_is_terminal(
    site, db, release, review_bundle
):
    from busconfig.export.worker import ExportWorker

    info = start(site, release, review_bundle)
    endpoint = job_for(site, info)
    worker = ExportWorker(site.runner.repo, site.runner.store)
    attempt = worker.claim()
    with pytest.raises(Conflict, match="WORKBOOK_MISMATCH"):
        worker.finish(attempt, b"an unrelated file")
    assert site.get(endpoint)["status"] == "RUNNING"
    for n in range(1, 4):
        assert attempt.number == n
        expire(db, attempt)
        if n != 3:
            attempt = worker.claim()
    log = invoke_worker(db, site.runner, "--once", expected_code=3)
    assert "ATTEMPT_LIMIT" in log
    job = site.get(endpoint)
    assert job["status"] == "FAILED" and job["attempt"] == 3
    assert job["file_hash"] is job["manifest"] is None
    assert not worker.run_once()


def test_replaced_report_between_object_write_and_commit_stays_private(
    site, release, review_bundle, monkeypatch
):
    from busconfig.export.worker import ExportWorker

    info = start(site, release, review_bundle, "complete")
    signed = approve_request(site, info)
    endpoint = job_for(site, info, kind="APPROVED")
    repo, store = site.runner.repo, site.runner.store
    original = repo.report(info["decision_revision_id"])
    put = store.put

    def replace_report(data):
        pin = put(data)
        repo.attach_report(
            "TRIAL",
            original.model_copy(
                update={
                    "report_id": "different-report",
                    "report_hash": None,
                    "approval_eligible": False,
                }
            ),
        )
        return pin

    with monkeypatch.context() as patch:
        patch.setattr(store, "put", replace_report)
        assert ExportWorker(repo, store).run_once()
    status = site.get(endpoint)
    assert not status["current"] and status["status"] == "FAILED"
    assert status["error_code"] == "STALE_VALIDATION"
    assert status["file_hash"] is status["manifest"] is None
    assert site.get(endpoint + "?download=true", 409)["code"] == "EXPORT_NOT_READY"
    assert repo.current_approval("TRIAL") is None
    assert repo.approval(info["decision_revision_id"]).validation_hash == signed["validation_hash"]


def test_oldest_task_runs_first_even_with_separate_processes(site, db, release, review_bundle):
    info = start(site, release, review_bundle)
    before = job_for(site, info)
    new_run = site.post(
        "/orders/TRIAL/runs",
        "another",
        {
            "knowledge_snapshot_id": release.snapshot_id,
            "expected_generation": info["input_generation"],
            "expected_decision_revision_id": info["decision_revision_id"],
        },
        202,
    )
    after = job_for(site, info, key="second")
    assert "READY" in invoke_worker(db, site.runner, "--once")
    assert site.get(before)["status"] == "READY"
    assert site.get(after)["status"] == "QUEUED"
    assert "INGEST" in invoke_worker(db, site.runner, "--once")
    assert site.get("/runs/" + new_run["run_id"])["stage"] == "ASSESS"
    assert "READY" in invoke_worker(db, site.runner, "--once")
    assert site.get(after)["status"] == "READY"
    assert site.get(before)["manifest"] == site.get(after)["manifest"]


def test_incompatible_export_format_fails_closed(site, release, review_bundle, monkeypatch):
    from busconfig.export.worker import ExportWorker
    from busconfig.persistence import exports

    info = start(site, release, review_bundle)
    old = job_for(site, info)
    monkeypatch.setattr(exports, "VERSION", "later-format")
    assert ExportWorker(site.runner.repo, site.runner.store).run_once()
    item = site.get(old)
    assert item["status"] == "FAILED" and item["error_code"] == "VERSION_MISMATCH"
    assert item["attempt"] == 0 and item["manifest"] is None


def test_saved_download_can_be_verified_against_the_object_receipt(
    site, release, review_bundle, tmp_path
):
    from busconfig.domain.contracts import ExportManifest
    from busconfig.export.workbook import verify_workbook
    from busconfig.export.worker import ExportWorker

    view = start(site, release, review_bundle, "complete")
    endpoint = job_for(site, view)
    repo = site.runner.repo
    worker = ExportWorker(repo, site.runner.store)
    assert worker.run_once()
    job = site.get(endpoint)
    assert job["status"] == "READY"
    record = ExportManifest.model_validate(job["manifest"])
    name = job["export_id"] + "-DRAFT.xlsx"
    saved = tmp_path / name
    raw = site.client.get(endpoint + "?download=true", headers=site.headers())
    assert raw.status_code == 200
    saved.write_bytes(raw.content)
    decision = repo.revision(view["decision_revision_id"])
    report = repo.report(view["decision_revision_id"])
    assert record.destination == "objects/" + sha256(raw.content).hexdigest()
    replay = verify_workbook(saved, decision, report, record, repo=repo)
    assert replay["decision_revision_id"] == decision.decision_revision_id
    assert replay["selected_count"] == 1
    with pytest.raises(Conflict, match="MANIFEST_MISMATCH"):
        verify_workbook(
            saved,
            decision,
            report,
            record.model_copy(update={"destination": "objects/" + "a" * 64}),
            repo=repo,
        )
