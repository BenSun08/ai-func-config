"""Synthetic prior schema upgrades and recovery from interrupted verified copies."""

from contextlib import closing
from shutil import copytree

import pytest

from busconfig.desktop import review
from busconfig.desktop.backup import verify
from busconfig.desktop.boundary import Fault
from busconfig.desktop.schema import VERSION, verify_schema
from busconfig.desktop.storage import digest, writer
from busconfig.desktop.store import ignore, project_connection
from tests.desktop.expected import COMPLETE
from tests.desktop.helpers import Client
from tests.desktop.pipe_host import Pipe
from tests.desktop.prior import PRIOR, evidence, prior
from tests.desktop.test_exports import opened


def request(c, folder):
    return dict(key="upgrade", project=PRIOR, destination=c.pick(folder, "backup"))


def test_verified_upgrade_keeps_the_prior_order_and_replays_in_a_fresh_slot(confirmed, tmp_path):
    c = confirmed
    original = c.state
    history = c.rows("events")
    inputs = c.rows("inputs")
    revisions = c.rows("revisions")
    old = prior(c.home, c.app.store.folder)
    before = evidence(old)
    with pytest.raises(Fault, match="UPGRADE_REQUIRED"):
        c.send("project.open", project=PRIOR)
    assert c.state == original
    assert any(row.get("upgrade") for row in c.rows("projects"))
    req = request(c, tmp_path)
    result = c.send("project.upgrade", **req)
    assert result == c.send("project.upgrade", **req)
    assert result["project"] not in {PRIOR, original["project"]}
    assert result["restored"] == result["backup"]["manifest"]
    snapshot = tmp_path / result["backup"]["folder"]
    assert verify(snapshot)["schema"] == 1
    assert c.reopen()["confirmed"] == original["confirmed"]
    assert c.rows("events")[1:] == history
    assert c.rows("inputs") == inputs and c.rows("revisions") == revisions
    assert review.current(c.app.store)[-1] == original["confirmed"]
    assert c.app.store.db.execute("PRAGMA user_version").fetchone()[0] == VERSION
    assert c.selections() == COMPLETE
    assert evidence(old) == before
    with closing(project_connection(old / "project.sqlite", readonly=True)) as db:
        verify_schema(db, 1)
    # A prior unmodified backup remains a second valid way to recover.
    restored = c.send("project.restore", key="restore", handle=c.pick(snapshot, "restore"))
    assert restored["confirmed"] == original["confirmed"]
    assert review.current(c.app.store)[-1] == original["confirmed"]
    assert c.send("project.open", project=original["project"])["confirmed"] == original["confirmed"]


@pytest.mark.parametrize(
    "point",
    [
        "backup_database",
        "before_backup_publish",
        "after_backup_publish",
        "restore_verified",
        "migration",
        "install_verified",
        "project_published",
    ],
)
def test_interrupted_upgrade_can_retry_without_changing_prior_bytes(tmp_path, point):
    c = Client(tmp_path)
    current = c.create()
    folder = prior(c.home)
    before = evidence(folder)
    req = request(c, tmp_path)

    def fail(where):
        if where == point:
            raise OSError("synthetic fault")

    c.app.inject = fail
    try:
        with pytest.raises(Fault, match="STORAGE_ERROR"):
            c.send("project.upgrade", **req)
        assert c.state == current and evidence(folder) == before
        c.app.inject = ignore
        result = c.send("project.upgrade", **req)
        assert result["project"] != PRIOR and len(c.rows("projects")) == 3
        assert len(c.rows("events")) == 1
        assert len(list(tmp_path.glob("backup-*"))) == 1
        assert verify(tmp_path / result["backup"]["folder"])["schema"] == 1
        assert evidence(folder) == before
    finally:
        c.close()


