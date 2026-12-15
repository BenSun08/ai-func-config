"""Upgrade a real immutable order without altering old source bindings."""

import json
from contextlib import contextmanager

import pytest

from busconfig.api import intake
from busconfig.domain.order_sources import order_id
from busconfig.ingest import xlsx_parser
from busconfig.orders import native
from busconfig.persistence.evidence import input_snapshot
from tests.http_cases import create, start, upload_items
from tests.integration.test_export_api import approve_request

PRIOR = "xlsx-values-prior"


@contextmanager
def prior_reader(monkeypatch, *, legacy=False):
    with monkeypatch.context() as prior:
        for module in (xlsx_parser, native, intake):
            prior.setattr(module, "PARSER_VERSION", PRIOR)
        if legacy:
            # Older code predates reader-aware IDs. Force its exact convention even
            # when running this test against a release with the newer identity code.
            def historical(role, revision, byte_hash, *args, **kwargs):
                return order_id("DOC", role, revision, byte_hash[7:])

            prior.setattr(native, "native_document_id", historical, raising=False)
        yield


def ids(documents):
    return {d.role: d.document_id for d in documents}


def test_native_file_identity_tracks_reader_even_if_bytes_are_identical(
    release, review_bundle, monkeypatch
):
    folder = review_bundle / "orders" / "complete"
    with prior_reader(monkeypatch):
        old = native.load_native_order(folder, release)
    new = native.load_native_order(folder, release)
    assert {d.byte_hash for d in old.source_documents} == {
        d.byte_hash for d in new.source_documents
    }
    assert not set(ids(old.source_documents).values()).intersection(
        ids(new.source_documents).values()
    )
    assert {b.block_id for b in old.source_blocks}.isdisjoint(b.block_id for b in new.source_blocks)
    assert ids(new.source_documents) == ids(
        native.load_native_order(folder, release).source_documents
    )


@pytest.mark.parametrize("legacy", [True, False])
def test_reimport_identical_bytes_after_reader_upgrade(
    site, release, review_bundle, monkeypatch, legacy
):
    repo = site.runner.repo
    with prior_reader(monkeypatch, legacy=legacy):
        old = start(site, release, review_bundle, "complete")
        approval = approve_request(site, old)
        pinned = repo.snapshot("TRIAL", 1)
        assert all(d.parser_version == PRIOR for d in pinned.documents)
        if legacy:
            assert all(
                d.document_id == order_id("DOC", d.role, d.business_revision, d.byte_hash[7:])
                for d in pinned.documents
            )
        else:
            native_old = native.load_native_order(review_bundle / "orders" / "complete", release)
            assert ids(native_old.source_documents) == ids(pinned.documents)
    assert approve_request(site, old) == approval
    first = upload_items(review_bundle, "complete")
    route = "/orders/TRIAL/documents"
    assert site.request("POST", route, 201, key="upload-0", **first)["input_generation"] == 1
    revision = old["decision_revision_id"]
    form = upload_items(review_bundle, "complete", generation=1, revision=revision)
    updated = site.request("POST", route, 201, key="upgrade", **form)
    assert updated["input_generation"] == 2
    assert updated == site.request("POST", route, 201, key="upgrade", **form)
    assert site.get("/orders/TRIAL")["current_approval"] is None
    assert repo.snapshot("TRIAL", 1) == pinned
    assert site.get("/orders/TRIAL/imports/IN-1")["documents"] == old["documents"]
    assert approve_request(site, old) == approval
    current = repo.snapshot("TRIAL", 2)
    assert {d.role: d.byte_hash for d in current.documents} == {
        d.role: d.byte_hash for d in pinned.documents
    }
    assert all(d.parser_version == xlsx_parser.PARSER_VERSION for d in current.documents)
    assert not set(ids(pinned.documents).values()).intersection(ids(current.documents).values())
    same = upload_items(review_bundle, "complete", generation=2, revision=revision)
    # The working pointer still denotes the previous decision until replacement.
    assert site.request("POST", route, 409, key="redundant", **same)["code"] == "UNCHANGED_INPUT"
    site.post(
        "/orders",
        "other",
        dict(
            order_id="OTHER",
            context={},
            schema_version="1.0",
            knowledge_snapshot_id=release.snapshot_id,
        ),
        201,
    )
    site.request("POST", "/orders/OTHER/documents", 201, key="own", **first)
    assert ids(repo.snapshot("OTHER", 1).documents) == ids(current.documents)
    run = site.post(
        "/orders/TRIAL/runs",
        "new",
        dict(
            expected_generation=2,
            expected_decision_revision_id=revision,
            knowledge_snapshot_id=release.snapshot_id,
        ),
        202,
    )
    state = site.drain(run["run_id"])
    assert state["status"] == "SUCCEEDED"
    result = site.get("/decisions/" + state["result_revision_id"])
    assert result["can_approve"] and result["order_snapshot_id"] == updated["snapshot_id"]
    assert result["order_snapshot_id"] != old["order_snapshot_id"]


