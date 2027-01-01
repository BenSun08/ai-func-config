"""Allowlisted, checksum-locked Windows runtime. Only the build machine can fetch inputs."""

import json
import os
import shutil
import stat
import subprocess
import tarfile
import tomllib
import urllib.request
import zipfile
from email.parser import BytesParser
from pathlib import Path, PurePosixPath, PureWindowsPath
from tempfile import TemporaryDirectory

from desktop.installer.verify import sha

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HOST = ROOT / "desktop/src-tauri"
UI = ROOT / "desktop/ui"
ASSETS = set(
    "app.js delivery.js index.html mark.svg review.js run.js setup.js "
    "style.css vehicle.svg workstation.js".split()
)
# No recursive inclusion of source folders, even for files already in Git.
MODULES = {
    "": "__init__ pipeline",
    "desktop": (
        "__init__ __main__ advice application backup boundary chapters commands comparison copies "
        "delivery experience experience_rules exports intake layouts library protocol provider "
        "records review rule_trace runs schema sheets storage store triage workbooks"
    ),
    "domain": (
        "__init__ behavior_evidence condition_overlap contracts decisions diagnostics immutable "
        "invariants order_demands order_linking order_sources reviews schedule_facts serialization"
    ),
    "ingest": (
        "__init__ calibrated_xlsx docx_headings docx_parser file_guard passive_ooxml "
        "xlsx_formulas xlsx_native xlsx_parser xlsx_parts xlsx_styles xlsx_tables"
    ),
    "knowledge": (
        "__init__ authoring command compiler compositions engineering rule_contracts rules "
        "schedule_rules snapshots tabular"
    ),
    "models": "__init__ coverage",
    "orders": "__init__ interpreter linker mica mica_v2 native replay templates",
    "persistence": "__init__ records",
    "retrieval": "__init__ candidates evidence inventory material preparation",
    "review": "__init__ clarifications commands impact",
    "selection": "__init__ planner",
    "validation": (
        "__init__ behavior candidate composition conditions constraints drives order "
        "pending_demand schedule_rules source_behavior"
    ),
}
WHEELS = set(
    "pyyaml python-docx openpyxl lxml pydantic pydantic-core annotated-types "
    "typing-extensions typing-inspection et-xmlfile".split()
)
PY_FILES = set(
    "python.exe python3.dll python312.dll vcruntime140.dll vcruntime140_1.dll LICENSE.txt".split()
)
SKIP = set("test tests __pycache__ ensurepip idlelib site-packages tkinter turtledemo venv".split())


def worker_files():
    return sorted(
        Path("src/busconfig") / package / (name + ".py")
        for package, names in MODULES.items()
        for name in names.split()
    )


def check_sources():
    # Tauri embeds the entire UI directory. An ignored file could otherwise be shipped.
    if {f.name for f in UI.iterdir()} != ASSETS:
        raise ValueError("Unexpected UI asset set")
    fixed = worker_files() + [Path("desktop/ui") / name for name in sorted(ASSETS)]
    tracked = (
        subprocess.check_output(
            ["git", "ls-files", "-z", "--", "src/busconfig", "desktop/ui"], cwd=ROOT
        )
        .decode()
        .split("\0")
    )
    for file in fixed:
        path = ROOT / file
        if file.as_posix() not in tracked or path.resolve() != path or not path.is_file():
            raise ValueError("Missing or untracked source " + file.as_posix())
    subprocess.run(
        [
            "git",
            "diff",
            "--exit-code",
            "--quiet",
            "--",
            "desktop/ui",
            "desktop/src-tauri",
            "desktop/installer",
            "src/busconfig",
            "uv.lock",
        ],
        cwd=ROOT,
        check=True,
    )


def wheel_inputs():
    rows = {}
    packages = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))["package"]
    for pkg in packages:
        if (name := pkg["name"]) not in WHEELS:
            continue
        (wheel,) = (
            w
            for w in pkg["wheels"]
            if w["url"].endswith(("-none-any.whl", "-cp312-cp312-win_amd64.whl"))
        )
        if name in rows or not wheel["hash"].startswith("sha256:"):
            raise ValueError("Ambiguous wheel dependency")
        rows[name] = {
            "name": wheel["url"].split("/")[-1],
            "version": pkg["version"],
            "sha": wheel["hash"].split(":")[1],
            "url": wheel["url"],
        }
    if set(rows) != WHEELS:
        raise ValueError("Incomplete Windows wheel set")
    return rows


