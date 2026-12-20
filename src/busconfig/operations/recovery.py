"""Offline recovery for a stopped single-user project. Never import from a business path."""

import hashlib
import json
import os
import re
import sys
from pathlib import Path

from busconfig.domain.serialization import canonical_json, reject_duplicate_json_keys
from busconfig.operations import archive_files as files
from busconfig.operations import boundary, config, pgarchive
from busconfig.operations.inventory import inventory
from busconfig.persistence.migrate import migrations
from busconfig.settings import SettingsError, load_settings

FORMAT = "busconfig-backup-v1"
CONTROL = Path("/run/maintenance.json")
MAX_MANIFEST = 128 * 1024 * 1024
ERRORS = {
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
}


def _check(ok, code="ARCHIVE_MISMATCH"):
    if not ok:
        raise ValueError(code)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _read(path, limit, *, expected=None):
    with files.regular(path) as f:
        _check(os.fstat(f.fileno()).st_size <= limit)
        raw = f.read(limit + 1)
    _check(len(raw) <= limit and (expected is None or _sha(raw) == expected))
    reject_duplicate_json_keys(raw)
    return json.loads(raw)


def _hex(value, n):
    return type(value) is str and len(value) == n and bool(re.fullmatch("[0-9a-f]+", value))


def read_control(path, action, env):
    """Read only public installation pins and the separately supplied digest."""
    data = _read(path, 16384)
    _check(
        isinstance(data, dict)
        and set(data)
        == {"schema", "instance", "purpose", "operation", "release", "manifest_sha256"},
        "TARGET_MISMATCH",
    )
    release = data["release"]
    expected = data["manifest_sha256"]
    _check(
        data["schema"] == "busconfig-maintenance-v1"
        and data["operation"] == action
        and data["instance"] == env["BUSCONFIG_INSTANCE_ID"]
        and _hex(data["instance"], 32)
        and isinstance(release, dict)
        and set(release) == {"image", "commit", "inputs", "candidate"}
        and release["image"] == env["BUSCONFIG_IMAGE"]
        and _hex(release["commit"], 40)
        and _hex(release["inputs"], 64)
        and type(release["candidate"]) is bool
        and data["purpose"] in ("active", "recovery")
        and (
            (action == "backup" and expected is None)
            or (action == "restore" and data["purpose"] == "recovery" and _hex(expected, 64))
        ),
        "TARGET_MISMATCH",
    )
    return data


def _schema():
    return {m.name: m.checksum for m in migrations()}


def _summary(manifest, digest):
    items = manifest["inventory"]
    storage = manifest["storage"]
    return dict(
        schema=FORMAT,
        manifest_sha256=digest,
        captured_utc=manifest["captured_utc"],
        source=manifest["instance"],
        release=manifest["release"],
        schema_sha256=manifest["schema_sha256"],
        storage_sha256=_sha(canonical_json(storage)),
        tables=len(storage["tables"]),
        rows=sum(t["rows"] for t in storage["tables"].values()),
        sequences=len(storage["sequences"]),
        inventory_sha256=_sha(canonical_json(items)),
        counts={key: len(entries) for key, entries in items.items()},
        objects_sha256=_sha(canonical_json(manifest["objects"])),
        objects=len(manifest["objects"]),
        referenced_objects=len(items["referenced_objects"]),
        object_bytes=sum(manifest["objects"].values()),
        dump=manifest["dump"],
    )


def _archive(path, digest):
    files.directory(path)
    _check({p.name for p in path.iterdir()} == {"manifest.json", "database.dump", "files"})
    doc = _read(path / "manifest.json", MAX_MANIFEST, expected=digest)
    _check(
        set(doc)
        == {
            "format",
            "release",
            "instance",
            "schema",
            "captured_utc",
            "storage",
            "schema_sha256",
            "inventory",
            "objects",
            "dump",
        }
        and doc["format"] == FORMAT
        and doc["schema"] == _schema()
        and _hex(doc["instance"], 32)
        and _hex(doc["schema_sha256"], 64)
    )
    with files.regular(path / "database.dump") as f:
        _check(files.fingerprint_file(f) == doc["dump"] and doc["dump"]["bytes"] > 0)
    _check(files.scan_store(path / "files") == doc["objects"])
    _check(set(doc["inventory"]["referenced_objects"]) <= doc["objects"].keys())
    return doc


