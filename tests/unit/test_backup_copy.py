"""Bounded transfer and complete teardown of synthetic isolated installations."""

import os
import stat
from types import SimpleNamespace

import pytest

from scripts import rehearsal, restore
from scripts.release_files import ReleaseError


@pytest.mark.parametrize("fail", [{"last"}, {"middle"}, {"last", "first"}])
def test_failed_discard_does_not_skip_other_targets(tmp_path, monkeypatch, fail):
    visited = []
    fake = SimpleNamespace(
        demonstrate=lambda _: {"demo": {}}, engine=None, targets=["first", "middle", "last"]
    )
    monkeypatch.setattr(rehearsal, "verify_bundle", lambda: {})
    monkeypatch.setattr(rehearsal, "Exercise", lambda *args: fake)
    monkeypatch.setattr(rehearsal, "exercise", lambda *args: {})
    monkeypatch.setattr(rehearsal, "credentials", lambda *args: {})

    def discard(engine, name):
        visited.append(name)
        if name in fail:
            raise ReleaseError("Changed instance")

    monkeypatch.setattr(rehearsal, "discard", discard)
    with pytest.raises(ReleaseError):
        rehearsal.rehearse(tmp_path / "trial", tmp_path / "wheels", False)
    assert visited == ["last", "middle", "first"]
    assert not (tmp_path / "trial/rehearsal.json").exists()


@pytest.fixture
def private(tmp_path):
    folder = tmp_path / "saved"
    archive = folder / "transfer/archive"
    objects = archive / "files/objects"
    objects.mkdir(parents=True)
    for path in (
        folder / "receipt.json",
        archive / "manifest.json",
        archive / "database.dump",
        objects / ("a" * 64),
    ):
        path.write_bytes(b"synthetic " + path.name.encode())
    for path in [folder, *folder.rglob("*")]:
        path.chmod(0o700 if path.is_dir() else 0o600)
    return folder


def test_private_copy_survives_restrictive_umask_and_is_independent(tmp_path, private):
    staged = tmp_path / "staged"
    old = os.umask(0o077)
    try:
        restore.stage_backup(private, staged)
    finally:
        os.umask(old)
    assert stat.S_IMODE(staged.stat().st_mode) == 0o700
    for original in private.rglob("*"):
        copy = staged / original.relative_to(private)
        assert not copy.samefile(original)
        assert stat.S_IMODE(original.stat().st_mode) == (0o700 if original.is_dir() else 0o600)
        expected = 0o750 if copy.is_dir() else 0o640
        if copy.name == "receipt.json":
            expected = 0o600
        assert stat.S_IMODE(copy.stat().st_mode) == expected
        assert copy.stat().st_gid == os.getegid()
        if copy.is_file():
            assert copy.read_bytes() == original.read_bytes()
    with pytest.raises((FileExistsError, ReleaseError)):
        restore.stage_backup(private, staged)


@pytest.mark.parametrize(
    "change",
    [
        "symlink",
        "hardlink",
        "fifo",
        "directory_link",
        "extra",
        "missing",
        "unknown",
        "nested",
        "public",
    ],
)
def test_staging_never_silently_drops_or_follows_material(tmp_path, private, change):
    target = tmp_path / "copy"
    src = private / "transfer/archive"
    db = src / "database.dump"
    kept = tmp_path / "keep"
    kept.write_bytes(b"do not copy")
    if change in ("symlink", "hardlink", "fifo", "missing"):
        db.unlink()
        if change == "symlink":
            db.symlink_to(kept)
        if change == "hardlink":
            db.hardlink_to(kept)
        if change == "fifo":
            os.mkfifo(db)
    if change == "directory_link":
        (src / "files").rename(tmp_path / "outside")
        (src / "files").symlink_to(tmp_path / "outside", target_is_directory=True)
    if change == "extra":
        (src / "extra").touch()
    if change == "unknown":
        (src / "files/objects/unfinished.tmp").touch()
    if change == "nested":
        target = private / "one"
    if change == "public":
        private.chmod(0o755)
    with pytest.raises(ReleaseError):
        restore.stage_backup(private, target)
    assert kept.read_bytes() == b"do not copy"
    assert not (target / "transfer/archive/database.dump").exists()
