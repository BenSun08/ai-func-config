"""The application contract across upload, processing, review and approval."""

import pytest

from tests.http_cases import create, knowledge_files, upload, upload_items


def test_release_needs_review_and_identical_sources(site, review_bundle, release):
    files = knowledge_files(review_bundle)
    imported = site.request(
        "POST", "/knowledge/imports", 201, key="draft", files=files, role="editor"
    )
    assert imported["snapshot_id"] == release.snapshot_id and not imported["issues"]
    assert site.get("/knowledge/releases")["releases"] == []
    assert (
        site.get("/knowledge/imports/" + imported["import_id"])["snapshot_id"]
        == release.snapshot_id
    )
    confirm = dict(
        import_id=imported["import_id"],
        knowledge_snapshot_id=release.snapshot_id,
        reason="Reviewed synthetic Mica vocabulary",
    )
    result = site.post("/knowledge/releases", "accept", confirm, 201)
    assert result["reviewer"] == "reviewer" and result["snapshot_id"] == release.snapshot_id
    assert site.post("/knowledge/releases", "accept", confirm, 201) == result
    assert site.get("/knowledge/releases")["releases"][0]["snapshot_id"] == release.snapshot_id
    assert site.runner.repo.knowledge(release.snapshot_id) == release
    assert (
        site.post("/knowledge/releases", "accept", {**confirm, "reason": "Changed"}, 409)["code"]
        == "IDEMPOTENCY_CONFLICT"
    )


def test_upload_preflight_and_generation(site, release, review_bundle):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    path = "/orders/TRIAL/documents"
    form = upload_items(review_bundle, "review-tag")
    files = form["files"]
    key, (original, binary) = files[0]
    for replacement in (
        (key, ("bad.xlsx", b"bad")),
        ("unknown", (original, binary)),
        (key, ("unsafe.docx", binary)),
    ):
        invalid = dict(form, files=[replacement, *files[1:]])
        assert site.request("POST", path, 422, key="post", **invalid)["code"] == "INVALID_DOCUMENT"
        assert site.get("/orders/TRIAL")["input_generation"] == 0
    upload(site, review_bundle)
    assert (
        site.request("POST", path, 409, key="competing", **form)["code"] == "STALE_INPUT_GENERATION"
    )
    assert site.get("/orders/TRIAL")["input_generation"] == 1


def test_mapping_before_knowledge_requires_explicit_context(site, release, review_bundle):
    create(site)
    upload(site, review_bundle)
    site.runner.repo.install(release)
    run = dict(
        knowledge_snapshot_id=release.snapshot_id,
        expected_generation=1,
        expected_decision_revision_id=None,
    )
    assert (
        site.post("/orders/TRIAL/runs", "no-context", run, 409)["code"] == "CONTEXT_CHANGE_REQUIRED"
    )
    applied = site.post(
        "/orders/TRIAL/context", "pin", {**run, "reason": "Select reviewed knowledge"}
    )
    assert applied["input_generation"] == 2
    result = site.post("/orders/TRIAL/runs", "run", {**run, "expected_generation": 2}, 202)
    assert site.drain(result["run_id"])["status"] == "WAITING_REVIEW"


def test_roles_change_generation_and_same_key_cannot_replace_different_bytes(
    site, review_bundle, release
):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    upload(site, review_bundle)
    path = "/orders/TRIAL/documents"
    other = upload_items(review_bundle, "review-missing")
    assert (
        site.request("POST", path, 409, key="upload-0", **other)["code"] == "IDEMPOTENCY_CONFLICT"
    )
    run = dict(
        knowledge_snapshot_id=release.snapshot_id,
        expected_generation=1,
        expected_decision_revision_id=None,
    )
    pending = site.post("/orders/TRIAL/runs", "go", run, 202)
    assert (
        site.post("/runs/" + pending["run_id"] + "/cancel", "cancel", {})["status"] == "CANCELLED"
    )
    assert site.get("/orders/TRIAL")["input_generation"] == 1
    assert not site.runner.run_once()


