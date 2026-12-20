"""Recover the exact backup only into a new, uninitialized local installation."""

import argparse
import hashlib
import re
import time
from pathlib import Path

from scripts.release import identity, up
from scripts.release_files import regular, require, write_json
from scripts.release_host import _location, _private
from scripts.release_transfer import run, transfer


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
