"""Verify the extracted file set before starting the private worker."""

import hashlib
import json
import sys
from pathlib import Path


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def hashes(directory):
    files = {}
    for path in sorted(directory.rglob("*")):
        if path.is_symlink() or path.is_junction():
            raise ValueError("Unexpected link in application directory")
        if path.is_file() and path != directory / "BUILD.json":
            files[path.relative_to(directory).as_posix()] = sha(path)
    return files


def verify(directory, expected):
    manifest = directory / "BUILD.json"
    if manifest.is_symlink() or sha(manifest) != expected:
        raise ValueError("Build manifest mismatch")
    info = json.loads(manifest.read_bytes())
    if info["format"] != 1 or hashes(directory) != info["files"]:
        raise ValueError("Application file mismatch")
    return info


def check_runtime(directory):
    # Run with the included -I -B interpreter. No implicit site or user modules.
    runtime = directory / "runtime"
    if (
        not sys.flags.isolated
        or not sys.flags.dont_write_bytecode
        or sys.version_info[:3] != (3, 12, 14)
        or any(not Path(p).resolve().is_relative_to(runtime) for p in sys.path)
    ):
        raise ValueError("Unexpected Python environment")
    import importlib.util
    import sqlite3

    from busconfig.desktop import SYSTEMS
    from busconfig.desktop.application import Workstation
    from busconfig.desktop.schema import APP_ID

    if len(SYSTEMS) != 9 or not APP_ID or not Workstation or sqlite3.sqlite_version_info < (3, 37):
        raise ValueError("Unexpected application dependencies")
    for module in ("evals", "synthetic", "httpx", "fastapi", "psycopg", "pip", "pytest"):
        if importlib.util.find_spec(module):
            raise ValueError("Unexpected service or development dependency")


def verify_webview(installer, info):
    expected = info["inputs"]["webview2"]
    if installer.is_symlink() or not installer.is_file() or sha(installer) != expected["sha"]:
        raise ValueError("Unexpected offline WebView2 installer")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    build = verify(root, sys.argv[1])
    if len(sys.argv) == 3:
        verify_webview(Path(sys.argv[2]), build)
    check_runtime(root)
    print("Verified payload and isolated worker imports")
