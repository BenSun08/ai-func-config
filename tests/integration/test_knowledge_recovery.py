"""Original command identity and explicit replacement for unavailable releases."""

import json

import pytest

from busconfig.operations.inventory import inventory
from tests.http_cases import Session, create, upload, upload_items, with_server
from tests.integration.test_workbook_policy import former_policy, old_order
from tests.knowledge_cases import former_catalog, replacement_catalog


def replacement(bundle, pin, gen=0, *, replace_all=True, reason="Change reviewed release"):
    form = upload_items(bundle, "complete", generation=gen)
    data = form["data"]
    meta = json.loads(data["metadata"])
    meta.update(replacement_knowledge_snapshot_id=pin, replace_all=replace_all)
    if reason:
        meta["reason"] = reason
    data["metadata"] = json.dumps(meta)
    return form


def test_exact_create_retries_and_first_upload_after_upgrade(
    db, review_bundle, monkeypatch, tmp_path
):
    root = tmp_path / "api"
    with (
        former_catalog(monkeypatch, review_bundle, tmp_path) as legacy,
        with_server(Session(db, root)) as site,
    ):
        pin = site.runner.repo.install(legacy)
        created = create(site, pin)
    with with_server(Session(db, root)) as site:
        repo = site.runner.repo
        release = replacement_catalog(review_bundle)
        repo.install(release)
        assert create(site, pin) == created
        cmd = dict(
            schema_version="1.0",
            order_id="TRIAL",
            context={"label": "合成验证 102"},
            knowledge_snapshot_id=pin,
        )
        assert (
            site.post("/orders", "new", cmd, 409, role="editor")["code"] == "IDEMPOTENCY_CONFLICT"
        )
        assert (
            site.post("/orders", "new", {**cmd, "knowledge_snapshot_id": release.snapshot_id}, 409)[
                "code"
            ]
            == "IDEMPOTENCY_CONFLICT"
        )
        assert (
            site.post("/orders", "new", {**cmd, "order_id": "SECOND"}, 409)["code"]
            == "KNOWLEDGE_REVIEW_REQUIRED"
        )
        assert site.get("/orders/SECOND", 404)["code"] == "NOT_FOUND"
        assert site.get("/orders/TRIAL")["knowledge_problem"] == "KNOWLEDGE_REVIEW_REQUIRED"
        path = "/orders/TRIAL/documents"
        failure = site.request(
            "POST", path, 409, key="first", **upload_items(review_bundle, "complete")
        )
        assert failure["code"] == "KNOWLEDGE_REVIEW_REQUIRED"
        for invalid in (dict(replace_all=False), dict(reason=None)):
            site.request(
                "POST",
                path,
                422,
                key="first",
                **replacement(review_bundle, release.snapshot_id, **invalid),
            )
        assert repo.state("TRIAL").input_generation == 0 and len(repo.events("TRIAL")) == 1
        form = replacement(review_bundle, release.snapshot_id)
        item = site.request("POST", path, 201, key="first", **form)
        assert item["input_generation"] == 1
        assert site.request("POST", path, 201, key="first", **form) == item
        assert create(site, pin) == created
        assert (
            site.request("POST", path, 409, key="first", **upload_items(review_bundle, "complete"))[
                "code"
            ]
            == "IDEMPOTENCY_CONFLICT"
        )
        source = site.get("/orders/TRIAL")
        assert (
            source["knowledge_snapshot_id"] == release.snapshot_id
            and not source["knowledge_problem"]
        )
        action = repo.events("TRIAL")[-1].request
        assert action.action == "UPLOAD" and action.reason == "Change reviewed release"
        assert action.inputs["knowledge_snapshot_id"] == release.snapshot_id
        pins = inventory(db, root)["orders"]["TRIAL"]["snapshots"]
        assert [s["knowledge_snapshot_id"] for s in pins] == [pin, release.snapshot_id]


@pytest.mark.parametrize("retired_book", [False, True])
def test_explicit_full_import_replaces_both_without_implicit_migration(
    db, review_bundle, monkeypatch, tmp_path, retired_book
):
    root = tmp_path / "api"
    with (
        former_catalog(monkeypatch, review_bundle, tmp_path) as legacy,
        with_server(Session(db, root)) as site,
    ):
        if retired_book:
            with former_policy(monkeypatch):
                old_order(site, legacy, review_bundle)
        else:
            site.runner.repo.install(legacy)
            create(site, legacy.snapshot_id)
            upload(site, review_bundle, "complete")
    with with_server(Session(db, root)) as site:
        repo = site.runner.repo
        release = replacement_catalog(review_bundle)
        repo.install(release)
        original = repo.snapshot("TRIAL", 1)
        path = "/orders/TRIAL/documents"
        form = replacement(review_bundle, release.snapshot_id, 1)
        assert site.request("POST", path, 201, key="new", **form)["input_generation"] == 2
        assert original == repo.snapshot("TRIAL", 1)
        assert repo.snapshot("TRIAL", 2).documents
        run = site.post(
            "/orders/TRIAL/runs",
            "usable",
            dict(
                expected_generation=2,
                expected_decision_revision_id=None,
                knowledge_snapshot_id=release.snapshot_id,
            ),
            202,
        )
        result = site.drain(run["run_id"])
        assert site.get("/decisions/" + result["result_revision_id"])["selections"] == {
            "F-LEVEL": "LEVEL-A.1"
        }
        assert inventory(db, root)["knowledge"][release.snapshot_id]
        # Do not turn a recovery parameter into an ordinary catalog-change bypass.
        form = replacement(review_bundle, legacy.snapshot_id, 2)
        meta = form["data"]
        meta["metadata"] = json.dumps(
            dict(
                json.loads(meta["metadata"]),
                expected_decision_revision_id=result["result_revision_id"],
            )
        )
        assert (
            site.request("POST", path, 409, key="again", **form)["code"]
            == "CONTEXT_CHANGE_REQUIRED"
        )
        assert repo.state("TRIAL").input_generation == 2
