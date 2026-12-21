"""Keep signed and unsigned evidence across stricter v2 publication rules."""

from hashlib import sha256

import pytest

from busconfig.domain.serialization import canonical_hash
from busconfig.export.worker import ExportWorker
from busconfig.operations.inventory import inventory
from busconfig.persistence.artifacts import load_artifacts
from busconfig.persistence.records import Conflict
from tests.http_cases import Session, knowledge_files, start, with_server
from tests.integration.test_export_api import approve_request
from tests.integration.test_export_worker import job_for
from tests.knowledge_cases import former_catalog, replacement_catalog

REVIEW = "KNOWLEDGE_REVIEW_REQUIRED"


def test_history_rechecks_exact_bytes_pin_and_previous_active_spelling(
    tmp_path, monkeypatch, review_bundle
):
    from busconfig.domain.serialization import canonical_json
    from busconfig.persistence import catalog
    from tests.integration.test_knowledge_release import _ink_lifecycles

    with former_catalog(monkeypatch, review_bundle, tmp_path) as old:
        raw = canonical_json(old)
    pin = old.snapshot_id
    monkeypatch.setattr(catalog, "read_bytes", lambda c, k: raw)
    assert catalog.read_recorded(None, pin).problem == REVIEW
    with pytest.raises(Conflict, match="KNOWLEDGE_CONTENT_CONFLICT"):
        catalog.read_recorded(None, "sha256:" + "a" * 64)
    raw += b" "
    with pytest.raises(Conflict, match="KNOWLEDGE_CONTENT_CONFLICT"):
        catalog.read_recorded(None, pin)
    data = old.model_dump(mode="json", exclude={"snapshot_id"})
    contents = data["contents"]
    _ink_lifecycles(contents["profile"], contents["inputs"], "active", "ACTIVE")
    for group in (
        contents["attributes"]["assertions"],
        contents["library"]["configurations"],
        data["config_revisions"],
    ):
        for row in group:
            if row["config_revision_id"] == "INK.2":
                row["lifecycle"] = "ACTIVE"
    pin = canonical_hash(data)
    raw = canonical_json({"snapshot_id": pin, **data})
    with pytest.raises(ValueError, match="Multiple active"):
        catalog.read_recorded(None, pin)


def test_retired_installation_cannot_back_new_abstract_revisions(
    db, tmp_path, monkeypatch, review_bundle
):
    from tests.revision_cases import mutation, registered, revision, snapshot

    with former_catalog(monkeypatch, review_bundle, tmp_path) as old:
        repo = registered(db, old)
    before = repo.events("MICA-37")
    first = revision(old)
    assert repo.commit_revision(mutation(), first) == first
    with pytest.raises(Conflict, match=REVIEW):
        repo.commit_revision(mutation("later", "R1"), revision(old, "R2", "LEVEL-B.1", "R1"))
    with pytest.raises(Conflict, match=REVIEW):
        repo.advance(
            mutation("later", "R1", action="CONTEXT", knowledge_snapshot_id=old.snapshot_id),
            snapshot(1),
        )
    assert repo.events("MICA-37") == before


def test_job_admission_checks_immutable_catalog_outside_order_lock(
    site, db, release, review_bundle, monkeypatch
):
    from busconfig.persistence import catalog
    from tests.http_cases import create, upload

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    upload(site, review_bundle)
    read = catalog.read_snapshot
    checked = []

    def unblocked(connection, pin):
        with db.connect() as other:
            other.execute("SELECT id FROM order_root WHERE id='TRIAL' FOR UPDATE NOWAIT")
            checked.append(pin)
        return read(connection, pin)

    monkeypatch.setattr(catalog, "read_snapshot", unblocked)
    req = dict(
        expected_generation=1,
        expected_decision_revision_id=None,
        knowledge_snapshot_id=release.snapshot_id,
    )
    queued = site.post("/orders/TRIAL/runs", "initial", req, 202)
    assert checked == [release.snapshot_id]
    assert site.post("/orders/TRIAL/runs", "initial", req, 202) == queued
    assert checked == [release.snapshot_id]