def test_draft_knowledge_is_read_only_and_reverified_at_release(site, review_bundle):
    files = knowledge_files(review_bundle)
    bad = [*files, (files[0][0], ("outside.json", b"{}"))]
    assert (
        site.request("POST", "/knowledge/imports", 422, key="extra", files=bad)["code"]
        == "INVALID_DOCUMENT"
    )
    imported = site.request("POST", "/knowledge/imports", 201, key="draft", files=files)
    draft = site.get("/knowledge/imports/" + imported["import_id"])
    assert draft["documents"] and draft["functions"]
    target = site.runner.store.path(draft["documents"][0]["byte_hash"])
    target.write_bytes(b"modified")
    confirm = dict(
        import_id=imported["import_id"],
        knowledge_snapshot_id=imported["snapshot_id"],
        reason="Read",
    )
    assert site.post("/knowledge/releases", "publish", confirm, 409)["code"] == "ARTIFACT_MISMATCH"
    assert not site.get("/knowledge/releases")["releases"]


def test_incremental_upload_retains_roles_and_pin(site, release, review_bundle):
    import json

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    path = "/orders/TRIAL/documents"
    form = upload_items(review_bundle, "review-tag")
    previous = None
    for n, (role, file) in enumerate(form["files"]):
        metadata = json.loads(form["data"]["metadata"])
        metadata.update(expected_generation=n, revisions={role: metadata["revisions"][role]})
        result = site.request(
            "POST",
            path,
            201,
            key=role,
            files=[(role, file)],
            data={"metadata": json.dumps(metadata)},
        )
        original = site.get("/orders/TRIAL/imports/" + result["import_id"])
        assert original["knowledge_snapshot_id"] == release.snapshot_id
        assert len(original["documents"]) == len(original["mapping"]) == n + 1
        if previous:
            assert site.get("/orders/TRIAL/imports/" + previous["import_id"]) == previous
        previous = original
    assert len(previous["documents"]) == 2
    replacement = upload_items(review_bundle, "review-counter", generation=2)
    assert (
        site.request("POST", path, 409, key="replace", **replacement)["code"]
        == "REPLACEMENT_REQUIRED"
    )
    metadata = json.loads(replacement["data"]["metadata"])
    replacement["data"]["metadata"] = json.dumps({**metadata, "replace_all": True})
    result = site.request("POST", path, 201, key="replace", **replacement)
    assert result["input_generation"] == 3 and len(site.get("/orders/TRIAL")["documents"]) == 1
    assert site.get("/orders/TRIAL/imports/" + previous["import_id"]) == previous


def test_history_source_scope_and_input_generation_are_visible(site, release, review_bundle):
    import json

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    form = upload_items(review_bundle, "M42-r2")
    path = "/orders/TRIAL/documents"
    assert site.request("POST", path, 422, key="first", **form)["code"] == "INVALID_DOCUMENT"
    meta = json.loads(form["data"]["metadata"])
    form["data"]["metadata"] = json.dumps({**meta, "order_revision": "M42-r2"})
    result = site.request("POST", path, 201, key="first", **form)
    preview = site.get("/orders/TRIAL/imports/" + result["import_id"])
    assert preview["selections"][0]["scope"] == "HISTORICAL_REFERENCE"
    data = dict(
        knowledge_snapshot_id=release.snapshot_id,
        expected_generation=1,
        expected_decision_revision_id=None,
    )
    run = site.post("/orders/TRIAL/runs", "process", data, 202)
    complete = site.drain(run["run_id"])
    assert complete["result_revision_id"]
    decision = site.runner.repo.revision(complete["result_revision_id"])
    assert dict(decision.payload.selections) == {"F-CALL": "STORE.1"}


def test_simultaneous_retries_return_one_source_and_run(site, review_bundle, release):
    from concurrent.futures import ThreadPoolExecutor

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    form = upload_items(review_bundle, "review-tag")

    def submit(_):
        return site.request("POST", "/orders/TRIAL/documents", 201, key="two", **form)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, range(2)))
    assert results[0] == results[1] and site.get("/orders/TRIAL")["input_generation"] == 1
    data = dict(
        knowledge_snapshot_id=release.snapshot_id,
        expected_generation=1,
        expected_decision_revision_id=None,
    )

    def enqueue(_):
        return site.post("/orders/TRIAL/runs", "two", data, 202)

    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = {result["run_id"] for result in pool.map(enqueue, range(2))}
    assert len(ids) == 1 and len(site.get("/orders/TRIAL")["runs"]) == 1
    assert len(site.runner.repo.events("TRIAL")) == 2


