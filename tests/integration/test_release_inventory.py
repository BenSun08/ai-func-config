"""Inspect a stopped synthetic application without changing data or granting authority."""

import json
from pathlib import Path
from shutil import copytree

import pytest

from busconfig.domain.contracts import ExportManifest
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.export import jobs as export_jobs
from busconfig.export.worker import ExportWorker
from busconfig.persistence import exports
from busconfig.persistence.evidence import input_snapshot
from busconfig.persistence.migrate import Database
from busconfig.persistence.repository import PostgresRepository
from busconfig.workflow import jobs
from busconfig.workflow.files import BlobStore
from tests.http_cases import create, knowledge_files, start, upload
from tests.integration.test_export_api import approve_request, export_request
from tests.integration.test_resume_clarification import RESUME, interrupt
from tests.revision_cases import registered
from tests.unit.test_knowledge_visibility import _edit
from tests.workflow_cases import setup_run


def inspect(db, root):
    from busconfig.operations.inventory import inventory

    result = inventory(db, root)
    assert json.loads(canonical_json(result)) == result
    return result


def rejected(db, root):
    with pytest.raises(ValueError, match="^INVENTORY_MISMATCH$"):
        inspect(db, root)


def test_inventory_requires_existing_store_without_creating_directories(db, tmp_path):
    root = tmp_path / "private-location"
    rejected(db, root)
    assert not root.exists()
    root.mkdir()
    rejected(db, root)
    assert not list(root.iterdir())
    BlobStore(root)
    empty = inspect(db, root)
    assert not any(empty.values())


def test_abstract_order_and_operator_knowledge_do_not_claim_orphans(
    db, release, native_bundle, tmp_path
):
    store = BlobStore(tmp_path)
    repo = registered(db, release)
    # Even a coincidental match with source metadata is not an upload receipt.
    source = release.contents.inputs.library
    data = (native_bundle / "knowledge" / source.original_path).read_bytes()
    assert store.put(data) == source.byte_hash
    result = inspect(db, store.root)
    assert result["referenced_objects"] == []
    assert result["knowledge"][release.snapshot_id]["import_id"] is None
    assert result["orders"]["MICA-37"]["working_revision_id"] == "R1"
    assert result["revisions"]["R1"]["selections"] == {"F-LEVEL": "LEVEL-A.1"}
    assert result["revisions"]["R1"]["validation_pending"]
    assert not result["approvals"] and repo.current_approval("MICA-37") is None

    with db.connect() as c:
        c.execute("UPDATE order_root SET working_decision_revision_id=NULL")
    rejected(db, store.root)


def test_inventory_requires_the_registered_identities(db, release, tmp_path):
    store = BlobStore(tmp_path)
    registered(db, release)
    with db.connect() as c:
        c.execute("INSERT INTO identity_binding VALUES ('source','unknown','unbound')")
    rejected(db, store.root)


def test_inventory_reaches_each_baseline_and_decision_document(
    db, load_case, native_bundle, tmp_path
):
    store = BlobStore(tmp_path)
    order = load_case("complete")
    old = input_snapshot("REFERENCE", 0, load_case("M42-r2"))
    current = order.model_copy(
        update={"context": order.context.model_copy(update={"baselines": (old,)})}
    )
    item = input_snapshot("ORDER", 0, current)
    PostgresRepository(db).create(item, "reader", "create")
    for name, snapshot in (("complete", item), ("M42-r2", old)):
        for doc in snapshot.documents:
            data = (native_bundle / "orders" / name / doc.original_path).read_bytes()
            assert store.put(data) == doc.byte_hash
    choice = next(doc for doc in old.documents if doc.role == "parent-decision")
    assert choice.byte_hash in inspect(db, tmp_path)["referenced_objects"]
    store.path(choice.byte_hash).unlink()
    rejected(db, tmp_path)


def test_all_imports_bind_the_original_six_objects_including_blocked_drafts(
    db, site, release, review_bundle, tmp_path
):
    store = site.runner.store
    files = knowledge_files(review_bundle)
    released = site.request("POST", "/knowledge/imports", 201, key="accepted", files=files)
    confirmation = dict(
        import_id=released["import_id"],
        knowledge_snapshot_id=release.snapshot_id,
        reason="Private synthetic approval reason",
    )
    site.post("/knowledge/releases", "publish", confirmation, 201)
    bundle = copytree(review_bundle / "knowledge", tmp_path / "knowledge")
    with _edit(bundle, "Rules") as rules:
        rules.title = "AnotherTable"
    blocked = site.request(
        "POST", "/knowledge/imports", 201, key="blocked", files=knowledge_files(tmp_path)
    )
    assert not blocked["releasable"]
    data = inspect(db, store.root)
    assert data["knowledge"][release.snapshot_id]["import_id"] == released["import_id"]
    assert not data["imports"][blocked["import_id"]]["releasable"]
    assert confirmation["reason"] not in str(data)
    assert data["referenced_objects"] == sorted(
        set(released["inventory"].values()) | set(blocked["inventory"].values())
    )
    store.path(blocked["inventory"]["knowledge-inputs.json"]).unlink()
    rejected(db, store.root)


