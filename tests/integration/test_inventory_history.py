"""A backup preserves historical facts, including records unusable for new work."""

from shutil import copytree

import pytest

from busconfig.domain.contracts import ExportManifest
from busconfig.domain.serialization import canonical_hash
from busconfig.export.workbook import verify_workbook
from busconfig.operations.inventory import inventory
from busconfig.persistence.evidence import input_snapshot
from busconfig.persistence.records import Conflict
from busconfig.persistence.repository import PostgresRepository
from busconfig.workflow.files import BlobStore, digest
from tests.integration.test_export_api import export_request
from tests.integration.test_manual_versions import signed_legacy_export
from tests.revision_cases import snapshot


def test_signed_conflict_remains_a_historical_original_in_the_inventory(
    db, site, review_bundle, release, monkeypatch, tmp_path
):
    previous, signed, url, original = signed_legacy_export(
        site, review_bundle, release, monkeypatch
    )
    store = site.runner.store
    rid = previous["decision_revision_id"]
    path = "/decisions/" + rid
    current = site.get(path)
    assert current["signed_manual_mismatch"] and not current["can_approve"]
    file_hash = original["file_hash"]
    raw = store.read(file_hash)
    repo = site.runner.repo
    manifest = ExportManifest.model_validate(original["manifest"])
    with pytest.raises(Conflict, match="CHECK_MISMATCH"):
        verify_workbook(
            store.path(file_hash), repo.revision(rid), repo.report(rid), manifest, repo=repo
        )
    result = inventory(db, store.root)
    assert result["orders"]["TRIAL"]["current_approval"] is None
    assert result["approvals"][rid]["validation_hash"] == signed["validation_hash"]
    (entry,) = result["exports"].values()
    assert not entry["current"] and entry["scope"] == "CURRENT"
    assert entry["kind"] == "APPROVED" and entry["file_hash"] == file_hash
    assert entry["manifest_hash"] == original["manifest_hash"]
    assert file_hash in result["referenced_objects"]
    other = BlobStore(copytree(store.root, tmp_path / "other"))
    assert inventory(db, other.root) == result
    assert other.read(file_hash) == raw
    assert site.get(url) == {**original, "current": False}
    assert site.get("/orders/TRIAL")["current_approval"] is None
    response = site.post(
        path + "/exports", "archived-only", export_request(current, "APPROVED"), 409
    )
    assert response["code"] == "APPROVAL_REQUIRED"
    download = site.client.get(url + "?download=true", headers=site.headers(role="viewer"))
    assert download.status_code == 200 and download.content == raw
    other.path(file_hash).write_bytes(raw[:-1] + b"x")
    assert digest(other.path(file_hash).read_bytes()) != file_hash
    with pytest.raises(ValueError, match="^INVENTORY_MISMATCH$"):
        inventory(db, other.root)
    other.path(file_hash).unlink()
    with pytest.raises(ValueError, match="^INVENTORY_MISMATCH$"):
        inventory(db, other.root)


def test_opaque_pre_web_fields_cannot_claim_references_or_block_capture(db, load_case, tmp_path):
    repo = PostgresRepository(db)
    store = BlobStore(tmp_path)
    doc = load_case("complete").source_documents[0].model_dump(mode="json")
    opaque = snapshot(order="dummy").model_dump(mode="json")
    opaque["documents"] = [{"document_id": "not-a-source"}]
    values = (False, None, 0, "", {}, [{"documents": 0}], [{"documents": [doc]}], [opaque])
    originals = {}
    for ix, value in enumerate(values):
        item = snapshot(order=f"similar-{ix}").model_copy(
            update={
                "context": {
                    "order_snapshot_id": "S0",
                    "catalog_function_ids": (),
                    "baselines": value,
                }
            }
        )
        repo.create(item, "reviewer", "create")
        originals[item.order_id] = canonical_hash(item)
    result = inventory(db, store.root)
    assert not result["referenced_objects"] and result["orders"].keys() == originals.keys()
    for key, expected in originals.items():
        (source,) = result["orders"][key]["snapshots"]
        assert source["snapshot_hash"] == expected and source["baselines"] == []