def test_knowledge_review_reads_native_details_and_release_is_atomic(
    site, review_bundle, release, monkeypatch
):
    from busconfig.persistence import catalog
    from busconfig.persistence.records import Conflict

    files = knowledge_files(review_bundle)
    first = site.request("POST", "/knowledge/imports", 201, key="draft", files=files, role="editor")
    assert (
        site.request(
            "POST", "/knowledge/imports", 201, key="draft", files=files[::-1], role="editor"
        )
        == first
    )
    target = "/knowledge/imports/" + first["import_id"]
    contents = site.get(target + "/contents")
    assert contents["snapshot_id"] == release.snapshot_id
    assert contents["contents"]["library"]["source_blocks"]
    assert contents["contents"]["attributes"] and contents["contents"]["rules"]
    command = dict(
        import_id=first["import_id"], knowledge_snapshot_id=release.snapshot_id, reason="Checked"
    )
    assert (
        site.post("/knowledge/releases", "wrong-role", command, 403, role="editor")["code"]
        == "FORBIDDEN"
    )
    install = catalog.install_on

    def fail(connection, snapshot):
        install(connection, snapshot)
        raise Conflict("INJECTED_FAILURE")

    with monkeypatch.context() as change:
        change.setattr(catalog, "install_on", fail)
        assert site.post("/knowledge/releases", "ok", command, 409)["code"] == "INJECTED_FAILURE"
    assert not site.get("/knowledge/releases")["releases"]
    assert (
        site.post("/knowledge/releases", "ok", command, 201)["snapshot_id"] == release.snapshot_id
    )


def test_knowledge_archive_preflight_even_when_manifest_hash_matches(site, review_bundle):
    import hashlib
    import json

    files = knowledge_files(review_bundle)
    manifest = json.loads(files[0][1][1])
    raw = b"invalid archive"
    manifest["library"]["byte_hash"] = "sha256:" + hashlib.sha256(raw).hexdigest()
    files[0] = ("files", ("knowledge-inputs.json", json.dumps(manifest).encode()))
    files[2] = ("files", (files[2][1][0], raw))
    result = site.request("POST", "/knowledge/imports", 422, key="bad", files=files)
    assert result["code"] == "INVALID_DOCUMENT"
    assert site.get("/knowledge/imports")["imports"] == []


def _wrong_workbook(review_bundle, source, kind):
    from io import BytesIO
    from zipfile import ZipFile

    from openpyxl.xml.constants import XLSM, XLSX

    if kind == "word":
        return next(
            content
            for _, (name, content) in knowledge_files(review_bundle)
            if name.endswith(".docx")
        )
    target = BytesIO()
    with ZipFile(BytesIO(source)) as book, ZipFile(target, "w") as out:
        for name in book.namelist():
            if kind == "missing" and name == "xl/workbook.xml":
                continue
            data = book.read(name)
            if name == "[Content_Types].xml" and kind != "missing":
                assert XLSX.encode() in data
                data = data.replace(
                    XLSX.encode(), XLSM.encode() if kind == "macro_type" else b"application/xml"
                )
            out.writestr(name, data)
    return target.getvalue()


@pytest.mark.parametrize("kind", ["word", "wrong_type", "macro_type", "missing"])
def test_wrong_ooxml_is_an_input_error_not_a_storage_outage(site, review_bundle, kind):
    create(site)
    form = upload_items(review_bundle, "review-tag")
    role, (name, source) = form["files"][0]
    broken = _wrong_workbook(review_bundle, source, kind)
    invalid = {**form, "files": [(role, (name, broken)), *form["files"][1:]]}
    before = site.runner.repo.events("TRIAL")
    path = "/orders/TRIAL/documents"
    response = site.request("POST", path, 422, key="upload", **invalid)
    assert response == {"code": "INVALID_DOCUMENT"}
    assert site.runner.repo.events("TRIAL") == before
    assert site.get("/orders/TRIAL")["input_generation"] == 0
    assert site.request("POST", path, 201, key="upload", **form)["input_generation"] == 1


def test_staging_failure_remains_a_retryable_storage_error(site, review_bundle, monkeypatch):
    from pathlib import Path

    create(site)
    form = upload_items(review_bundle, "review-tag")
    before = site.runner.repo.events("TRIAL")
    path = "/orders/TRIAL/documents"

    def full(*args):
        raise OSError("no space for staging")

    with monkeypatch.context() as mp:
        mp.setattr(Path, "write_bytes", full)
        response = site.request("POST", path, 503, key="upload", **form)
        assert response == {"code": "STORAGE_UNAVAILABLE"}
    assert site.runner.repo.events("TRIAL") == before
    assert site.get("/orders/TRIAL")["input_generation"] == 0
    assert site.request("POST", path, 201, key="upload", **form)["input_generation"] == 1
