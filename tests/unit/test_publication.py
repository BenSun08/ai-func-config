"""Storage must contain only complete objects, even while native files are being parsed."""

from pathlib import Path

import pytest

from busconfig.api import knowledge
from busconfig.domain.contracts import OrderSnapshot
from busconfig.operations.archive_files import scan_store
from busconfig.persistence.records import Conflict
from busconfig.workflow import stages
from busconfig.workflow.files import BlobStore, digest
from tests.http_cases import knowledge_files


def test_order_staging_is_outside_archived_data(
    tmp_path, native_bundle, load_case, release, monkeypatch
):
    store = BlobStore(tmp_path / "active")
    order = load_case("E01")
    files = {}
    for doc in order.source_documents:
        data = (native_bundle / "orders" / "E01" / (doc.role + ".xlsx")).read_bytes()
        files[store.put(data)] = len(data)
    snapshot = OrderSnapshot(
        order_id="STAGING", snapshot_id="INIT", input_generation=0, documents=(), context={}
    )
    original = stages.inspect_order_sources

    def inspect(documents, *args, **kwargs):
        assert documents
        assert scan_store(store.root) == files
        assert all(not Path(d.original_path).is_relative_to(store.root) for d in documents)
        return original(documents, *args, **kwargs)

    monkeypatch.setattr(stages, "inspect_order_sources", inspect)
    linked, _ = stages.inspect_documents(store, order.source_documents, release, snapshot=snapshot)
    assert linked.order_snapshot_id == order.order_snapshot_id


def test_library_staging_is_outside_archived_data(tmp_path, native_bundle, monkeypatch):
    store = BlobStore(tmp_path / "active")
    files = {name: data for _, (name, data) in knowledge_files(native_bundle)}
    actual = knowledge.read_guarded_archive
    read = []

    def guarded(source, limits):
        assert scan_store(store.root) == {}
        assert not Path(source.original_path).is_relative_to(store.root)
        read.append(source.role)
        return actual(source, limits)

    monkeypatch.setattr(knowledge, "read_guarded_archive", guarded)
    result, _ = knowledge._compile(files)
    assert len(read) == 3 and result.validated_snapshot()


@pytest.mark.parametrize("winner", [b"expected", b"unexpected"])
def test_concurrent_publish_never_replaces_an_existing_object(tmp_path, monkeypatch, winner):
    import os

    store = BlobStore(tmp_path)
    key = digest(b"expected")
    path = store.path(key)
    original = os.fsync
    touched = []

    def race(fd):
        original(fd)
        if not touched:
            path.write_bytes(winner)
            touched.append(path.stat().st_ino)

    monkeypatch.setattr(os, "fsync", race)
    if winner == b"expected":
        assert store.put(winner) == key
    else:
        with pytest.raises(Conflict, match="ARTIFACT_MISMATCH"):
            store.put(b"expected")
    assert touched == [path.stat().st_ino]
    assert path.read_bytes() == winner
    assert list(store.directory.iterdir()) == [path]
