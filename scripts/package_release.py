"""Package reviewed sources and four rendered synthetic orders for a local Linux host."""

import argparse
import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.demo_api import read_demo
from scripts.release_files import (
    FIXED,
    ROOT,
    SCHEMA,
    ReleaseError,
    digest,
    encoded,
    regular,
    require,
    runtime_name,
)
from synthetic.renderers.review import export_review


def demo_files():
    with TemporaryDirectory() as temp:
        folder = Path(temp).resolve() / "demo"
        manifest = json.loads(export_review(folder).read_bytes())
        knowledge, orders = read_demo(folder)
        files = {"demo/upload-knowledge/" + key: value for key, value in knowledge.items()}
        files.update(
            {
                f"demo/orders/{name}/{role}.xlsx": data
                for name, roles in orders.items()
                for role, data in roles.items()
            }
        )
        names = {path[5:].removeprefix("upload-") for path in files}
        rows = [row for row in manifest["files"] if row["path"] in names]
        require(len(names) == len(rows) == len(files), "Incomplete native demo")
        files["demo/manifest.json"] = encoded({"files": rows})
        return files


def sources(root, candidate):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True)

    commit = git("rev-parse", "HEAD").strip()
    tracked = git("ls-files", "-z", "--", "src/busconfig").split("\0")[:-1]
    require(
        "src/busconfig/__init__.py" in tracked
        and all(map(runtime_name, tracked))
        and not git("ls-files", "--others", "--exclude-standard", "--", "src/busconfig"),
        "Use tracked runtime files only",
    )
    data = {name: regular(root / name).read_bytes() for name in (*FIXED, *tracked)}
    # Compare the very bytes entering the archive with their Git object IDs.
    recorded = {}
    for row in git("ls-tree", "-rz", commit, "--", *FIXED, "src/busconfig").split("\0")[:-1]:
        attrs, path = row.split("\t", 1)
        mode, kind, oid = attrs.split()
        require(kind == "blob" and mode == "100644", "Unexpected Git entry")
        recorded[path] = oid
    actual = {
        name: hashlib.sha1(f"blob {len(body)}\0".encode() + body, usedforsecurity=False).hexdigest()
        for name, body in data.items()
    }
    dirty = actual != recorded
    require(candidate or not dirty, "Deployment inputs differ from the named commit")
    return data, dict(
        schema=SCHEMA,
        commit=commit,
        candidate=dirty,
        runtime={name: digest(data[name]) for name in tracked},
        operator={name: digest(data[name]) for name in FIXED},
    )


def package(root, output, *, candidate=False):
    if output.exists() or output.is_symlink():
        raise FileExistsError("Use a new archive path")
    data, receipt = sources(root, candidate)
    demo = demo_files()
    receipt["demo"] = {name: digest(content) for name, content in demo.items()}
    data.update(demo)
    data["origin.json"] = encoded(receipt)
    with output.open("xb") as file:
        output.chmod(0o600)
        with tarfile.open(fileobj=file, mode="w:gz") as archive:
            for name, content in sorted(data.items()):
                item = tarfile.TarInfo("kit/" + name)
                item.mode = 0o444
                item.size = len(content)
                item.mtime = 1704067200
                archive.addfile(item, io.BytesIO(content))
    with output.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(package(ROOT, args.output))
    except ReleaseError as error:
        parser.exit(1, f"{error}\n")
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError):
        parser.exit(1, "Cannot assemble the kit. Check inputs and use a fresh path.\n")


if __name__ == "__main__":
    main()
