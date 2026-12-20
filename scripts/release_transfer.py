"""Exclusive transfer between a verified installation and a private local directory."""

import http.client
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.release import db_image, load_installation, locked
from scripts.release_engine import Docker
from scripts.release_files import (
    ReleaseError,
    encoded,
    require,
    verify_bundle,
    write_json,
)
from scripts.release_host import Target, inspect, service_id

# Only fixed codes may escape the one-shot container. Do not relay PostgreSQL diagnostics.
DIAGNOSTICS = (
    "ARCHIVE_MISMATCH",
    "COPY_MISMATCH",
    "INVALID_DIRECTORY",
    "INVALID_FILE",
    "INVALID_LAYOUT",
    "INVALID_OBJECT",
    "INVENTORY_MISMATCH",
    "QUEUE_NOT_DRAINED",
    "SCHEMA_DUMP_FAILED",
    "SOURCE_CHANGED",
    "STORAGE_LAYOUT",
    "TARGET_NOT_EMPTY",
    "TARGET_MISMATCH",
    "RESTORED_STATE_MISMATCH",
    "INVALID_MAINTENANCE_CONTROL",
    "RELEASE_MAINTENANCE_REQUIRED",
    "MAINTENANCE_FAILED",
)


def release_id(receipt):
    return {k: receipt[k] for k in ("image", "commit", "inputs", "candidate")}


def _volume(engine, t, suffix, *, new=False):
    name = t.project + "_" + suffix
    if new and name not in engine.run("volume", "ls", "--format", "{{.Name}}").splitlines():
        # Compose creates a missing recovery volume with the application's private UID.
        return
    data = engine.run(
        "volume",
        "inspect",
        "--format",
        '{{.Driver}} {{index .Labels "com.docker.compose.project"}} '
        '{{index .Labels "com.docker.compose.volume"}} {{json .Options}}',
        name,
    )
    require(
        data in {f"local {t.project} {suffix} null", f"local {t.project} {suffix} {{}}"},
        "Unexpected volume owner, driver or options",
    )


def quiet(engine, t, receipt, *, restoring):
    inspect(engine, t, "db", db_image(receipt))
    database = service_id(engine, t, "db")
    project = t.project
    _volume(engine, t, "postgres")
    _volume(engine, t, "artifacts", new=restoring)
    for label, expected in (
        ("label=com.docker.compose.project=" + project, database),
        ("network=" + project + "_default", database),
        ("volume=" + project + "_postgres", database),
        ("volume=" + project + "_artifacts", ""),
    ):
        running = engine.run("container", "ls", "-q", "--no-trunc", "--filter", label)
        require(running == expected, "Maintenance requires the database alone")
    require(
        engine.run("network", "inspect", "--format", "{{.Internal}}", project + "_default")
        == "true",
        "Maintenance requires a private network",
    )
    if restoring:
        require(
            not t.compose(engine, "ps", "--all", "-q", "api", "worker"),
            "Use an unused recovery installation",
        )


def transfer(engine, t, receipt, folder, *, expected=None):
    restoring = expected is not None
    quiet(engine, t, receipt, restoring=restoring)
    action = "restore" if restoring else "backup"
    directive = dict(
        schema="busconfig-maintenance-v1",
        operation=action,
        instance=t.instance,
        purpose=t.purpose,
        release=release_id(receipt),
        manifest_sha256=expected,
    )
    mount = str(folder / "transfer") + ":/transfer" + (":ro" if restoring else "")
    arguments = (
        ["--input", "/transfer/archive", "--target-env", "/run/maintenance.json"]
        if restoring
        else ["--output", "/transfer/archive"]
    )
    # Share only the operator group inside its 0700 directory. No service user change.
    extra = encoded({"services": {"migrate": {"group_add": [str(os.getegid())]}}})
    with TemporaryDirectory(dir=t.root) as tmp:
        control = Path(tmp) / "maintenance.json"
        write_json(control, directive)
        control.chmod(0o440)
        result = json.loads(
            t.compose(
                engine,
                "-f",
                "-",
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "--pull",
                "never",
                "-v",
                mount,
                "-v",
                str(control) + ":/run/maintenance.json:ro",
                "migrate",
                "busconfig",
                action,
                *arguments,
                data=extra,
                timeout=2100,
                step="Maintenance",
                diagnostics=DIAGNOSTICS,
            )
        )
    require(
        result["schema"] == "busconfig-backup-v1"
        and result["release"] == directive["release"]
        and (result["source"] != t.instance if restoring else result["source"] == t.instance)
        and (not restoring or result["manifest_sha256"] == expected),
        "Maintenance identity mismatch",
    )
    return result


def run(args, action, *params):
    os.umask(0o077)
    try:
        verify_bundle()
        engine = Docker(sudo=args.sudo)
        engine.host()
        t = Target.load(args.state)
        with locked(t):
            result = action(engine, t, load_installation(engine, t), *params)
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0
    except ReleaseError as exc:
        print(exc, file=sys.stderr)
    except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException):
        print("Check the kit, private installation, archive and local engine.", file=sys.stderr)
    return 1