def test_unbound_then_rebound_mapping_checks_the_original_preview(db, site, review_bundle, release):
    create(site)
    upload(site, review_bundle)
    repo, store = site.runner.repo, site.runner.store
    repo.install(release)
    command = dict(
        expected_generation=1,
        expected_decision_revision_id=None,
        knowledge_snapshot_id=release.snapshot_id,
        reason="Associate a reviewed release",
    )
    site.post("/orders/TRIAL/context", "pin", command)
    before, after = [event.request.inputs["preview"] for event in repo.events("TRIAL")[1:]]
    saved = inspect(db, store.root)
    assert before != after and {before, after} <= set(saved["referenced_objects"])
    store.path(before).unlink()
    rejected(db, store.root)


def test_pending_clarification_and_review_retain_their_own_request_hashes(
    db, site, release, review_bundle, monkeypatch
):
    base, command = interrupt(site, release, review_bundle, monkeypatch)
    root = site.runner.store.root
    pending = inspect(db, root)["orders"]["TRIAL"]
    key = site.get("/orders/TRIAL")["pending_clarification"]["resume_key"]
    assert pending["pending_clarification"] == key
    assert pending["events"][-1]["request_hash"] == key
    assert "lost-tab-key" not in str(pending) and command["reason"] not in str(pending)
    site.post(RESUME, key, base)
    resumed = inspect(db, root)["orders"]["TRIAL"]
    assert resumed["pending_clarification"] is None
    assert resumed["events"][:-1] == pending["events"]
    assert resumed["events"][-1]["action"] == "REVIEW"
    assert resumed["events"][-1]["request_hash"] != key


def test_inventory_reopens_superseded_current_and_historical_exports_read_only(
    db, site, release, review_bundle, monkeypatch
):
    info = start(site, release, review_bundle, "complete")
    rid = info["decision_revision_id"]
    signed = approve_request(site, info)
    repo, store = site.runner.repo, site.runner.store
    worker = ExportWorker(repo, store)

    def export(scope):
        path = f"/decisions/{rid}/exports"
        job = site.post(path, "print-" + scope, export_request(info, "APPROVED", scope), 202)
        assert worker.run_once().status == "READY"
        return site.get("/exports/" + job["export_id"])

    first = export("CURRENT")
    data = inspect(db, store.root)
    assert data["orders"]["TRIAL"]["current_approval"] == rid
    assert data["approvals"][rid]["validation_hash"] == signed["validation_hash"]
    assert data["revisions"][rid]["payload_hash"] == info["payload_hash"]
    assert data["revisions"][rid]["selections"] == info["selections"]
    assert data["exports"][first["export_id"]]["current"] is True
    assert not any(
        secret in str(data)
        for secret in ("合成记录", "合成验证", str(store.root), "Reviewed immutable content")
    )
    report = repo.report(rid)
    later = repo.attach_report(
        "TRIAL", report.model_copy(update={"report_id": "supplement", "report_hash": None})
    )
    archive = export("HISTORICAL")
    connect = Database.connect

    def read_only(self):
        connection = connect(self)
        connection.read_only = True
        return connection

    with monkeypatch.context() as mp:
        mp.setattr(Database, "connect", read_only)
        mp.setattr(Path, "mkdir", lambda *a, **kw: pytest.fail("Created a directory"))
        saved = inspect(db, store.root)
        assert saved == inspect(db, store.root)
    current = saved["orders"]["TRIAL"]
    assert current["approved_revision_id"] == current["working_revision_id"] == rid
    assert current["current_approval"] is None
    assert saved["approvals"] == data["approvals"]
    reports = saved["revisions"][rid]["reports"]
    assert [r["report_hash"] for r in reports] == [report.report_hash, later.report_hash]
    for job in (first, archive):
        item = saved["exports"][job["export_id"]]
        assert not item["current"]
        assert item["scope"] == job["scope"]
        assert item["file_hash"] == job["file_hash"]
        assert item["manifest_hash"] == canonical_hash(job["manifest"])
    store.path(first["file_hash"]).unlink()
    rejected(db, store.root)


def test_older_generation_and_nonfinal_checkpoints_remain_required(
    db, site, review_bundle, release
):
    info = start(site, release, review_bundle, "complete")
    repo, store = site.runner.repo, site.runner.store
    upload(site, review_bundle, "review-tag", 1, info["decision_revision_id"])
    old, current = (repo.snapshot("TRIAL", n) for n in (1, 2))
    original = next(
        d.byte_hash
        for d in old.documents
        if d.byte_hash not in {c.byte_hash for c in current.documents}
    )
    run = next(iter(inspect(db, store.root)["runs"].values()))
    assert len(run["attempts"]) == 4
    for digest in (original, run["attempts"][1]["output_hash"]):
        data = store.read(digest)
        store.path(digest).unlink()
        rejected(db, store.root)
        assert store.put(data) == digest


