"""Exact contents of a private deployment bundle. Uses only the Linux standard library."""

import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXED = (
    "pyproject.toml",
    "uv.lock",
    "README.md",
    ".dockerignore",
    "deploy/Dockerfile",
    "deploy/build.yaml",
    "deploy/compose.yaml",
    "deploy/init-release.sql",
    "deploy/runtime-wheels.sha256",
    "scripts/__init__.py",
    "scripts/release_files.py",
    "scripts/release_engine.py",
    "scripts/release_host.py",
    "scripts/release.py",
    "scripts/release_transfer.py",
    "scripts/backup.py",
    "scripts/restore.py",
    "scripts/rehearsal.py",
    "scripts/recovery_drill.py",
    "scripts/drill_files.py",
    "scripts/drill_worker.py",
    "scripts/drill_relay.py",
    "scripts/drill_checkpoint.py",
    "scripts/release_wheels.py",
    "scripts/smoke.py",
    "scripts/demo_api.py",
    "scripts/demo_workbook.py",
)
SCHEMA = "busconfig-bundle-v1"


class ReleaseError(Exception):
    """A fixed diagnostic suitable for the operator. Never include untrusted input."""


def require(condition, message):
    if not condition:
        raise ReleaseError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, indent=2).encode() + b"\n"


def write_json(path, value):
    with path.open("xb") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(encoded(value))
        f.flush()
        os.fsync(f.fileno())


def unique(pairs):
    fields = dict(pairs)
    require(len(fields) == len(pairs), "Duplicate record key")
    return fields


def read_json(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def regular(path):
    require(
        path.resolve() == path.absolute() and path.is_file() and not path.is_symlink(),
        "Expected regular file without redirects",
    )
    return path


def runtime_name(name):
    return re.fullmatch(
        r"src/busconfig/(?:[\w-]+/)*[\w.-]+\.(?:py|sql|txt|html|css|js|svg)", name
    ) and not any(part.startswith(".") or part == "__pycache__" for part in Path(name).parts)


def verify_bundle(root=ROOT):
    """Run after verifying the archive digest from an independent trusted source."""
    require(root.is_dir() and root.resolve() == root.absolute(), "Expected bundle directory")
    manifest = read_json(regular(root / "origin.json"))
    require(
        set(manifest) == {"schema", "commit", "candidate", "runtime", "operator", "demo"}
        and manifest["schema"] == SCHEMA
        and re.fullmatch(r"[0-9a-f]{40}", manifest["commit"])
        and type(manifest["candidate"]) is bool,
        "Invalid origin record",
    )
    require(
        set(manifest["operator"]) == set(FIXED)
        and "src/busconfig/__init__.py" in manifest["runtime"]
        and all(runtime_name(s) for s in manifest["runtime"])
        and "demo/manifest.json" in manifest["demo"]
        and all(
            re.fullmatch(r"demo/(?:[\w-]+/)*[\w-]+\.(?:json|xlsx|docx|yaml)", name)
            for name in manifest["demo"]
        ),
        "Unexpected release input",
    )
    expected = manifest["runtime"] | manifest["operator"] | manifest["demo"]
    found = set()
    for path in root.rglob("*"):
        require(not path.is_symlink(), "Unexpected bundle link")
        if path.is_dir() or path == root / "origin.json":
            continue
        name = path.relative_to(root).as_posix()
        require(name in expected, "Unexpected bundle file")
        require(digest(regular(path).read_bytes()) == expected[name], "Release checksum mismatch")
        found.add(name)
    require(found == expected.keys(), "Incomplete deployment bundle")
    return manifest
