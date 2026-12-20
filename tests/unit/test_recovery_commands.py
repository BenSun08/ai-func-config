"""The maintenance commands cannot use a development URL or disclose private inputs."""

import json
import os
from pathlib import Path

import pytest

from busconfig.cli import main
from tests.unit.test_release_settings import release


@pytest.mark.parametrize("command", ["backup", "restore"])
def test_maintenance_refuses_development(command, monkeypatch, tmp_path, capsys):
    for key in os.environ.copy():
        if key.startswith("BUSCONFIG_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("BUSCONFIG_DATABASE_URL", "postgresql://operator:ignored@localhost/other")
    path = tmp_path / "archive"
    control = tmp_path / "target.env"
    command_line = (
        ["backup", "--output", str(path)]
        if command == "backup"
        else ["restore", "--input", str(path), "--target-env", str(control)]
    )
    assert main(command_line) == 2
    log = capsys.readouterr()
    assert not log.out and log.err == "RELEASE_MAINTENANCE_REQUIRED\n"
    assert not path.exists() and not control.exists()


def test_command_returns_setting_error_on_invalid_profile(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("BUSCONFIG_ENV", "production")
    monkeypatch.setenv("BUSCONFIG_IMAGE", "invalid-private-value")
    assert main(["backup", "--output", str(tmp_path / "archive")]) == 2
    log = capsys.readouterr()
    assert not log.out and log.err == "RELEASE_MAINTENANCE_REQUIRED\n"


def directive(action):
    env = release()
    return dict(
        schema="busconfig-maintenance-v1",
        operation=action,
        instance=env["BUSCONFIG_INSTANCE_ID"],
        purpose="recovery" if action == "restore" else "active",
        manifest_sha256="b" * 64 if action == "restore" else None,
        release=dict(
            image=env["BUSCONFIG_IMAGE"], commit="c" * 40, inputs="d" * 64, candidate=False
        ),
    )


@pytest.mark.parametrize(
    "change",
    [
        {"purpose": "active"},
        {"instance": "f" * 32},
        {"operation": "backup"},
        {"extra": "ignored"},
        {"manifest_sha256": None},
        {"manifest_sha256": "z" * 64},
        {"manifest_sha256": False},
        {"schema": "prior"},
        {"release": {"image": "sha256:" + "e" * 64}},
        {"release": {"candidate": 1}},
        {"release": {"commit": "not-a-commit"}},
        {"release": {"inputs": "e" * 63}},
    ],
)
def test_wrong_target_identity_or_missing_external_digest(change, tmp_path):
    from busconfig.operations.recovery import read_control

    action = "restore"
    data = directive(action)
    if "release" in change:
        data["release"].update(change["release"])
    else:
        data.update(change)
    path = tmp_path / "control"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        read_control(path, action, release())


@pytest.mark.parametrize("operation", ["backup", "restore"])
def test_pinned_control_is_json_never_shell(operation, tmp_path):
    from busconfig.operations.recovery import read_control

    data = directive(operation)
    file = tmp_path / "op.json"
    file.write_text(json.dumps(data))
    assert read_control(file, operation, release()) == data
    file.write_text('{"schema":"prior",' + json.dumps(data)[1:])
    with pytest.raises(ValueError):
        read_control(file, operation, release())
    file.write_text("export PURPOSE=recovery")
    with pytest.raises(ValueError):
        read_control(file, operation, release())


def test_untrusted_error_text_and_target_details_stay_private(tmp_path, monkeypatch, capsys):
    from busconfig.operations import recovery

    for key in os.environ.copy():
        if key.startswith("BUSCONFIG_"):
            monkeypatch.delenv(key)
    for key, value in release().items():
        monkeypatch.setenv(key, value)
    target = tmp_path / "control.json"
    target.write_text(json.dumps(directive("restore")))

    def fail():
        raise ValueError("private note about an original document")

    monkeypatch.setattr(recovery.config, "database", fail)
    assert main(["restore", "--input", str(tmp_path / "archive"), "--target-env", str(target)]) == 3
    log = capsys.readouterr()
    assert log.err == "MAINTENANCE_FAILED\n" and not log.out


def test_pg_tools_use_the_mounted_password_without_inheriting_connection_options(
    monkeypatch, tmp_path
):
    from busconfig.operations import pgarchive

    calls = []

    def invoke(args, **kwargs):
        calls.append((args, kwargs))
        assert kwargs["env"]["PGPASSWORD"] == "private synthetic parameter"
        assert kwargs["env"]["PGHOST"] == "db" and kwargs["env"]["PGDATABASE"] == "busconfig"
        assert "PGSERVICE" not in kwargs["env"] and "PGOPTIONS" not in kwargs["env"]
        assert "private" not in str(args) and kwargs["timeout"] > 0
        assert Path(args[0]).parent == Path("/opt/pg/bin")
        assert kwargs["stderr"] == pgarchive.subprocess.DEVNULL
        assert kwargs["check"] is True
        return pgarchive.subprocess.CompletedProcess(args, 0, stdout=b"")

    monkeypatch.setenv("PGSERVICE", "synthetic")
    monkeypatch.setenv("PGOPTIONS", "synthetic")
    monkeypatch.setattr(pgarchive.subprocess, "run", invoke)
    monkeypatch.setattr(pgarchive.config, "_read", lambda name: "private synthetic parameter")
    with (tmp_path / "data").open("w+b") as f:
        pgarchive.dump("00000003-0000004A-1", f)
        pgarchive.restore(f)
    (export, params), (recover, options) = calls
    assert "--format=custom" in export and "--snapshot=00000003-0000004A-1" in export
    assert "--single-transaction" in recover and "--exit-on-error" in recover
    assert params["stdout"] is options["stdin"]
    for args in (export, recover):
        for flag in ("--no-owner", "--no-privileges", "--no-password"):
            assert flag in args
        for flag in ("--clean", "--create"):
            assert flag not in args


def test_only_random_restore_guards_are_ignored_in_the_schema_hash(monkeypatch):
    from busconfig.operations import pgarchive

    def body(token, name="example"):
        return f"\\restrict {token}\nCREATE TABLE {name} (val int)\n\\unrestrict {token}\n".encode()

    items = iter([body("Aa90"), body("b88R"), body("Aa90", "other")])
    monkeypatch.setattr(pgarchive, "_run", lambda *a: next(items))
    digest = pgarchive.schema_hash("snapshot")
    assert pgarchive.schema_hash("snapshot") == digest
    assert pgarchive.schema_hash("snapshot") != digest