def pins(portable):
    rows = json.loads((HERE / "windows-inputs.json").read_bytes())
    if portable:
        del rows["webview2"], rows["nsis"]
    return rows | wheel_inputs()


def fetch(row, cache, offline):
    if not row["url"].startswith("https://") or member(row["name"]).name != row["name"]:
        raise ValueError("Invalid download pin")
    path = cache / row["name"]
    if not path.exists() and not offline:
        print("Fetch", path.name, flush=True)
        with TemporaryDirectory(dir=cache) as temp:
            candidate = Path(temp) / path.name
            with urllib.request.urlopen(row["url"], timeout=180) as stream:
                if not stream.url.startswith("https://"):
                    raise ValueError("Download requires TLS")
                with candidate.open("xb") as target:
                    shutil.copyfileobj(stream, target)
            if sha(candidate) != row["sha"]:
                raise ValueError("Invalid downloaded content for " + path.name)
            candidate.rename(path)
    if path.is_symlink() or not path.is_file() or sha(path) != row["sha"]:
        raise ValueError("Missing or incorrect pinned input " + path.name)
    return path


def member(name):
    parts = name.removesuffix("/").split("/")
    if (
        "\\" in name
        or ":" in name
        or "\0" in name
        or any(
            p in {"", ".", ".."} or p.endswith((" ", ".")) or PureWindowsPath(p).is_reserved()
            for p in parts
        )
    ):
        raise ValueError("Unsafe archive member")
    return PurePosixPath(*parts)


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("xb") as stream:
        stream.write(data)


def python_file(path):
    if path.as_posix() in PY_FILES:
        return True
    if path.parts[0] == "DLLs":
        return (
            len(path.parts) == 2
            and path.suffix in (".dll", ".pyd")
            and not path.name.startswith(("_test", "_ctypes_test", "_tkinter", "tcl", "tk"))
        )
    return path.parts[0] == "Lib" and path.suffix == ".py" and not SKIP.intersection(path.parts)


def python_runtime(archive, runtime):
    with tarfile.open(archive, "r:gz") as tar:
        for item in tar:
            path = member(item.name).relative_to("python")
            if item.isdir():
                continue
            if not item.isfile():
                raise ValueError("Unexpected Python archive member")
            if python_file(path):
                write(runtime / path, tar.extractfile(item).read())
    if not all((runtime / f).is_file() for f in PY_FILES | {"DLLs/_sqlite3.pyd", "Lib/os.py"}):
        raise ValueError("Incomplete interpreter")
    write(runtime / "python312._pth", b"DLLs\nLib\nLib/site-packages\n")


def unpack(archive, destination, *, wheel=False):
    licenses = []
    with zipfile.ZipFile(archive) as bundle:
        for item in bundle.infolist():
            path = member(item.filename)
            if stat.S_ISLNK(item.external_attr >> 16):
                raise ValueError("Linked archive member")
            if item.is_dir():
                continue
            if wheel:
                if path.suffix in (".pth", ".exe", ".pyc") or path.parts[0].endswith(".data"):
                    raise ValueError("Unexpected wheel layout")
                if path.name.lower().startswith(("licen", "copyright", "notice")):
                    licenses.append(path.as_posix())
            write(destination / path, bundle.read(item))
    if wheel:
        if not licenses:
            raise ValueError("No license for " + archive.name)
        return licenses


def assemble(files, rows, root):
    runtime = root / "runtime"
    python_runtime(files["python"], runtime)
    site = runtime / "Lib/site-packages"
    for name in sorted(WHEELS):
        archive = files[name]
        notices = unpack(archive, site, wheel=True)
        with zipfile.ZipFile(archive) as bundle:
            (meta,) = (f for f in bundle.namelist() if f.endswith(".dist-info/METADATA"))
            info = BytesParser().parsebytes(bundle.read(meta))
        if info["Version"] != rows[name]["version"]:
            raise ValueError("Unexpected wheel version")
        rows[name]["license"] = (
            info["License-Expression"] or info["License"] or "See bundled license files"
        ).splitlines()[0]
        rows[name]["notices"] = notices
    for file in worker_files():
        write(site / file.relative_to("src"), (ROOT / file).read_bytes())
    write(root / "verify.py", (HERE / "verify.py").read_bytes())
    if os.name == "nt":
        subprocess.run(
            [runtime / "python.exe", "-I", "-B", "-m", "busconfig.desktop"],
            cwd=root,
            stdin=subprocess.DEVNULL,
            check=True,
            timeout=45,
        )