def test_legacy_typed_baseline_still_requires_all_originals(db, load_case, native_bundle, tmp_path):
    store = BlobStore(tmp_path)
    repo = PostgresRepository(db)
    order = load_case("complete")
    baseline = input_snapshot("OLD", 0, load_case("E01"))
    # A pre-ledger snapshot may have a typed baseline without a linked_order_v1 pin.
    context = order.context.model_copy(update={"baselines": (baseline,)})
    item = input_snapshot("NEW", 0, order).model_copy(
        update={"context": context.model_dump(mode="json")}
    )
    repo.create(item, "reviewer", "create")
    for source in item.documents:
        assert (
            store.put((native_bundle / "orders" / "complete" / source.original_path).read_bytes())
            == source.byte_hash
        )
    with pytest.raises(ValueError, match="^INVENTORY_MISMATCH$"):
        inventory(db, store.root)
    for old in baseline.documents:
        assert (
            store.put((native_bundle / "orders" / "E01" / old.original_path).read_bytes())
            == old.byte_hash
        )
    found = inventory(db, store.root)
    (before,) = found["orders"]["NEW"]["snapshots"][0]["baselines"]
    assert before["snapshot_hash"] == canonical_hash(baseline)
    assert {d.byte_hash for d in baseline.documents} <= set(found["referenced_objects"])


@pytest.mark.parametrize(
    ("header", "identity", "extras"),
    [
        ("S0", "S0", {}),
        (0, "0", {}),
        (False, "false", {}),
        ([0], "[0]", {}),
        ({"old": False}, '{"old":false}', {}),
        ("S0", "S0", {"operator_note": "Prior documented observation"}),
    ],
)
def test_mixed_legacy_list_checks_every_document_recognized_by_migration_003(
    db, load_case, native_bundle, tmp_path, header, identity, extras
):
    repo = PostgresRepository(db)
    store = BlobStore(tmp_path)
    doc = load_case("E01").source_documents[0]
    before = snapshot(order="old").model_dump(mode="json")
    before["documents"] = [{"other": "metadata"}, doc.model_dump(mode="json") | extras]
    data = {"order_snapshot_id": header, "catalog_function_ids": (), "baselines": [before]}
    source = snapshot(identity=identity).model_copy(update={"context": data})
    repo.create(source, "operator", "register")
    with db.connect() as connection:
        assert connection.execute(
            "SELECT 1 FROM identity_binding WHERE namespace='source' AND identifier=%s",
            (doc.document_id,),
        ).fetchone()
    with pytest.raises(ValueError, match="^INVENTORY_MISMATCH$"):
        inventory(db, store.root)
    assert (
        store.put((native_bundle / "orders" / "E01" / doc.original_path).read_bytes())
        == doc.byte_hash
    )
    result = inventory(db, store.root)
    assert result["referenced_objects"] == [doc.byte_hash]
    current = result["orders"][source.order_id]["snapshots"][0]
    assert current["snapshot_hash"] == canonical_hash(source)
    assert not current["baselines"]


@pytest.mark.parametrize(("header", "identity"), [(None, "null"), (False, "0"), (0, "false")])
def test_legacy_header_comparison_does_not_coerce_unrelated_metadata(
    db, load_case, tmp_path, header, identity
):
    store = BlobStore(tmp_path)
    doc = load_case("E01").source_documents[0]
    old = snapshot(order="old").model_dump(mode="json")
    old["documents"] = [doc.model_dump(mode="json")]
    data = {"order_snapshot_id": header, "catalog_function_ids": (), "baselines": [old]}
    source = snapshot(identity=identity).model_copy(update={"context": data})
    PostgresRepository(db).create(source, "operator", "register")
    with db.connect() as connection:
        assert not connection.execute(
            "SELECT 1 FROM identity_binding WHERE namespace='source' AND identifier=%s",
            (doc.document_id,),
        ).fetchone()
    result = inventory(db, store.root)
    assert not result["referenced_objects"]
    assert result["orders"][source.order_id]["snapshots"][0]["snapshot_hash"] == canonical_hash(
        source
    )


def test_corrupt_typed_baselines_cannot_fall_back_to_opaque_metadata(db, tmp_path):
    repo = PostgresRepository(db)
    store = BlobStore(tmp_path)
    data = dict(
        linked_order_v1="sha256:" + "1" * 64,
        order_snapshot_id="S0",
        catalog_function_ids=(),
        baselines=False,
    )
    repo.create(snapshot().model_copy(update={"context": data}), "operator", "register")
    with pytest.raises(ValueError, match="^INVENTORY_MISMATCH$"):
        inventory(db, store.root)