def test_locks_newer_schema_sidecars_and_changed_backup_do_not_switch_projects(tmp_path):
    c = Client(tmp_path)
    current = c.create()
    prior_slot = prior(c.home)
    req = request(c, tmp_path)
    try:
        with writer(prior_slot), pytest.raises(Fault, match="PROJECT_BUSY"):
            c.send("project.upgrade", **req)
        with pytest.raises(Fault, match="INVALID_DESTINATION"):
            c.send(
                "project.upgrade", key="bad", project=PRIOR, destination=c.pick(c.home, "backup")
            )
        journal = prior_slot / "project.sqlite-journal"
        journal.write_bytes(b"incomplete")
        with pytest.raises(Fault, match="RECOVER_WITH_PRIOR_VERSION"):
            c.send("project.upgrade", **req)
        journal.rename(tmp_path / "quarantined")

        def damage(point):
            if point == "after_backup_publish":
                (next(tmp_path.glob("backup-*")) / "manifest.json").write_text("{}")

        c.app.inject = damage
        with pytest.raises(Fault, match="INVALID_BACKUP"):
            c.send("project.upgrade", **req)
        c.app.inject = ignore
        with closing(project_connection(prior_slot / "project.sqlite")) as db:
            db.execute(f"PRAGMA user_version={VERSION + 1}")
        with pytest.raises(Fault, match="NEWER_SCHEMA"):
            c.send("project.upgrade", **req)
        assert c.state == current and len(c.rows("projects")) == 2
    finally:
        c.close()


def test_existing_pair_survives_a_verified_restore_and_reopened_order(confirmed, tmp_path):
    c = confirmed
    title = "恢复核验 · 展车"
    result = c.mutate("export.pair", destination=c.pick(tmp_path, "destination"), title=title)
    keys = [r["choice"] for r in c.rows("library", target="published")]
    before = c.rows("exports"), c.rows("confirmations"), c.rows("revisions")
    path = c.backup(tmp_path)
    original = c.state
    broken = copytree(path, tmp_path / "损坏副本")
    (broken / "project.sqlite").write_bytes(b"damaged")
    with pytest.raises(Fault, match="INVALID_BACKUP"):
        c.send("project.restore", key="bad", handle=c.pick(broken, "restore"))
    assert c.state == original
    c.send("project.restore", key="valid", handle=c.pick(path, "restore"))
    c.reopen()
    assert before == (c.rows("exports"), c.rows("confirmations"), c.rows("revisions"))
    assert review.current(c.app.store)[-1] == original["confirmed"]
    opened(tmp_path, result, title, keys, c.selections())


def test_requires_quiescent_legacy_source_and_never_copies_the_active_schema(confirmed, tmp_path):
    c = confirmed
    live = c.state
    source = c.app.store.folder
    c.close()
    with pytest.raises(Fault, match="CURRENT_SCHEMA"):
        c.send(
            "project.upgrade",
            key="unchanged",
            project=live["project"],
            destination=c.pick(tmp_path, "backup"),
        )
    folder = prior(c.home, source)
    with closing(project_connection(folder / "project.sqlite")) as db:
        db.execute("UPDATE runs SET status='running'")
    before = evidence(folder)
    with pytest.raises(Fault, match="RECOVER_WITH_PRIOR_VERSION"):
        c.send("project.upgrade", **request(c, tmp_path))
    assert before == evidence(folder) and not list(tmp_path.glob("backup-*"))
    assert c.send("project.open", project=live["project"]) == live


@pytest.mark.parametrize(
    "point",
    ["backup_database", "before_backup_publish", "migration", "before_commit", "install_verified"],
)
def test_worker_exit_reclaims_only_the_registered_copy_on_reauthorized_upgrade(tmp_path, point):
    with Pipe(tmp_path) as c:
        old = prior(c.home)
        before = evidence(old)
        c.start(("project.upgrade", point))
        with pytest.raises(Fault, match="DISCONNECTED"):
            c.send("project.upgrade", **request(c, tmp_path))
        assert c.child.wait(timeout=10) == 86
        c.start()
        staged = [*tmp_path.glob(".staging-*"), *c.home.glob(".install-*")]
        assert len(staged) == 1 and (staged[0] / "project.sqlite").is_file()
        published = {p: evidence(p) for p in tmp_path.glob("backup-*")}
        assert not c.rows("projects", target="upgrade")
        with writer(old), pytest.raises(Fault, match="PROJECT_BUSY"):
            c.send("project.upgrade", **request(c, tmp_path))
        assert staged[0].exists()
        foreign = staged[0].with_name(staged[0].name + "-other")
        foreign.mkdir()
        (foreign / "project.sqlite").write_bytes(b"unrelated")
        result = c.send(
            "project.upgrade", key="retry", project=PRIOR, destination=c.pick(tmp_path, "backup")
        )
        assert {row["project"] for row in c.rows("projects")} == {PRIOR, result["project"]}
        assert (foreign / "project.sqlite").read_bytes() == b"unrelated"
        assert evidence(old) == before
        assert all(evidence(p) == saved for p, saved in published.items())
        assert not staged[0].exists() and not list(c.home.glob(".copy-*"))
        assert verify(tmp_path / result["backup"]["folder"])["schema"] == 1
        c.close()
        opened_slot = c.home / result["project"]
        with closing(project_connection(opened_slot / "project.sqlite", readonly=True)) as db:
            assert db.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
            verify_schema(db, VERSION)


