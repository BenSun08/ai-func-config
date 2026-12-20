"""Stop admission first. Refuse partial, ambiguous and in-place recovery."""

from types import SimpleNamespace

import pytest

from scripts.release_files import ReleaseError, write_json
from scripts.release_host import Target

IMAGE = "sha256:" + "a" * 64
PIN = "b" * 64


def test_drain_stops_admission_before_polling_both_queues(monkeypatch):
    from scripts import backup

    sequence = []
    readings = iter([(1, 0, 0, 1), (0, 0, 1, 0), (0, 0, 0, 0)])

    def poll(engine, t):
        sequence.append("sample")
        wq, wr, eq, er = next(readings)
        return dict(
            workflow=dict(queued=wq, running=wr),
            exports=dict(queued=eq, running=er),
            model=dict(mode="http"),
        )

    monkeypatch.setattr(backup, "monitor", poll)
    monkeypatch.setattr(backup, "stop_service", lambda e, t, n: sequence.append(n))
    monkeypatch.setattr(backup.time, "sleep", lambda s: None)
    result = backup.drain(None, None)
    assert sequence == ["api", "sample", "sample", "sample", "worker"]
    assert result["samples"] == 3 and result["mode"] == "http"


def test_drain_has_a_bound_and_never_takes_an_incomplete_snapshot(monkeypatch):
    from scripts import backup

    stopped = []
    busy = dict(queued=0, running=1)
    monkeypatch.setattr(
        backup, "monitor", lambda *a: dict(workflow=busy, exports=busy, model=dict(mode="disabled"))
    )
    monkeypatch.setattr(backup, "stop_service", lambda e, t, n: stopped.append(n))
    with pytest.raises(ReleaseError, match="drain"):
        backup.drain(None, None, seconds=0)
    assert stopped == ["api"]


@pytest.mark.parametrize(
    "damage",
    [
        "active",
        "already_ready",
        "prior_import",
        "invalid_pin",
        "missing",
        "inside",
        "wrong_file",
        "alias",
    ],
)
def test_invalid_recovery_never_starts_an_import(tmp_path, damage):
    from scripts.restore import preflight

    root = tmp_path.resolve()
    state = Target.create(
        root / "empty", IMAGE, 18813, "active" if damage == "active" else "recovery"
    )
    folder = (state.root if damage == "inside" else root) / "archive"
    folder.mkdir(mode=0o700)
    transfer = folder / "transfer"
    transfer.mkdir()
    archive = transfer / "archive"
    archive.mkdir()
    doc = archive / "manifest.json"
    content = b"trusted synthetic data"
    doc.write_bytes(content)
    from scripts.release_files import digest

    expected = digest(content)
    if damage == "alias":
        doc.rename(root / "real")
        doc.symlink_to(root / "real")
    if damage == "already_ready":
        write_json(state.root / "ready.json", {})
    if damage == "prior_import":
        write_json(state.root / "restored.json", {})
    if damage == "invalid_pin":
        expected = "not-a-digest"
    if damage == "missing":
        doc.unlink()
    if damage == "wrong_file":
        doc.write_bytes(content + b" ")
    before = list(state.root.iterdir())
    with pytest.raises(ReleaseError):
        preflight(state, folder, expected)
    assert list(state.root.iterdir()) == before


def test_backup_aborts_before_stopping_services_when_output_exists(tmp_path, monkeypatch):
    from scripts import backup

    state = Target.create(tmp_path.resolve() / "active", IMAGE, 18811, "active")
    output = state.root.parent / "other"
    output.mkdir()
    (output / "keep").write_text("existing")

    def forbidden(*a):
        pytest.fail("No service may be changed")

    monkeypatch.setattr(backup, "drain", forbidden)
    with pytest.raises((ReleaseError, FileExistsError)):
        backup.capture(None, state, {}, output)
    assert (output / "keep").read_text() == "existing"


def test_failed_capture_never_resumes_or_creates_receipt(tmp_path, monkeypatch):
    from scripts import backup
    from scripts.release import identity

    state = Target.create(tmp_path.resolve() / "active", IMAGE, 18811, "active")
    write_json(state.root / "ready.json", identity(state))
    output = state.root.parent / "backup"

    def broken(*args, **kwargs):
        raise ReleaseError("failed")

    monkeypatch.setattr(backup, "up", lambda *a, **kw: pytest.fail("must stay stopped"))
    monkeypatch.setattr(backup, "drain", lambda *a, **kw: {"mode": "disabled"})
    monkeypatch.setattr(backup, "health", lambda *a: None)
    monkeypatch.setattr(backup, "transfer", broken)
    with pytest.raises(ReleaseError, match="failed"):
        backup.capture(None, state, {"toolchain": {"database": {"image": IMAGE}}}, output)
    assert not (output / "receipt.json").exists()


def test_declined_restore_stays_quarantined(tmp_path, monkeypatch):
    from scripts import restore
    from scripts.release_files import digest

    parent = tmp_path.resolve()
    state = Target.create(parent / "restore", IMAGE, 18813, "recovery")
    folder = parent / "archive"
    folder.mkdir(mode=0o700)
    path = folder / "transfer" / "archive"
    path.mkdir(parents=True)
    (path / "manifest.json").write_bytes(b"x")

    def refusal(*args, **kwargs):
        raise ReleaseError("TARGET_NOT_EMPTY")

    monkeypatch.setattr(restore, "transfer", refusal)
    monkeypatch.setattr(restore, "up", lambda *a, **kw: pytest.fail("cannot start restore"))
    with pytest.raises(ReleaseError, match="TARGET_NOT_EMPTY"):
        restore.recover(None, state, {}, folder, digest(b"x"))
    assert not (state.root / "ready.json").exists() and not (state.root / "restored.json").exists()


def test_docker_relay_does_not_repeat_untrusted_diagnostic_lines(monkeypatch):
    from scripts.release_engine import Docker

    p = SimpleNamespace(returncode=3, stdout=b"secret", stderr=b"private\nTARGET_NOT_EMPTY\ntrace")
    monkeypatch.setattr("scripts.release_engine.subprocess.run", lambda *a, **kw: p)
    with pytest.raises(ReleaseError, match="^Maintenance: TARGET_NOT_EMPTY$"):
        Docker().run("compose", step="Maintenance", diagnostics=("TARGET_NOT_EMPTY",))
    p.stderr = b"secret TARGET_NOT_EMPTY"
    with pytest.raises(ReleaseError, match="^Maintenance failed on the local engine$"):
        Docker().run("compose", step="Maintenance", diagnostics=("TARGET_NOT_EMPTY",))