def test_obsolete_reader_blocks_new_signature_run_and_mixed_upload(
    site, release, review_bundle, monkeypatch
):
    with prior_reader(monkeypatch, legacy=True):
        old = start(site, release, review_bundle, "complete")
        assert old["can_approve"]
    revision = old["decision_revision_id"]
    path = "/decisions/" + revision
    state = site.get(path)
    assert state["approval_eligible"] and not state["can_approve"]
    assert state["source_problem"] == "WORKBOOK_READER_CHANGED"
    info = dict(
        expected_generation=1,
        payload_hash=old["payload_hash"],
        validation_hash=old["validation_hash"],
        reason="First approval",
    )
    assert site.post(path + "/approvals", "review", info, 409)["code"] == "WORKBOOK_READER_CHANGED"
    run = site.post(
        "/orders/TRIAL/runs",
        "again",
        dict(
            expected_generation=1,
            expected_decision_revision_id=revision,
            knowledge_snapshot_id=release.snapshot_id,
        ),
        202,
    )
    failed = site.drain(run["run_id"])
    assert failed["status"] == "FAILED" and failed["error_code"] == "WORKBOOK_READER_CHANGED"
    assert failed["result_revision_id"] is None

    form = upload_items(review_bundle, "complete", generation=1, revision=revision)
    role, _ = form["files"].pop()
    meta = json.loads(form["data"]["metadata"])
    del meta["revisions"][role]
    form["data"]["metadata"] = json.dumps(meta)
    assert (
        site.request("POST", "/orders/TRIAL/documents", 409, key="partial", **form)["code"]
        == "WORKBOOK_READER_CHANGED"
    )
    assert site.get("/orders/TRIAL")["input_generation"] == 1


def test_registry_conflict_unrelated_to_the_reader_is_not_rekeyed(site, release, review_bundle):
    repo = site.runner.repo
    repo.install(release)
    order = native.load_native_order(review_bundle / "orders" / "complete", release)
    snapshot = input_snapshot("CONFLICT", 0, order)
    original, *rest = snapshot.documents
    forged = original.model_copy(
        update={"byte_hash": "sha256:" + "f" * 64, "parser_version": PRIOR}
    )
    repo.create(snapshot.model_copy(update={"documents": (forged, *rest)}), "tester", "first")
    create(site, release.snapshot_id)
    data = upload_items(review_bundle, "complete")
    result = site.request("POST", "/orders/TRIAL/documents", 409, key="upload", **data)
    assert result["code"] == "IDENTITY_CONFLICT" and repo.state("TRIAL").input_generation == 0


def test_layout_version_is_part_of_native_source_identity():
    prefix = ("logic", "r1", "sha256:" + "d" * 64)
    current = native.native_document_id(*prefix, "xlsx-values-v2", "mica-logic-v1")
    assert current == order_id("DOC", "logic", "r1", "d" * 64)
    assert (
        len(
            {
                current,
                native.native_document_id(*prefix, "xlsx-values-v2", "mica-logic-v2"),
                native.native_document_id(*prefix, "xlsx-values-v3", "mica-logic-v1"),
                native.native_document_id(*prefix, "xlsx-values-v3", "mica-logic-v2"),
            }
        )
        == 4
    )
