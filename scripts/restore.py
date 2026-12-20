"""Recover the exact backup only into a new, uninitialized local installation."""

import argparse
import hashlib
import os
import re
import shutil
import stat
import time
from pathlib import Path

from scripts.release import identity, up
from scripts.release_files import regular, require, write_json
from scripts.release_host import _location, _private
from scripts.release_transfer import run, transfer


def stage_backup(source, target):
    """Copy a private saved backup for a read-only mount by the maintenance UID."""
    _location(source)
    _location(target)
    _private(source, 0o700)
    require(
        not target.is_relative_to(source) and not source.is_relative_to(target),
        "Use separate backup directories",
    )
    transfer = source / "transfer"
    archive = transfer / "archive"
    objects = archive / "files/objects"
    tree = {
        source: {"receipt.json", "transfer"},
        transfer: {"archive"},
        archive: {"manifest.json", "database.dump", "files"},
        archive / "files": {"objects"},
        objects: None,
    }
    files = []
    for folder, expected in tree.items():
        require(folder.is_dir() and not folder.is_symlink(), "Expected backup directory")
        names = {p.name for p in folder.iterdir()}
        if expected is None:
            require(
                all(re.fullmatch("[0-9a-f]{64}", name) for name in names), "Unexpected object name"
            )
        else:
            require(names == expected, "Unexpected backup contents")
        for name in sorted(names):
            path = folder / name
            if path not in tree:
                require(regular(path).stat().st_nlink == 1, "Expected a single file link")
                files.append(path)

    # No source permissions are changed. Only transfer/ enters the container.
    for folder in tree:
        new = target / folder.relative_to(source)
        new.mkdir(mode=0o700)
        require(new.stat().st_gid == os.getegid(), "Use the operator's own group")
        new.chmod(0o700 if folder == source else 0o750)
    for path in files:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as incoming:
            info = os.fstat(fd)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "Unexpected backup file")
            with (target / path.relative_to(source)).open("xb") as out:
                require(os.fstat(out.fileno()).st_gid == os.getegid(), "Unexpected backup group")
                os.fchmod(out.fileno(), 0o600 if path.parent == source else 0o640)
                shutil.copyfileobj(incoming, out)
                out.flush()
                os.fsync(out.fileno())


def preflight(t, folder, expected):
    _location(folder)
    require(
        not folder.is_relative_to(t.root) and not t.root.is_relative_to(folder),
        "Keep backups separate from the installation",
    )
    _private(folder, 0o700)
    require(
        t.purpose == "recovery"
        and all(
            not p.exists() and not p.is_symlink()
            for p in (t.root / "ready.json", t.root / "restored.json")
        ),
        "Use a new recovery installation",
    )
    require(re.fullmatch("[a-f0-9]{64}", expected), "Supply the independent manifest SHA-256")
    manifest = regular(folder / "transfer/archive/manifest.json")
    with manifest.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == expected, "Wrong backup digest")


def recover(engine, t, receipt, folder, expected):
    start = time.monotonic()
    preflight(t, folder, expected)
    result = transfer(engine, t, receipt, folder, expected=expected)
    write_json(t.root / "restored.json", result)
    # Allow ordinary starts only after full database and volume revalidation.
    write_json(t.root / "ready.json", identity(t))
    restored = time.monotonic()
    status = up(engine, t, receipt)
    return dict(
        archive=result,
        target=t.instance,
        health=status,
        restore_seconds=round(restored - start, 3),
        ready_seconds=round(time.monotonic() - start, 3),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sudo", action="store_true")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    return run(args, recover, args.input, args.manifest_sha256)


if __name__ == "__main__":
    raise SystemExit(main())
