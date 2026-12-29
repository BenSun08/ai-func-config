import errno
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from busconfig.desktop.backup import verify
from busconfig.desktop.boundary import Fault
from busconfig.desktop.commands import Start
from busconfig.desktop.schema import VERSION, migrate, transaction
from busconfig.desktop.storage import digest, local, read_file
from busconfig.desktop.store import ignore
from tests.desktop.helpers import Client


@pytest.fixture
def client(tmp_path):
    app = Client(tmp_path)
    app.create()
    try:
        yield app
    finally:
        app.close()


def test_create_switch_expiry_and_writer(client, tmp_path):
    state = client.state
    assert client.create() == state
    with pytest.raises(Fault, match="COMMAND_CONFLICT"):
        client.create(name="Other")
    second = Client(tmp_path)
    with pytest.raises(Fault, match="PROJECT_BUSY"):
        second.send("project.open", project=state["project"])
    assert len(second.rows("projects")) == 1
    handle = client.pick(tmp_path, "backup")
    with pytest.raises(Fault, match="UNKNOWN_PROJECT"):
        client.send("project.open", project="other")
    assert client.state == state
    assert client.grants.resolve(handle, "backup") == tmp_path
    assert client.create(key="other")["project"] != state["project"]
    assert len(client.rows("projects", limit=1)) == 2
    with pytest.raises(Fault, match="INVALID_GRANT"):
        client.grants.resolve(handle, "backup")
    assert second.send("project.open", project=state["project"]) == state
    second.close()


def test_replay_cas_journal_and_deadline(client):
    store = client.app.store
    command = Start(op="run.start", **client.expected())
    stale = Start(op="run.start", **client.expected())

    def change():
        store.db.execute("UPDATE project SET generation=1")
        return {"ok": True}

    def expire():
        if store.state()["generation"] == 1:
            raise Fault("DEADLINE")

    with pytest.raises(Fault, match="DEADLINE"):
        store.apply(command, expire, change)
    assert store.state()["generation"] == 0
    assert store.command_status(command.key)["stage"] == "prepared"
    assert store.apply(command, ignore, change)["ok"]
    with pytest.raises(Fault, match="STALE_STATE"):
        store.apply(stale, ignore, change)
    with pytest.raises(Fault, match="COMMAND_CONFLICT"):
        store.apply(command.model_copy(update={"max_nodes": 1}), ignore, change)
    assert client.reopen()["generation"] == 1
    assert client.app.store.apply(command, ignore, pytest.fail) == {"ok": True}
    assert client.rows("command", target=command.key)[0]["stage"] == "committed"
    assert client.rows("command", target="never")[0] == {"stage": "unknown"}
    assert [r["op"] for r in client.rows("events")] == ["run.start", "project.create"]


def install_selection(store):
    db = store.db
    library = store.save({"release": 1})
    db.execute("INSERT INTO drafts VALUES(?,'library',?,NULL,NULL)", (library, library))
    db.execute("INSERT INTO releases VALUES(?,'A',1)", (library,))
    for idx, choice in enumerate(["A", "B"]):
        db.execute("INSERT INTO catalog VALUES(?,'F',?,?)", (library, choice, idx))
    db.execute("INSERT INTO generations VALUES(1,?,NULL,?,?)", (library, library, library))
    db.execute("INSERT INTO runs VALUES('run',1,?,?,'complete','done')", (library, library))
    db.execute(
        "INSERT INTO revisions VALUES('r','run',?,NULL,?,?,NULL)", (library, library, library)
    )
    db.execute("INSERT INTO selections VALUES('r',?,'F','A')", (library,))
    db.execute("UPDATE project SET generation=1, revision='r', library=?,run='run'", (library,))
    return library


def test_sql_membership_and_one_choice_even_for_two_instances(client):
    store = client.app.store
    with transaction(store.db):
        release = install_selection(store)
        for function, choice, lib in [("F", "B", release), ("G", "A", release), ("G", "A", "bad")]:
            with pytest.raises(sqlite3.IntegrityError):
                store.db.execute(
                    "INSERT INTO selections VALUES('r',?,?,?)", (lib, function, choice)
                )
        with pytest.raises(sqlite3.IntegrityError):
            store.db.execute(
                "INSERT INTO revisions VALUES('extra','run',?,NULL,?,?,NULL)",
                (release, release, release),
            )
    assert client.reopen()["revision"] == "r"