def verify(path, target):
    """Complete all file and release checks before changing the recovery target."""
    expected = target["manifest_sha256"]
    _check(
        target["purpose"] == "recovery" and target["operation"] == "restore" and _hex(expected, 64),
        "TARGET_MISMATCH",
    )
    doc = _archive(path, expected)
    _check(
        doc["instance"] != target["instance"]
        and canonical_json(doc["release"]) == canonical_json(target["release"]),
        "TARGET_MISMATCH",
    )
    return doc


def _state(db, c, snapshot, root):
    return dict(
        storage=boundary.fingerprint(c),
        schema_sha256=pgarchive.schema_hash(snapshot),
        inventory=inventory(db, root),
    )


def backup(db, root, output, control):
    files.directory(root)
    _check(not output.is_relative_to(root) and not root.is_relative_to(output), "INVALID_DIRECTORY")
    with boundary.locked_snapshot(db) as (c, snapshot):
        files.new_directory(output, shared=True)
        captured = c.execute("SELECT transaction_timestamp()::text AS utc").fetchone()["utc"]
        files.new_directory(output / "files", shared=True)
        objects = files.scan_store(root)
        state = _state(db, c, snapshot, root)
        with files.new_file(output / "database.dump", shared=True) as f:
            pgarchive.dump(snapshot, f)
        with files.regular(output / "database.dump") as f:
            dump = files.fingerprint_file(f)
        copied = files.copy_store(root, output / "files", shared=True)
        _check(
            dump["bytes"] > 0
            and copied == objects
            and files.scan_store(root) == objects
            and _state(db, c, snapshot, root) == state,
            "SOURCE_CHANGED",
        )
        doc = dict(
            format=FORMAT,
            release=control["release"],
            instance=control["instance"],
            schema=_schema(),
            captured_utc=captured,
            **state,
            objects=objects,
            dump=dump,
        )
        raw = canonical_json(doc)
        _check(len(raw) <= MAX_MANIFEST)
        with files.new_file(output / "manifest.json", shared=True) as f:
            f.write(raw)
        files.flush_directory(output)
        files.flush_directory(output.parent)
        digest = _sha(raw)
        _check(_archive(output, digest) == doc)
        return _summary(doc, digest)


def restore(db, root, source, target):
    doc = verify(source, target)
    files.directory(root, empty=True)
    with db.connect() as c:
        c.execute("SELECT pg_advisory_xact_lock(7362501, hashtext(current_schema()))")
        boundary.require_dedicated(c, empty=True)
        _check(files.copy_store(source / "files", root) == doc["objects"])
        # Recheck the opened descriptor and give that exact descriptor to pg_restore.
        with files.regular(source / "database.dump") as f:
            _check(files.fingerprint_file(f) == doc["dump"])
            pgarchive.restore(f)
    with boundary.locked_snapshot(db) as (c, snapshot):
        state = _state(db, c, snapshot, root)
        _check(
            all(canonical_json(doc[k]) == canonical_json(v) for k, v in state.items())
            and files.scan_store(root) == doc["objects"],
            "RESTORED_STATE_MISMATCH",
        )
        return _summary(doc, target["manifest_sha256"])


def command(args):
    """No password, original filename, record, or PostgreSQL diagnostic on failure."""
    try:
        settings = load_settings()
        if settings.env != "production" or settings.model_mode != "disabled":
            raise SettingsError("Maintenance profile required")
        path = CONTROL if args.command == "backup" else args.target_env
        directive = read_control(path, args.command, os.environ)
    except SettingsError:
        print("RELEASE_MAINTENANCE_REQUIRED", file=sys.stderr)
        return 2
    except Exception:
        print("INVALID_MAINTENANCE_CONTROL", file=sys.stderr)
        return 2
    try:
        if args.command == "backup":
            report = backup(config.database(), config.DATA, args.output, directive)
        else:
            report = restore(config.database(), config.DATA, args.input, directive)
        print(json.dumps(report, sort_keys=True, allow_nan=False))
        return 0
    except Exception as exc:
        code = exc.args[0] if type(exc) is ValueError and len(exc.args) == 1 else None
        print(
            code if type(code) is str and code in ERRORS else "MAINTENANCE_FAILED", file=sys.stderr
        )
        return 3
