"""Older worker checkpoints and approval receipts straddle workbook policy changes."""

import json
from contextlib import contextmanager
from io import BytesIO

import pytest
from openpyxl import load_workbook
from openpyxl.reader.excel import ExcelReader
from openpyxl.xml.constants import XLSX, XLTX

from busconfig.workflow import jobs
from busconfig.workflow.files import digest
from tests.http_cases import Session, create, knowledge_files, upload_items, with_server


def template(data):
    book = load_workbook(BytesIO(data))
    book.template = True
    output = BytesIO()
    book.save(output)
    book.close()
    return output.getvalue()


@contextmanager
def former_policy(monkeypatch):
    # Simulate the former reader accepting a real template, preserving the raw
    # bytes and digest. Use the ordinary service, job, approval and import paths.
    prior = jobs.execution_version().split("/xlsx-package-")[0]
    real_manifest = ExcelReader.read_manifest

    def read(reader):
        real_manifest(reader)
        for item in reader.package.Override:
            if item.ContentType == XLTX:
                item.ContentType = XLSX

    with monkeypatch.context() as patch:
        patch.setattr(ExcelReader, "read_manifest", read)
        patch.setattr(jobs, "execution_version", lambda: prior)
        yield


def old_order(site, release, bundle, *, renamed=True):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    parts = upload_items(bundle, "complete")
    if renamed:
        role, (filename, content) = parts["files"][0]
        parts["files"][0] = (role, (filename, template(content)))
    site.request("POST", "/orders/TRIAL/documents", 201, key="load", **parts)
    return dict(
        expected_generation=1,
        expected_decision_revision_id=None,
        knowledge_snapshot_id=release.snapshot_id,
    )


def old_approval(site, release, bundle):
    cmd = old_order(site, release, bundle)
    run = site.post("/orders/TRIAL/runs", "run", cmd, 202)
    decision = site.drain(run["run_id"])["result_revision_id"]
    info = site.get("/decisions/" + decision)
    return "/decisions/" + decision + "/approvals", dict(
        expected_generation=1,
        payload_hash=info["payload_hash"],
        validation_hash=info["validation_hash"],
        reason="Recorded source review",
    )


@pytest.mark.parametrize("renamed", [True, False])
def test_policy_change_before_and_after_ingest(
    db, tmp_path, release, review_bundle, monkeypatch, renamed
):
    path = "/orders/TRIAL/runs"
    with former_policy(monkeypatch), with_server(Session(db, tmp_path)) as old:
        cmd = old_order(old, release, review_bundle, renamed=renamed)
        ingested = old.post(path, "ingested", cmd, 202)
        assert old.runner.run_once()
        assert old.get("/runs/" + ingested["run_id"])["stage"] == "ASSESS"
        queued = old.post(path, "queued", cmd, 202)
    with with_server(Session(db, tmp_path)) as new:
        while new.runner.run_once():
            pass
        for start in (ingested, queued):
            state = new.get("/runs/" + start["run_id"])
            assert (state["status"], state["error_code"]) == ("FAILED", "VERSION_MISMATCH")
            assert (
                new.post(path, "ingested" if start is ingested else "queued", cmd, 202)["run_id"]
                == start["run_id"]
            )
        assert new.get("/orders/TRIAL")["current_revision_id"] is None
        replay = new.post(path, "new-run", cmd, 202)
        after = new.drain(replay["run_id"])
        if renamed:
            assert after["status"] == "FAILED" and after["error_code"] == "INVALID_DOCUMENT"
            assert new.get("/orders/TRIAL")["current_revision_id"] is None
        else:
            assert after["status"] == "SUCCEEDED"
            assert new.get("/decisions/" + after["result_revision_id"])["can_approve"]


def test_original_policy_rechecked_for_new_approval_but_not_signed_receipt(
    site, release, review_bundle, monkeypatch
):
    with former_policy(monkeypatch):
        path, cmd = old_approval(site, release, review_bundle)
    assert site.post(path, "first", cmd, 409)["code"] == "WORKBOOK_POLICY_CHANGED"
    assert site.get("/orders/TRIAL")["current_approval"] is None
    with former_policy(monkeypatch):
        approved = site.post(path, "signed", cmd)
    assert site.post(path, "signed", cmd) == approved
    assert (
        site.get("/orders/TRIAL")["current_approval"]["validation_hash"]
        == approved["validation_hash"]
    )


def old_knowledge(site, bundle, signed):
    files = knowledge_files(bundle)
    manifest = json.loads(files[0][1][1])
    key = manifest["attributes"]["original_path"]
    index = next(i for i, (_, (name, _)) in enumerate(files) if name == key)
    role, (name, original) = files[index]
    data = template(original)
    files[index] = (role, (name, data))
    manifest["attributes"]["byte_hash"] = digest(data)
    files[0] = ("files", ("knowledge-inputs.json", json.dumps(manifest).encode()))
    record = site.request("POST", "/knowledge/imports", 201, key="import", files=files)
    assert record["releasable"]
    cmd = dict(
        import_id=record["import_id"],
        knowledge_snapshot_id=record["snapshot_id"],
        reason="Versioned receipt",
    )
    prior = site.post("/knowledge/releases", "release", cmd, 201) if signed else None
    return record, cmd, prior


@pytest.mark.parametrize("signed", [True, False])
def test_knowledge_receipt_survives_policy_change(site, review_bundle, monkeypatch, signed):
    with former_policy(monkeypatch):
        record, cmd, prior = old_knowledge(site, review_bundle, signed)
    path = "/knowledge/imports/" + record["import_id"]
    assert site.get(path) == record
    assert site.get(path + "/contents", 409)["code"] == "KNOWLEDGE_CONTENT_CONFLICT"
    assert (
        site.post("/knowledge/releases", "later", cmd, 409)["code"] == "KNOWLEDGE_CONTENT_CONFLICT"
    )
    if signed:
        assert site.post("/knowledge/releases", "release", cmd, 201) == prior
    else:
        assert site.get("/knowledge/releases")["releases"] == []