def _finish_connections(site, view):
    for owner in ("F-TAG", "F-BEACON", "F-LEVEL"):
        next_view = site.post(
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
        view = site.get("/decisions/" + next_view["decision_revision_id"])
    assert view["selections"] == {"F-CALL": "SEND.1", "F-LAMP": "PULSE.1"}
    return view


def _ready(site, view, kind, key, scope="CURRENT"):
    url = job_for(site, view, kind=kind, key=key, scope=scope)
    assert ExportWorker(site.runner.repo, site.runner.store).run_once().status == "READY"
    return url, site.get(url)


def _download(site, url, digest, current):
    data = site.client.get(url + "?download=true", headers=site.headers(role="viewer"))
    assert data.status_code == 200
    assert data.headers["X-Export-Current"] == str(current).lower()
    assert "sha256:" + sha256(data.content).hexdigest() == digest


@pytest.mark.parametrize(
    "case,kind", [("complete", "APPROVED"), ("M40-r1", "DRAFT"), ("M40-r1", "APPROVED")]
)
def test_installed_v2_still_proves_original_decisions_and_bytes(
    db, tmp_path, review_bundle, monkeypatch, case, kind
):
    root = tmp_path / "api"
    signed = kind == "APPROVED"
    with (
        former_catalog(monkeypatch, review_bundle, tmp_path) as legacy,
        with_server(Session(db, root)) as site,
    ):
        view = start(site, legacy, review_bundle, case)
        if case == "M40-r1" and signed:
            view = _finish_connections(site, view)
        if signed:
            signature = approve_request(site, view)
        url, original = _ready(site, view, kind, "original")
        rid = view["decision_revision_id"]
        before = inventory(db, root)
    with with_server(Session(db, root)) as site:
        assert inventory(db, root) == before
        repo = site.runner.repo
        release = replacement_catalog(review_bundle)
        repo.install(release)
        with pytest.raises(Conflict, match=REVIEW):
            repo.knowledge(legacy.snapshot_id)
        with pytest.raises(ValueError, match="Multiple active revisions"):
            repo.install(legacy)
        installed = inventory(db, root)
        assert set(installed["knowledge"]) == {legacy.snapshot_id, release.snapshot_id}
        assert installed["knowledge"][legacy.snapshot_id]["snapshot_hash"] == canonical_hash(legacy)
        assert installed["revisions"] == before["revisions"]
        assert installed["approvals"] == before["approvals"]
        assert installed["exports"] == before["exports"]
        item = load_artifacts(repo, rid)
        assert item.current and item.approved == signed
        assert item.knowledge_problem == REVIEW
        if signed:
            assert approve_request(site, view) == signature
            assert item.current_approval.validation_hash == signature["validation_hash"]
        detail = "/decisions/" + rid
        now = site.get(detail)
        assert now["knowledge_problem"] == REVIEW and not now["can_approve"]
        assert now["state"] == ("APPROVED" if signed else "DRAFT")
        assert now["report"] == view["report"]
        for owner in legacy.function_ids:
            fn = site.get(detail + "/functions/" + owner)
            assert fn["knowledge_problem"] == REVIEW
            assert not fn["can_confirm_gap"] and not fn["correctable_facts"]
        assert site.get(url) == original
        _download(site, url, original["file_hash"], original["current"])
        _, extra = _ready(site, view, kind, "reprint")
        assert extra["file_hash"] == original["file_hash"]
        # Moving to a usable pin changes the generation, never the old record.
        cmd = dict(
            knowledge_snapshot_id=release.snapshot_id,
            expected_generation=view["input_generation"],
            expected_decision_revision_id=rid,
            reason="Reviewed replacement",
        )
        rebound = site.post("/orders/TRIAL/context", "pin", cmd)
        assert rebound["input_generation"] == view["input_generation"] + 1
        assert not site.get("/orders/TRIAL")["current_approval"]
        assert site.get(detail)["state"] == "SUPERSEDED"
        _download(site, url, original["file_hash"], False)
        historical, _ = _ready(site, view, kind, "history", "HISTORICAL")
        assert site.get(historical)["scope"] == "HISTORICAL"
        assert inventory(db, root)["approvals"] == before["approvals"]
        site.runner.store.path(original["file_hash"]).write_bytes(b"wrong file")
        with pytest.raises(ValueError, match="INVENTORY_MISMATCH"):
            inventory(db, root)


def test_web_release_still_binds_native_files_but_cannot_authorize_new_work(
    db, tmp_path, review_bundle, monkeypatch
):
    root = tmp_path / "api"
    with (
        former_catalog(monkeypatch, review_bundle, tmp_path) as legacy,
        with_server(Session(db, root)) as site,
    ):
        files = knowledge_files(tmp_path)
        draft = site.request("POST", "/knowledge/imports", 201, key="import", files=files)
        assert draft["snapshot_id"] == legacy.snapshot_id and draft["releasable"]
        confirm = dict(
            import_id=draft["import_id"],
            knowledge_snapshot_id=legacy.snapshot_id,
            reason="Reviewed",
        )
        receipt = site.post("/knowledge/releases", "accept", confirm, 201)
        view = start(site, legacy, review_bundle, "complete")
        assert view["can_approve"]
        cmd = dict(
            expected_generation=1,
            expected_decision_revision_id=view["decision_revision_id"],
            knowledge_snapshot_id=legacy.snapshot_id,
        )
        first = site.post("/orders/TRIAL/runs", "more", cmd, 202)
        before = inventory(db, root)
    with with_server(Session(db, root)) as site:
        assert inventory(db, root) == before
        assert site.post("/knowledge/releases", "accept", confirm, 201) == receipt
        assert (
            site.post("/knowledge/releases", "other", confirm, 409)["code"]
            == "KNOWLEDGE_CONTENT_CONFLICT"
        )
        assert site.get("/knowledge/releases")["releases"][0]["knowledge_problem"] == REVIEW
        rid = view["decision_revision_id"]
        old = "/decisions/" + rid
        recorded = site.get(old)
        assert recorded["approval_eligible"] and not recorded["can_approve"]
        assert recorded["knowledge_problem"] == REVIEW
        sign = dict(
            expected_generation=1,
            payload_hash=view["payload_hash"],
            validation_hash=view["validation_hash"],
            reason="Check",
        )
        assert site.post(old + "/approvals", "sign", sign, 409)["code"] == REVIEW
        edit = site.request(
            "PUT",
            "/orders/TRIAL/functions/F-LEVEL/selection",
            409,
            key="replace",
            json=dict(
                expected_decision_revision_id=rid, config_revision_id="LEVEL-A.1", reason="Check"
            ),
        )
        assert edit["code"] == REVIEW
        assert site.post("/orders/TRIAL/runs", "more", cmd, 202)["run_id"] == first["run_id"]
        assert site.post("/orders/TRIAL/runs", "next", cmd, 409)["code"] == REVIEW
        result = site.drain(first["run_id"])
        assert (result["status"], result["error_code"]) == ("FAILED", REVIEW)
        assert not result["result_revision_id"]
        assert inventory(db, root)["revisions"] == before["revisions"]
        site.runner.store.path(draft["inventory"]["library-layout.json"]).unlink()
        with pytest.raises(ValueError, match="INVENTORY_MISMATCH"):
            inventory(db, root)
