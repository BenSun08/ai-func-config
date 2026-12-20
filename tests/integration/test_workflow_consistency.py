"""Order-scoped replay, recovery and exact review provenance."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from busconfig.persistence.migrate import Database
from busconfig.settings import Settings
from busconfig.workflow import jobs, worker
from busconfig.workflow.runner import Runner
from tests.http_cases import create, knowledge_files, start, upload, upload_items
from tests.integration.test_workflow_api import expire


def prepare(site, release, review_bundle):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    upload(site, review_bundle)
    return dict(
        knowledge_snapshot_id=release.snapshot_id,
        expected_generation=1,
        expected_decision_revision_id=None,
    )


def test_cancel_key_per_order_and_action(site, release, review_bundle):
    payload = prepare(site, release, review_bundle)
    first, second = [
        site.post("/orders/TRIAL/runs", key, payload, 202)["run_id"] for key in ("first", "second")
    ]
    original = site.post(f"/runs/{first}/cancel", "stop", {})
    assert site.post(f"/runs/{first}/cancel", "stop", {}) == original
    assert (
        site.post(f"/runs/{first}/cancel", "stop", {}, 409, role="editor")["code"]
        == "IDEMPOTENCY_CONFLICT"
    )
    assert site.post(f"/runs/{second}/cancel", "stop", {}, 409)["code"] == "IDEMPOTENCY_CONFLICT"
    assert site.get("/runs/" + second)["status"] == "QUEUED"
    site.post(
        "/orders",
        "new",
        dict(
            order_id="OTHER",
            schema_version="1.0",
            context={},
            knowledge_snapshot_id=release.snapshot_id,
        ),
        201,
    )
    site.request(
        "POST",
        "/orders/OTHER/documents",
        201,
        key="upload",
        **upload_items(review_bundle, "review-tag"),
    )
    other = site.post("/orders/OTHER/runs", "first", payload, 202)["run_id"]
    assert site.post(f"/runs/{other}/cancel", "stop", {})["status"] == "CANCELLED"


def test_concurrent_different_runs_share_one_cancellation_key(site, release, review_bundle):
    payload = prepare(site, release, review_bundle)
    ids = [site.post("/orders/TRIAL/runs", k, payload, 202)["run_id"] for k in ("a", "b")]
    barrier = Barrier(2)

    def cancel(run_id):
        barrier.wait(timeout=10)
        response = site.client.post(f"/runs/{run_id}/cancel", json={}, headers=site.headers("same"))
        return response.status_code, response.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(cancel, ids), key=lambda result: result[0])
    assert [r[0] for r in results] == [200, 409]
    assert results[1][1] == {"code": "IDEMPOTENCY_CONFLICT"}
    assert sorted(site.get("/runs/" + key)["status"] for key in ids) == ["CANCELLED", "QUEUED"]


def test_restart_preserves_admitted_budgets_but_changed_policy_conflicts(
    site, release, review_bundle
):
    payload = prepare(site, release, review_bundle)
    path = "/orders/TRIAL/runs"
    old = site.post(path, "execute", payload, 202)
    runner = site.runner
    site.app.state.runner = Runner(
        runner.repo,
        runner.store,
        settings=Settings(search_max_nodes=2000, preparation_limit=300, search_timeout_seconds=4),
    )
    assert site.post(path, "execute", payload, 202) == old
    for body in (dict(policy="row"), dict(expected_generation=2)):
        assert (
            site.post(path, "execute", {**payload, **body}, 409)["code"] == "IDEMPOTENCY_CONFLICT"
        )
    attempt = site.app.state.runner.claim()
    assert attempt.run_id == old["run_id"]
    assert attempt.request.budget.max_nodes == 10000 and attempt.request.preparation_limit == 500
    assert attempt.request.budget.timeout_seconds == 30
    assert len(site.get("/orders/TRIAL")["runs"]) == 1


def test_repeated_import_is_not_the_reviewed_import(site, release, review_bundle):
    files = knowledge_files(review_bundle)
    ids = [
        site.request("POST", "/knowledge/imports", 201, key=key, files=files)["import_id"]
        for key in ("a", "b")
    ]
    first = dict(
        import_id=ids[0], knowledge_snapshot_id=release.snapshot_id, reason="Checked first"
    )
    site.post("/knowledge/releases", "publish", first, 201)
    listing = {m["import_id"]: m for m in site.get("/knowledge/imports")["imports"]}
    assert listing[ids[0]]["reviewer"] == "reviewer"
    assert listing[ids[1]]["reviewer"] is None
    assert listing[ids[1]]["released_import_id"] == ids[0]
    assert (
        site.post("/knowledge/releases", "second", {**first, "import_id": ids[1]}, 409)["code"]
        == "KNOWLEDGE_ALREADY_RELEASED"
    )
    assert site.get("/knowledge/releases")["releases"][0]["import_id"] == ids[0]


@pytest.mark.parametrize("mode", ["once", "drain"])
@pytest.mark.parametrize("failure", ["ATTEMPT_LIMIT", "VERSION_MISMATCH"])
def test_worker_reports_preclaim_failure(
    site, release, review_bundle, db, monkeypatch, capsys, mode, failure
):
    payload = prepare(site, release, review_bundle)
    run = site.post("/orders/TRIAL/runs", "original", payload, 202)
    if failure == "ATTEMPT_LIMIT":
        for n in range(3):
            attempt = site.runner.claim()
            assert attempt.number == n + 1
            expire(db, attempt)
    else:
        monkeypatch.setattr(jobs, "VERSION", "workflow-other-build")
    if mode == "drain" and failure == "ATTEMPT_LIMIT":
        later = site.post("/orders/TRIAL/runs", "later", payload, 202)
    monkeypatch.setattr(Database, "from_env", classmethod(lambda cls: db))
    monkeypatch.setenv("BUSCONFIG_DATA_DIR", str(site.runner.store.root))
    monkeypatch.setenv("BUSCONFIG_MODEL_MODE", "disabled")
    code = worker.run_worker(**{mode: True})
    out = [json.loads(s) for s in capsys.readouterr().out.splitlines()]
    assert site.get("/runs/" + run["run_id"])["error_code"] == failure
    assert code == 3, out
    assert out[0]["run_id"] == run["run_id"] and out[0]["error_code"] == failure
    assert out[0]["status"] == "FAILED" and out[0]["stage"] == "INGEST"
    if mode == "drain" and failure == "ATTEMPT_LIMIT":
        assert site.get("/runs/" + later["run_id"])["status"] == "WAITING_REVIEW"
    if mode == "once":
        assert len(out) == 1


@pytest.mark.parametrize("mode", ["context", "same", "rename", "single", "replace_rename"])
def test_same_inputs_do_not_clear_reviewed_facts(site, release, review_bundle, mode):
    first = start(site, release, review_bundle, "complete")
    fact = next(f for f in first["facts"] if f["property"] == "ignore_asleep")
    cmd = dict(
        kind="fact",
        fact_id=fact["fact_id"],
        value=False,
        expected_generation=1,
        expected_decision_revision_id=first["decision_revision_id"],
        reason="Correction",
        basis="Bench",
    )
    child = site.post("/orders/TRIAL/clarifications", "inspect", cmd)
    rid = child["decision_revision_id"]
    assert not site.get("/decisions/" + rid)["approval_eligible"]
    expected = dict(expected_generation=2, expected_decision_revision_id=rid)
    context = dict(**expected, knowledge_snapshot_id=release.snapshot_id)
    if mode == "context":
        problem = site.post(
            "/orders/TRIAL/context",
            "again",
            {**context, "reason": "Same catalog"},
            409,
            role="editor",
        )
    else:
        items = upload_items(review_bundle, "complete", generation=2, revision=rid)
        if mode == "replace_rename":
            meta = json.loads(items["data"]["metadata"])
            items["data"]["metadata"] = json.dumps({**meta, "replace_all": True})
        if mode in {"rename", "replace_rename"}:
            items["files"] = [
                (role, (role + ".xlsx", data)) for role, (name, data) in items["files"]
            ]
        if mode == "single":
            items["files"] = items["files"][:1]
            role = items["files"][0][0]
            meta = json.loads(items["data"]["metadata"])
            meta["revisions"] = {role: meta["revisions"][role]}
            items["data"]["metadata"] = json.dumps(meta)
        problem = site.request(
            "POST", "/orders/TRIAL/documents", 409, key="again", role="editor", **items
        )
    assert problem["code"] == "UNCHANGED_INPUT"
    assert site.get("/orders/TRIAL")["input_generation"] == 2
    rerun = site.post("/orders/TRIAL/runs", "repeat", context, 202, role="editor")
    last = site.drain(rerun["run_id"])
    assert last["status"] == "WAITING_REVIEW"
    current = site.get("/decisions/" + last["result_revision_id"])
    assert not current["approval_eligible"]
    assert next(f for f in current["facts"] if f["property"] == "ignore_asleep")["value"] is False


def test_rebind_does_not_displace_pending_clarification(site, release, review_bundle, monkeypatch):
    first = start(site, release, review_bundle, "complete")
    rid = first["decision_revision_id"]
    fact = next(f for f in first["facts"] if f["property"] == "ignore_asleep")
    cmd = dict(
        kind="fact",
        fact_id=fact["fact_id"],
        value=False,
        expected_generation=1,
        expected_decision_revision_id=rid,
        reason="Correction",
        basis="Bench",
    )

    def interrupted(*args, **kwargs):
        raise OSError("temporary outage")

    path = "/orders/TRIAL/clarifications"
    with monkeypatch.context() as scoped:
        scoped.setattr("busconfig.review.service.run_pipeline", interrupted)
        assert site.post(path, "repair", cmd, 503)["code"] == "STORAGE_UNAVAILABLE"
    expected = dict(expected_generation=2, expected_decision_revision_id=rid)
    context = dict(**expected, knowledge_snapshot_id=release.snapshot_id, reason="Same catalog")
    assert (
        site.post("/orders/TRIAL/context", "again", context, 409, role="editor")["code"]
        == "UNCHANGED_INPUT"
    )
    retry = site.post(path, "repair", cmd)
    assert retry["input_generation"] == 2
    assert not site.get("/decisions/" + retry["decision_revision_id"])["approval_eligible"]


@pytest.mark.parametrize(
    "mode,interruption",
    [
        ("once", "expire"),
        ("drain", "expire"),
        ("once", "reclaim"),
        ("once", "cancel"),
        ("once", "failure"),
        ("once", "advance"),
    ],
)
def test_worker_reports_own_attempt(
    site, release, review_bundle, db, monkeypatch, capsys, mode, interruption
):
    data = prepare(site, release, review_bundle)
    identity = site.post("/orders/TRIAL/runs", "own", data, 202)["run_id"]
    monkeypatch.setattr(Database, "from_env", classmethod(lambda cls: db))
    monkeypatch.setenv("BUSCONFIG_DATA_DIR", str(site.runner.store.root))
    monkeypatch.setenv("BUSCONFIG_MODEL_MODE", "disabled")
    process = Runner.process
    finish = Runner.finish

    def intercept(self, attempt):
        output = process(self, attempt)
        if attempt.stage == "INGEST" and attempt.number == 1:
            if interruption == "cancel":
                site.runner.cancel(identity, "editor", "cancel")
            elif interruption != "advance":
                expire(db, attempt)
                if interruption == "reclaim":
                    assert site.runner.run_once()
                elif interruption == "failure":
                    raise OSError("failure after expiry")
        return output

    def advance(self, attempt, output):
        result = finish(self, attempt, output)
        if attempt.stage == "INGEST" and interruption == "advance":
            assert site.runner.claim().stage == "ASSESS"
        return result

    monkeypatch.setattr(Runner, "process", intercept)
    monkeypatch.setattr(Runner, "finish", advance)
    code = worker.run_worker(**{mode: True})
    log = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert log[0]["stage"] == "INGEST" and log[0]["attempt"] == 1
    run = site.runner.status(identity)
    if interruption == "cancel":
        assert code == 0 and log[0]["status"] == run.status == "CANCELLED"
        assert log[0]["error_code"] is None
        return
    if interruption == "advance":
        assert run.status == "RUNNING" and run.stage == "ASSESS"
        assert code == 0 and log[0]["status"] == "QUEUED"
        return
    assert run.stale_responses == 1
    assert code == 3, log
    assert log[0]["status"] == "EXPIRED" and log[0]["error_code"] == "STALE_ATTEMPT"
    assert not run.attempts[0].output_hash
    if mode == "drain":
        assert run.status == "WAITING_REVIEW" and log[-1] == {"status": "IDLE"}
        assert log[1]["attempt"] == 2 and log[1]["status"] == "QUEUED"
    elif interruption == "reclaim":
        assert run.status == "QUEUED" and run.attempts[1].outcome == "SUCCEEDED"
    else:
        assert run.status == "RUNNING" and run.result_revision_id is None
