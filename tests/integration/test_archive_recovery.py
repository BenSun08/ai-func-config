"""Validate archives before any import. Linux acceptance also runs the real utilities."""

import hashlib
import json

import pytest

from busconfig.domain.serialization import canonical_json
from busconfig.workflow.files import BlobStore
from tests.unit.test_recovery_commands import directive


def archive(db, tmp_path, monkeypatch):
    from busconfig.operations import pgarchive, recovery

    store = BlobStore(tmp_path / "active")
    key = store.put(b"unattached input")
    result = tmp_path / "output"
    control = directive("backup")
    monkeypatch.setattr(pgarchive, "dump", lambda snapshot, f: f.write(b"opaque test dump"))
    monkeypatch.setattr(pgarchive, "schema_hash", lambda snapshot: "1" * 64)
    receipt = recovery.backup(db, store.root, result, control)
    expected = hashlib.sha256((result / "manifest.json").read_bytes()).hexdigest()
    assert receipt["manifest_sha256"] == expected
    assert receipt["objects"] == 1 and receipt["referenced_objects"] == 0
    target = directive("restore") | dict(instance="0" * 32, manifest_sha256=expected)
    return result, key, target


def test_archive_identity_and_refusal_to_reuse_output_path(db, tmp_path, monkeypatch):
    from busconfig.operations import recovery

    result, key, target = archive(db, tmp_path, monkeypatch)
    content = (result / "manifest.json").read_bytes()
    body = json.loads(content)
    assert body["objects"] == {key: len(b"unattached input")}
    assert body["release"] == target["release"] and body["instance"] != target["instance"]
    assert body["storage"]["tables"]["schema_migration"]["rows"] == len(body["schema"]) == 6
    assert body["inventory"]["referenced_objects"] == []
    assert recovery.verify(result, target) == body
    with pytest.raises(FileExistsError):
        recovery.backup(db, tmp_path / "active", result, directive("backup"))
    assert (result / "manifest.json").read_bytes() == content


@pytest.mark.parametrize(
    "damage",
    [
        "wrong_pin",
        "same_instance",
        "wrong_commit",
        "wrong_image",
        "wrong_inputs",
        "different_schema",
        "removed",
        "changed",
        "extra",
        "dump",
        "unexpected",
        "manifest",
        "linked_dump",
        "redirect",
    ],
)
def test_restore_refuses_damage_before_import(db, tmp_path, monkeypatch, damage):
    from busconfig.operations import pgarchive, recovery

    result, key, target = archive(db, tmp_path, monkeypatch)
    obj = result / "files" / "objects" / key[7:]
    manifest = result / "manifest.json"
    dump = result / "database.dump"
    if damage == "wrong_pin":
        target["manifest_sha256"] = "9" * 64
    if damage == "same_instance":
        target["instance"] = directive("backup")["instance"]
    if damage == "wrong_commit":
        target["release"]["commit"] = "7" * 40
    if damage == "wrong_image":
        target["release"]["image"] = "sha256:" + "7" * 64
    if damage == "wrong_inputs":
        target["release"]["inputs"] = "7" * 64
    if damage == "different_schema":
        body = json.loads(manifest.read_bytes())
        body["schema"].pop(next(iter(body["schema"])))
        manifest.write_bytes(canonical_json(body))
        target["manifest_sha256"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
    if damage == "removed":
        obj.unlink()
    if damage == "changed":
        obj.write_bytes(b"x" * obj.stat().st_size)
    if damage == "extra":
        BlobStore(result / "files").put(b"unknown")
    if damage == "dump":
        dump.write_bytes(b"X" * dump.stat().st_size)
    if damage == "unexpected":
        (result / "extra").mkdir()
    if damage == "manifest":
        manifest.write_bytes(manifest.read_bytes() + b" ")
    if damage == "linked_dump":
        (tmp_path / "extra").hardlink_to(dump)
    if damage == "redirect":
        obj.rename(tmp_path / "real")
        obj.symlink_to(tmp_path / "real")

    def never(*args, **kwargs):
        pytest.fail("Archive damage must be detected before any database access")

    monkeypatch.setattr(pgarchive, "restore", never)
    monkeypatch.setattr(type(db), "connect", never)
    dest = tmp_path / "target"
    dest.mkdir()
    with pytest.raises(ValueError):
        recovery.restore(db, dest, result, target)
    assert not list(dest.iterdir())


def test_no_manifest_after_dump_interruption(db, tmp_path, monkeypatch):
    from busconfig.operations import pgarchive, recovery

    def interrupt(snapshot, f):
        f.write(b"partial data")
        raise OSError("full")

    monkeypatch.setattr(pgarchive, "dump", interrupt)
    monkeypatch.setattr(pgarchive, "schema_hash", lambda snapshot: "1" * 64)
    source = BlobStore(tmp_path / "source")
    output = tmp_path / "output"
    with pytest.raises(OSError):
        recovery.backup(db, source.root, output, directive("backup"))
    assert not (output / "manifest.json").exists()
    assert list(source.directory.iterdir()) == []
    with db.connect() as c:
        c.execute("LOCK TABLE change_event IN ROW EXCLUSIVE MODE NOWAIT")


def test_detached_object_arriving_mid_capture_prevents_a_receipt(db, tmp_path, monkeypatch):
    from busconfig.operations import pgarchive, recovery

    source = BlobStore(tmp_path / "source")

    def concurrent(snapshot, f):
        source.put(b"late checkpoint")
        f.write(b"complete dump")

    monkeypatch.setattr(pgarchive, "dump", concurrent)
    monkeypatch.setattr(pgarchive, "schema_hash", lambda snapshot: "1" * 64)
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="^SOURCE_CHANGED$"):
        recovery.backup(db, source.root, output, directive("backup"))
    assert not (output / "manifest.json").exists()