def test_missing_or_corrupt_content_cannot_be_bound(client, tmp_path):
    store = client.app.store
    with transaction(store.db):
        key = store.put(b"example")
        assert key == store.put(b"example")
    (store.objects / ".pending-01").write_bytes(b"incomplete")
    client.reopen()
    file = store.objects / key[7:]
    file.write_bytes(b"example".upper())
    with pytest.raises(Fault, match="OBJECT_MISMATCH"):
        client.app.store.get(key)
    slot = client.state["project"]
    client.close()
    with pytest.raises(Fault, match="OBJECT_MISMATCH"):
        client.send("project.open", project=slot)
    file.rename(tmp_path / "damaged")
    with pytest.raises(Fault, match="MISSING_FILE"):
        client.send("project.open", project=slot)


def test_disk_full_and_staging_recovery(client):
    store = client.app.store
    command = Start(op="run.start", **client.expected())

    def interrupt(point):
        if point == "before_publish":
            raise OSError(errno.ENOSPC, "full")

    store.inject = interrupt
    with pytest.raises(OSError):
        store.apply(command, ignore, lambda: {"object": store.put(b"record")})
    assert not list(store.objects.iterdir())
    assert store.db.execute("SELECT COUNT(*) FROM objects").fetchone()[0] == 0
    client.reopen()
    store = client.app.store
    assert store.apply(command, ignore, lambda: {"object": store.put(b"record")})
    assert len(client.rows("events")) == 2


@pytest.mark.parametrize(
    "stop",
    ["prepared", "before_publish", "after_publish", "before_commit", "after_commit"],
)
def test_abrupt_process_loss_and_retry(client, stop):
    slot = client.state["project"]
    folder = client.app.store.folder
    client.close()
    script = """
import os, sys
from pathlib import Path
from busconfig.desktop.commands import Start
from busconfig.desktop.store import Store, ignore

def inject(where):
    if where==sys.argv[2]:
        os._exit(17)
store=Store(Path(sys.argv[1]),inject=inject)
cmd=Start(op="run.start",project=store.slot,generation=0,revision=None,key="once")
def record():
    key=store.put(b"unique")
    store.db.execute("UPDATE project SET generation=1")
    return {"object":key}
store.apply(cmd,ignore,record)
"""
    run = subprocess.run([sys.executable, "-I", "-c", script, str(folder), stop], timeout=20)
    assert run.returncode == 17
    committed = int(stop == "after_commit")
    assert client.send("project.open", project=slot)["generation"] == committed
    assert len(client.rows("events")) == committed + 1
    store = client.app.store
    cmd = Start(op="run.start", project=slot, generation=0, revision=None, key="once")

    def repeat():
        store.db.execute("UPDATE project SET generation=1")
        return {"object": store.put(b"unique")}

    assert store.apply(cmd, ignore, repeat) == {"object": digest(b"unique")}
    assert client.reopen()["generation"] == 1
    assert len(client.rows("events")) == 2
    assert client.app.store.get(digest(b"unique")) == b"unique"


def test_unknown_schema_and_interrupted_upgrade(tmp_path):
    db = sqlite3.connect(tmp_path / "project.sqlite", isolation_level=None)
    try:
        migrate(db, ignore, creating=True, target=1)

        def fail(point):
            assert point == "migration"
            raise OSError("disk full")

        with pytest.raises(OSError):
            migrate(db, fail)
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        assert not db.execute("SELECT * FROM sqlite_schema WHERE name='exports'").fetchone()
        migrate(db, ignore)
        assert db.execute("PRAGMA user_version").fetchone()[0] == VERSION
        db.execute("PRAGMA user_version=999")
        with pytest.raises(Fault, match="NEWER_SCHEMA"):
            migrate(db, ignore)
        assert db.execute("PRAGMA user_version").fetchone()[0] == 999
    finally:
        db.close()


