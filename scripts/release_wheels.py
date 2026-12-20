"""Verify the complete CPython 3.12 linux/amd64 offline wheel directory."""

import argparse
import hashlib
import re
import shutil
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pins(root):
    rows = (root / "deploy/Dockerfile").read_text().splitlines()
    images = {}
    for row in rows:
        if row.startswith("FROM "):
            if row in ("FROM python AS runtime", "FROM python AS build"):
                continue
            match = re.fullmatch(r"FROM (\S+@sha256:[a-f0-9]{64}) AS (\w+)", row)
            if not match or match[2] in images:
                raise ValueError("Unpinned or repeated build image")
            images[match[2]] = match[1]
    if set(images) != {"uv", "python", "database"}:
        raise ValueError("Incomplete toolchain")
    return images


def planned(root):
    lock = tomllib.loads((root / "uv.lock").read_text())
    available = {
        wheel["url"].split("/")[-1]: wheel
        for package in lock["package"]
        for wheel in package.get("wheels", [])
    }
    plan = {}
    for row in (root / "deploy/runtime-wheels.sha256").read_text().splitlines():
        digest, name = row.split("  ")
        if not re.fullmatch(r"[a-zA-Z0-9_.+-]+\.whl", name) or name in plan:
            raise ValueError("Invalid wheel name")
        wheel = available.get(name, {})
        if not wheel.get("url", "").startswith(
            "https://files.pythonhosted.org/packages/"
        ) or "sha256:" + digest != wheel.get("hash"):
            raise ValueError("Build dependency differs from the lock")
        plan[name] = (wheel["url"], digest)
    if not plan:
        raise ValueError("Empty wheel inventory")
    return plan


def verify(folder, plan):
    if (
        folder.is_symlink()
        or not folder.is_dir()
        or {p.name for p in folder.iterdir()} != set(plan)
    ):
        raise ValueError("Use a dedicated, complete wheel directory")
    for name, (_, expected) in plan.items():
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Expected regular wheel files")
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError("Offline dependency checksum mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--download", action="store_true", help="Fetch into a new directory")
    args = parser.parse_args()
    plan = planned(ROOT)
    if args.download:
        args.directory.mkdir(mode=0o700)
        for name, (url, _) in plan.items():
            with (
                urllib.request.urlopen(url, timeout=60) as src,
                (args.directory / name).open("xb") as dst,
            ):
                shutil.copyfileobj(src, dst)
    verify(args.directory, plan)
    print(f"Verified {len(plan)} locked Linux wheels")
    for value in pins(ROOT).values():
        print(value)


if __name__ == "__main__":
    main()
