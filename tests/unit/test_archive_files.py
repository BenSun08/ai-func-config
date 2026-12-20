"""Only complete and isolated file trees can be captured or installed."""

import hashlib
import os

import pytest

from busconfig.workflow.files import BlobStore


def test_detached_file_is_preserved_and_restored_as_a_new_private_copy(tmp_path):
    from busconfig.operations.archive_files import copy_store, scan_store

    source = BlobStore(tmp_path / "active")
    data = b"detached synthetic checkpoint"
    key = source.put(data)
    target = tmp_path / "archive"
    target.mkdir()
    expected = {key: len(data)}
    assert (
        scan_store(source.root) == copy_store(source.root, target) == scan_store(target) == expected
    )
    assert not source.path(key).samefile(target / "objects" / key[7:])
    with pytest.raises(ValueError, match="^TARGET_NOT_EMPTY$"):
        copy_store(source.root, target)
    source.path(key).write_bytes(b"changed")
    assert BlobStore(target).read(key) == data
    with pytest.raises(ValueError, match="^INVALID_OBJECT$"):
        scan_store(source.root)


@pytest.mark.parametrize(
    "bad",
    [
        "file",
        "directory",
        "pending",
        "symlink",
        "hardlink",
        "missing",
        "fifo",
        "wrong",
        "root_link",
        "objects_link",
    ],
)
def test_scan_never_follows_or_ignores_other_storage(tmp_path, bad):
    from busconfig.operations.archive_files import scan_store

    source = BlobStore(tmp_path / "active")
    original = source.path(source.put(b"native"))
    root = source.root
    if bad == "file":
        (root / "other").touch()
    if bad == "directory":
        (source.directory / "other").mkdir()
    if bad == "pending":
        (source.directory / "write.tmp").touch()
    if bad == "symlink":
        original.rename(tmp_path / "other")
        original.symlink_to(tmp_path / "other")
    if bad == "hardlink":
        (tmp_path / "other").hardlink_to(original)
    if bad == "missing":
        source.directory.rename(tmp_path / "other")
    if bad == "fifo":
        original.unlink()
        os.mkfifo(original)
    if bad == "wrong":
        original.rename(source.directory / ("a" * 64))
    if bad == "root_link":
        root = tmp_path / "other"
        root.symlink_to(source.root, target_is_directory=True)
    if bad == "objects_link":
        source.directory.rename(tmp_path / "other")
        source.directory.symlink_to(tmp_path / "other", target_is_directory=True)
    with pytest.raises(ValueError):
        scan_store(root)


def test_copy_and_scan_reject_nonempty_directory_or_redirect(tmp_path):
    from busconfig.operations.archive_files import copy_store

    store = BlobStore(tmp_path / "source")
    store.put(b"synthetic")
    occupied = tmp_path / "occupied"
    occupied.mkdir()
    keep = occupied / "retain"
    keep.write_bytes(b"untouched")
    with pytest.raises(ValueError, match="^TARGET_NOT_EMPTY$"):
        copy_store(store.root, occupied)
    assert list(occupied.iterdir()) == [keep] and keep.read_bytes() == b"untouched"
    link = tmp_path / "link"
    real = tmp_path / "real"
    real.mkdir()
    link.symlink_to(real, target_is_directory=True)
    with pytest.raises(ValueError):
        copy_store(store.root, link)
    assert list(real.iterdir()) == []


def test_dump_fingerprint_is_checked_without_changing_file_position(tmp_path):
    from busconfig.operations.archive_files import fingerprint_file, regular

    p = tmp_path / "archive"
    data = b"synthetic" * 240000
    p.write_bytes(data)
    with regular(p) as f:
        assert fingerprint_file(f) == {
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        assert f.tell() == 0
    alias = tmp_path / "duplicate"
    alias.hardlink_to(p)
    with pytest.raises(ValueError), regular(p):
        pytest.fail("linked archive accepted")