def test_checkpoint_of_cancelled_run_and_its_attempt_identity(
    db, release, native_bundle, load_case, tmp_path
):
    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path)
    first = runner.enqueue(request)
    assert runner.run_once()
    attempt = runner.cancel(first.run_id, "operator", "stop").attempts[0]
    data = inspect(db, tmp_path)
    assert data["runs"][first.run_id]["status"] == "CANCELLED"
    assert data["referenced_objects"].count(attempt.output_hash) == 1
    other = runner.enqueue(request.model_copy(update={"key": "another"}))
    claimed = runner.claim()
    # A valid digest and the right stage do not establish ownership by this attempt.
    with db.connect() as c:
        jobs.finish(c, claimed, attempt.output_hash)
    runner.cancel(other.run_id, "operator", "second-stop")
    rejected(db, tmp_path)


def test_valid_receipt_hash_cannot_authorize_unrelated_workbook_bytes(
    db, site, release, review_bundle
):
    item = start(site, release, review_bundle)
    rid = item["decision_revision_id"]
    repo, store = site.runner.repo, site.runner.store
    site.post(f"/decisions/{rid}/exports", "draft", export_request(item), 202)
    claim = ExportWorker(repo, store).claim()
    blob = store.put(b"synthetic unrelated content")
    receipt = ExportManifest(
        decision_revision_id=rid,
        payload_hash=item["payload_hash"],
        validation_hash=item["validation_hash"],
        file_hash=blob,
        destination=exports.object_name(blob),
        label="DRAFT",
    )
    with db.connect() as c:
        export_jobs.finish(c, claim, manifest=receipt)
        assert exports.status(c, claim.export_id)["status"] == "READY"
    rejected(db, store.root)


def test_pending_clarification_must_have_been_applied_to_the_new_input(
    db, release, load_case, native_bundle, tmp_path
):
    from busconfig.review.commands import ConfirmDemandCommand
    from tests.review_cases import identity, start_order

    store = BlobStore(tmp_path)
    repo, decision = start_order(db, release, load_case("complete"))
    source = repo.snapshot("DRAFT", 0)
    for document in source.documents:
        path = native_bundle / "orders" / "complete" / document.original_path
        assert store.put(path.read_bytes()) == document.byte_hash
    answer = ConfirmDemandCommand(
        **identity(decision), function_id="F-LEVEL", required=True, basis="Synthetic request"
    )
    # The generation advanced, but the answer is missing from the new source.
    repo.advance(answer.mutation(), source.model_copy(update={"input_generation": 1}))
    rejected(db, store.root)


def test_cancelled_run_cannot_keep_an_unbound_advisory_checkpoint(
    db, release, native_bundle, load_case, tmp_path
):
    from busconfig.workflow.records import Advice

    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path)
    run = runner.enqueue(request)
    assert runner.run_once()
    claimed = runner.claim()
    assert claimed.stage == "ASSESS" and claimed.model_pin is None
    output = runner.process(claimed).model_copy(update={"advice": Advice(status="NO_COMPARISON")})
    with db.connect() as c:
        jobs.finish(c, claimed, runner.store.put(canonical_json(output)))
    runner.cancel(run.run_id, "operator", "stop")
    rejected(db, tmp_path)


def test_replacements_keep_both_approvals_but_only_one_effective_choice(
    db, release, review_case, review_bundle, tmp_path
):
    from busconfig.review.service import approve_decision, replace_selection
    from tests.integration.test_review_approval import request
    from tests.integration.test_review_service import choose
    from tests.review_cases import start_order

    store = BlobStore(tmp_path)
    repo, base = start_order(db, release, review_case("review-tag"))
    for source in repo.snapshot("DRAFT", 0).documents:
        data = (review_bundle / "orders" / "review-tag" / source.original_path).read_bytes()
        assert store.put(data) == source.byte_hash
    first = replace_selection(choose(base, "INK.2"), repo)
    old = approve_decision(request(repo, first), repo)
    second = replace_selection(choose(first, "WAX.1", "replacement"), repo)
    current = approve_decision(request(repo, second, "new"), repo)

    data = inspect(db, tmp_path)
    assert data["orders"]["DRAFT"]["current_approval"] == current.decision_revision_id
    assert set(data["approvals"]) == {old.decision_revision_id, current.decision_revision_id}
    for approval, choice in ((old, "INK.2"), (current, "WAX.1")):
        rid = approval.decision_revision_id
        assert data["revisions"][rid]["selections"] == {"F-TAG": choice}
        assert data["approvals"][rid]["validation_hash"] == approval.validation_hash
