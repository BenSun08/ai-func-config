"""An attempt must use the admitted inputs, report and search scope."""

import json
import shutil
from base64 import urlsafe_b64encode
from dataclasses import replace
from hashlib import sha256

import pytest
from openpyxl import load_workbook

from busconfig.domain.contracts import SearchBudget
from busconfig.persistence.records import Conflict
from busconfig.settings import Settings
from busconfig.workflow import stages
from busconfig.workflow.records import Advice
from tests.http_cases import create, knowledge_files, start, upload
from tests.workflow_cases import setup_run


def test_exhaustion_forbids_gap_confirmation_even_when_family_complete(
    site, release, review_bundle
):
    site.runner.settings = Settings(search_timeout_seconds=1e-10)
    first = start(site, release, review_bundle, "review-gap")
    rid = first["decision_revision_id"]
    info = site.get(f"/decisions/{rid}/functions/F-TAG")
    assert info["search"]["complete"]
    assert site.get("/orders/TRIAL")["runs"][0]["search_limits"] > 0
    cmd = dict(
        kind="gap",
        function_id="F-TAG",
        expected_search_hash=info["search_hash"],
        expected_generation=1,
        expected_decision_revision_id=rid,
        reason="Examined local candidates",
    )
    assert site.post("/orders/TRIAL/clarifications", "check", cmd, 409)["code"] == "INVALID_GAP"
    assert not info["can_confirm_gap"]


@pytest.mark.parametrize("fault", ["policy", "limit", "nodes", "earlier"])
def test_foreign_stage_inputs_cannot_be_attached(
    db, release, native_bundle, load_case, tmp_path, fault
):
    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path)
    request = request.model_copy(
        update=dict(budget=SearchBudget(max_nodes=0), preparation_limit=23)
    )
    queued = runner.enqueue(request)
    with pytest.raises(Conflict, match="IDEMPOTENCY_CONFLICT"):
        runner.enqueue(request.model_copy(update={"preparation_limit": 22}))
    assert runner.run_once()
    if fault in {"nodes", "earlier"}:
        assert runner.run_once()
    attempt = runner.claim()
    original = runner.process(attempt)
    if fault == "earlier":
        wrong = original.model_copy(update={"advice": Advice(status="NO_COMPARISON")})
    else:
        change = {
            "policy": {"policy": "row"},
            "limit": {"preparation_limit": 500},
            "nodes": {"budget": SearchBudget()},
        }[fault]
        misconfigured = replace(attempt, request=request.model_copy(update=change))
        wrong = stages.process(runner.repo, runner.store, misconfigured)
    with pytest.raises(Conflict, match="CHECKPOINT_MISMATCH"):
        runner.finish(attempt, wrong)
    assert runner.status(queued.run_id).attempts[-1].output_hash is None
    assert runner.repo.state(request.order_id).working_revision_id is None
    runner.finish(attempt, original)
    while runner.run_once():
        pass
    status = runner.status(queued.run_id)
    assert status.status == "WAITING_REVIEW" and status.search_limits > 0


def synthetic_references(folder, output, old, new):
    target = shutil.copytree(folder / "knowledge", output / "knowledge")
    path = target / "knowledge-inputs.json"
    manifest = json.loads(path.read_text().replace(old, new))
    profile_path = target / "library-layout.json"
    profile = json.loads(profile_path.read_text())
    tag = next(v for v in profile["functions"].values() if v["function_id"] == "F-TAG")
    if old == "F-TAG":
        tag["function_id"] = new
    else:
        tag["configurations"][old]["config_revision_id"] = new
    profile_path.write_text(json.dumps(profile, ensure_ascii=False))
    manifest["layout_profile_hash"] = "sha256:" + sha256(profile_path.read_bytes()).hexdigest()
    sheet = target / manifest["attributes"]["original_path"]
    workbook = load_workbook(sheet)
    for row in workbook["ConfigAttributes"].iter_rows():
        for cell in row[:2]:
            if cell.value == old:
                cell.value = new
    workbook.save(sheet)
    manifest["attributes"]["byte_hash"] = "sha256:" + sha256(sheet.read_bytes()).hexdigest()
    path.write_text(json.dumps(manifest, ensure_ascii=False))
    return knowledge_files(output)


