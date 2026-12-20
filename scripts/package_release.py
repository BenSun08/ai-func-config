"""Package reviewed sources and four rendered synthetic orders for a local Linux host."""

import argparse
import gzip
import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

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

# These files generate the native demonstration but never enter the Linux kit.
ASSEMBLY = (
    "config/layouts/mica-function-library-v1.json",
    "scripts/package_release.py",
    "synthetic/__init__.py",
    "synthetic/inputs.py",
    "synthetic/renderers/__init__.py",
    "synthetic/renderers/demo.py",
    "synthetic/renderers/fixtures.py",
    "synthetic/renderers/review.py",
    "synthetic/worlds/core.yaml",
    "synthetic/worlds/manifest.json",
    "templates/composition_templates.yaml",
    "templates/configuration_attributes.xlsx",
    "templates/experience_rules.xlsx",
    "templates/knowledge-inputs.json",
)


def demo_files():
    # Verify the source inventory before importing the application and renderers.
    import busconfig
    from scripts.demo_api import read_demo
    from synthetic.renderers import fixtures
    from synthetic.renderers.review import export_review

    require(
        Path(busconfig.__file__).resolve() == ROOT / "src/busconfig/__init__.py"
        and Path(fixtures.__file__).resolve() == ROOT / "synthetic/renderers/fixtures.py",
        "Load the application and renderer from the packager checkout",
    )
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
    paths = (*FIXED, *ASSEMBLY, "src/busconfig")
    indexed = {}
    for row in git("ls-files", "--stage", "-z", "--", *paths).split("\0")[:-1]:
        attrs, path = row.split("\t", 1)
        mode, oid, stage = attrs.split()
        require(mode == "100644" and stage == "0", "Unexpected Git index entry")
        indexed[path] = oid
    required = set(FIXED) | set(ASSEMBLY)
    require(required <= indexed.keys(), "Use tracked assembly and operator files only")
    tracked = sorted(indexed.keys() - required)
    require(
        "src/busconfig/__init__.py" in tracked
        and all(map(runtime_name, tracked))
        and not git("ls-files", "--others", "--exclude-standard", "--", "src/busconfig"),
        "Use tracked runtime files only",
    )
    data = {name: regular(root / name).read_bytes() for name in (*FIXED, *tracked)}
    # Check the bytes entering the archive and the code and inputs used for rendering.
    assembly = {name: regular(root / name).read_bytes() for name in ASSEMBLY}
    recorded = {}
    for row in git("ls-tree", "-rz", commit, "--", *paths).split("\0")[:-1]:
        attrs, path = row.split("\t", 1)
        mode, kind, oid = attrs.split()
        require(kind == "blob" and mode == "100644", "Unexpected Git entry")
        recorded[path] = oid
    actual = {
        name: hashlib.sha1(f"blob {len(body)}\0".encode() + body, usedforsecurity=False).hexdigest()
        for name, body in (data | assembly).items()
    }
    dirty = actual != recorded or indexed != recorded
    require(candidate or not dirty, "Deployment inputs differ from the named commit")
    receipt = dict(
        schema=SCHEMA,
        commit=commit,
        candidate=dirty,
        runtime={name: digest(data[name]) for name in tracked},
        operator={name: digest(data[name]) for name in FIXED},
    )
    # A candidate can change between reads while its dirty flag stays true.
    return data, receipt, (assembly, indexed)


def package(root, output, *, candidate=False):
    if output.exists() or output.is_symlink():
        raise FileExistsError("Use a new archive path")
    require(
        root.resolve() == ROOT and Path(__file__).resolve() == ROOT / "scripts/package_release.py",
        "Run the packager from the requested source checkout",
    )
    data, receipt, inputs = sources(root, candidate)
    demo = demo_files()
    require(sources(root, candidate) == (data, receipt, inputs), "Inputs changed during assembly")
    receipt["demo"] = {name: digest(content) for name, content in demo.items()}
    data.update(demo)
    data["origin.json"] = encoded(receipt)
    with output.open("xb") as file:
        output.chmod(0o600)
        # gzip defaults to the output basename and current time in the header.
        with (
            gzip.GzipFile(filename="", fileobj=file, mode="wb", mtime=0) as body,
            tarfile.open(fileobj=body, mode="w") as archive,
        ):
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