def test_backup_object_interruption_requires_the_same_destination_and_source(confirmed, tmp_path):
    c = confirmed
    project = c.state["project"]
    c.close()
    output = tmp_path / "副本"
    output.mkdir()
    worker = Pipe(tmp_path)
    worker.home = c.home
    with worker:
        worker.start(("project.backup", "backup_object"))
        worker.send("project.open", project=project)
        with pytest.raises(Fault, match="DISCONNECTED"):
            worker.backup(output)
        assert worker.child.wait(timeout=10) == 86
        worker.start()
        worker.send("project.open", project=project)
        (staged,) = output.glob(".staging-*")
        before = evidence(staged)
        assert len(before) == 2
        worker.backup(tmp_path)
        assert evidence(staged) == before
        snapshot = worker.backup(output)
        assert not staged.exists() and not list(worker.home.glob(".copy-*"))
        assert verify(snapshot)["objects"]


@pytest.mark.parametrize("damage", ["extra", "changed", "replaced", "receipt", "link", "install"])
def test_unrecognized_staging_is_retained_in_full(tmp_path, damage):
    c = Client(tmp_path)
    old = prior(c.home)
    before = evidence(old)
    install = damage == "install"
    point = "install_verified" if install else "before_backup_publish"

    def tamper(where):
        if where != point:
            return
        (stage,) = c.home.glob(".install-*") if install else tmp_path.glob(".staging-*")
        file = stage / "project.sqlite"
        if damage == "extra":
            (stage / "writer.lock").touch()
        elif damage == "changed":
            file.write_bytes(b"other")
        elif damage == "replaced":
            (stage / "objects").rename(tmp_path / "displaced")
            (stage / "objects").mkdir()
        elif damage == "receipt":
            (record,) = c.home.glob(".copy-*")
            record.write_bytes(b'{"scope":0}')
        elif damage == "install":
            (stage / "foreign.txt").write_bytes(b"other")
        else:
            (tmp_path / "linked").hardlink_to(file)

    c.app.inject = tamper
    try:
        with pytest.raises(Fault, match="STAGING_MISMATCH"):
            c.send("project.upgrade", **request(c, tmp_path))
        (stage,) = c.home.glob(".install-*") if install else tmp_path.glob(".staging-*")
        remaining = evidence(stage)
        assert (stage / "project.sqlite").is_file() and (stage / "objects").is_dir()
        assert len(c.rows("projects")) == 1
        if not install:
            assert not list(tmp_path.glob("backup-*"))
        c.app.inject = ignore
        with pytest.raises(Fault, match="STAGING_MISMATCH"):
            c.send("project.upgrade", **request(c, tmp_path))
        assert evidence(stage) == remaining and evidence(old) == before
        if damage == "extra":
            assert (stage / "writer.lock").is_file()
    finally:
        c.close()


@pytest.mark.parametrize("point", ["restore_verified", "migration", "install_verified"])
def test_restore_reclaims_only_its_own_copy_and_never_locks_the_backup(tmp_path, point):
    with Pipe(tmp_path) as c:
        if point == "migration":
            prior(c.home)
            upgraded = c.send("project.upgrade", **request(c, tmp_path))
            backup = tmp_path / upgraded["backup"]["folder"]
        else:
            c.create()
            backup = c.backup(tmp_path)
        projects = c.rows("projects")
        before = evidence(backup)
        c.start(("project.restore", point))
        with pytest.raises(Fault, match="DISCONNECTED"):
            c.send("project.restore", key="restore", handle=c.pick(backup, "restore"))
        assert c.child.wait(timeout=10) == 86
        c.start()
        (stage,) = c.home.glob(".install-*")
        with writer(c.home), pytest.raises(Fault, match="PROJECT_BUSY"):
            c.send("project.restore", key="busy", handle=c.pick(backup, "restore"))
        assert stage.exists()
        result = c.send("project.restore", key="retry", handle=c.pick(backup, "restore"))
        assert result["restored"] == digest((backup / "manifest.json").read_bytes())
        assert not stage.exists() and not list(c.home.glob(".copy-*"))
        assert not (backup / "writer.lock").exists() and evidence(backup) == before
        assert len(c.rows("projects")) == len(projects) + 1