def revised_case(site, review_bundle, tmp_path, old, new, name):
    files = synthetic_references(review_bundle, tmp_path, old, new)
    draft = site.request("POST", "/knowledge/imports", 201, key="new", files=files, role="editor")
    assert draft["releasable"]
    pin = draft["snapshot_id"]
    release = dict(
        import_id=draft["import_id"], knowledge_snapshot_id=pin, reason="Checked synthetic catalog"
    )
    site.post("/knowledge/releases", "release", release, 201)
    create(site, pin)
    upload(site, review_bundle, name)
    run = site.post(
        "/orders/TRIAL/runs",
        "run",
        dict(knowledge_snapshot_id=pin, expected_generation=1, expected_decision_revision_id=None),
        202,
    )
    return site.drain(run["run_id"])["result_revision_id"]


@pytest.mark.parametrize("new", ["F-TAG+1", "F-TAG/分支"])
def test_external_function_is_addressable(site, review_bundle, tmp_path, new):
    rid = revised_case(site, review_bundle, tmp_path, "F-TAG", new, "review-counter")
    base = "/decisions/" + rid
    assert new in {a["function_id"] for a in site.get(base)["assessments"]}
    segment = "~" + urlsafe_b64encode(new.encode()).decode().rstrip("=") if "/" in new else new
    assert site.get(base + "/functions/" + segment)["function_id"] == new
    if "+" in new:
        assert site.get(base + "/functions/" + new.replace("+", "%2B"))["function_id"] == new
    data = dict(
        expected_decision_revision_id=rid,
        expected_generation=1,
        config_revision_id=None,
        reason="Inspect choice",
    )
    result = site.client.post(
        "/orders/TRIAL/functions/" + segment + "/selection/preview",
        json=data,
        headers=site.headers("inspect"),
    )
    assert result.status_code in {200, 409}


def test_external_config_can_be_selected(site, review_bundle, tmp_path):
    rid = revised_case(site, review_bundle, tmp_path, "WAX.1", "WAX+1", "review-tag")
    info = site.get(f"/decisions/{rid}/functions/F-TAG")
    assert "WAX+1" in [x["config_revision_id"] for x in info["candidates"] if x["eligible"]]
    path = "/orders/TRIAL/functions/F-TAG/selection"
    data = dict(
        expected_decision_revision_id=rid,
        expected_generation=1,
        config_revision_id="WAX+1",
        reason="Verified the alternative",
    )
    assert site.post(path + "/preview", "choose", data)["after"] == {"F-TAG": "WAX+1"}
    assert site.request("PUT", path, key="choose", json=data)["selections"] == {"F-TAG": "WAX+1"}


def test_source_corruption_after_ingest_fails_publication(
    db, release, native_bundle, load_case, tmp_path
):
    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path)
    queued = runner.enqueue(request)
    assert runner.run_once()
    doc = runner.repo.snapshot(request.order_id, 0).documents[0]
    runner.store.path(doc.byte_hash).write_bytes(b"incomplete")
    while runner.run_once():
        pass
    job = runner.status(queued.run_id)
    assert (job.status, job.error_code) == ("FAILED", "ARTIFACT_MISMATCH")
    assert runner.repo.state(request.order_id).working_revision_id is None


def test_first_approval_needs_intact_native_sources_but_receipt_replays(
    site, release, review_bundle
):
    info = start(site, release, review_bundle, "complete")
    source = site.runner.store.path(info["documents"][0]["byte_hash"])
    saved = source.read_bytes()
    source.write_bytes(saved[:128])
    cmd = dict(
        expected_generation=1,
        payload_hash=info["payload_hash"],
        validation_hash=info["validation_hash"],
        reason="Verified the original during review",
    )
    url = "/decisions/" + info["decision_revision_id"] + "/approvals"
    path = url.removesuffix("/approvals")
    damaged = site.get(path)
    assert not damaged["can_approve"] and damaged["source_problem"] == "ARTIFACT_MISMATCH"
    assert site.post(url, "verify", cmd, 409)["code"] == "ARTIFACT_MISMATCH"
    assert site.get("/orders/TRIAL")["current_approval"] is None
    source.unlink()
    unavailable = site.get(path)
    assert unavailable["approval_eligible"] and unavailable["state"] == "DRAFT"
    assert unavailable["source_problem"] == "STORAGE_UNAVAILABLE"
    source.write_bytes(saved)
    assert site.get(path)["can_approve"]
    prior = site.post(url, "verify", cmd)
    source.unlink()
    assert site.post(url, "verify", cmd) == prior
    assert site.get("/decisions/" + info["decision_revision_id"])["state"] == "APPROVED"