@pytest.mark.parametrize("when", ["before_dispatch", "after_dispatch", "complete"])
def test_ambiguous_dispatch_is_never_repeated(client, when):
    store = client.app.store
    calls = []

    def send():
        calls.append(True)
        return {"ok": True}

    def fail(point):
        if point == when:
            raise RuntimeError("shutdown")

    store.inject = fail
    if when != "complete":
        with pytest.raises(RuntimeError):
            store.dispatch("try", {"v": 1}, send)
    else:
        assert store.dispatch("try", {"v": 1}, send)["ok"]
    client.reopen()
    store = client.app.store
    if when != "complete":
        with pytest.raises(Fault, match="DISPATCH_UNCERTAIN"):
            store.dispatch("try", {"v": 1}, send)
    else:
        assert store.dispatch("try", {"v": 1}, send)["ok"]
    with pytest.raises(Fault, match="DISPATCH_CONFLICT"):
        store.dispatch("try", {"v": 2}, send)
    assert len(calls) == (when != "before_dispatch")


def test_schema_only_selection_cannot_masquerade_as_a_replayable_revision(client, tmp_path):
    with transaction(client.app.store.db):
        key = install_selection(client.app.store)
    original = client.state
    path = client.backup(tmp_path)
    assert verify(path)["objects"].keys() == {key}
    with pytest.raises(Fault, match="INVALID_BACKUP"):
        client.send("project.restore", key="invalid", handle=client.pick(path, "restore"))
    assert original == client.state and len(client.rows("projects")) == 1


def test_backup_restore_verifies_copy_and_preserves_live_project(bound, tmp_path):
    client = bound
    root = client.run()
    original = client.state
    assert original["revision"] == root["revision"] and not original["confirmed"]
    key = original["library"]
    content = client.app.store.get(key)
    selections = client.selections()
    path = client.backup(tmp_path)
    assert key in verify(path)["objects"]
    restore = {"key": "copy", "handle": client.pick(path, "restore")}
    saved = client.send("project.restore", **restore)
    assert client.send("project.restore", **restore) == saved
    assert saved["project"] != original["project"]
    assert client.state == original | {"project": saved["project"]}
    assert client.app.store.get(key) == content
    assert client.selections() == selections
    assert client.send("project.open", project=original["project"]) == original
    (path / "objects" / key[7:]).write_bytes(b"tampered")
    with pytest.raises(Fault, match="OBJECT_MISMATCH"):
        client.send("project.restore", key="bad", handle=client.pick(path, "restore"))
    assert client.state == original and len(client.rows("projects")) == 2


def test_paths_and_limits(tmp_path):
    with pytest.raises(Fault, match="INVALID_PATH"):
        local(tmp_path / ".." / "other")
    path = tmp_path / "document"
    path.write_bytes(b"long")
    with pytest.raises(Fault, match="FILE_LIMIT"):
        read_file(path, 1)
    if os.name == "nt":
        for name in (r"\\server\share\work", r"C:\data:stream", r"C:\COM1"):
            with pytest.raises(Fault, match="INVALID_PATH"):
                local(Path(name))
    else:
        link = tmp_path / "link"
        link.symlink_to(tmp_path)
        with pytest.raises(Fault, match="UNSAFE_PATH"):
            read_file(link / "document")


def test_reopen_checks_journal_and_schema(client):
    slot = client.state["project"]
    store = client.app.store
    store.db.execute("UPDATE commands SET result='{}'")
    client.close()
    with pytest.raises(Fault, match="INVALID_JOURNAL"):
        client.send("project.open", project=slot)
    with sqlite3.connect(store.folder / "project.sqlite") as db:
        db.execute("CREATE TABLE unexpected(name TEXT)")
    db.close()
    with pytest.raises(Fault, match="INVALID_SCHEMA"):
        client.send("project.open", project=slot)


def test_command_in_wrong_project_cannot_return_original_result(client, tmp_path):
    params = client.expected(handle=client.pick(tmp_path, "backup"))
    receipt = client.send("project.backup", **params)
    folder = client.backup(tmp_path)
    assert client.send("project.backup", **params) == receipt
    client.send("project.restore", key="copy", handle=client.pick(folder, "restore"))
    with pytest.raises(Fault, match="WRONG_PROJECT"):
        client.send("project.backup", **params)


def test_lost_creation_response_does_not_leave_second_project(tmp_path):
    client = Client(tmp_path)

    def crash(point):
        if point == "project_published":
            raise OSError

    client.app.inject = crash
    with pytest.raises(Fault, match="STORAGE_ERROR"):
        client.create()
    client.close()
    second = Client(tmp_path)
    assert second.create() == second.state
    assert len(second.rows("projects")) == len(second.rows("events")) == 1
    second.close()
