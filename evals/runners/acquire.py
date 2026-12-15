"""Stage just the application, one native order and one knowledge variant."""

import os
import re
import subprocess
import sys
from pathlib import Path
from shutil import copyfile, copytree, ignore_patterns
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from evals.runners.freeze import KNOWLEDGE
from evals.runners.references import ROOT, digest, encode, read_json

DISPATCH = ROOT / "scripts/capture_evaluation.py"
PACKAGE = ROOT / "src/busconfig"
BOOT = """import runpy, sys
from pathlib import Path
root = Path.cwd()
sys.path[:] = [str(root)] + [
    p for p in sys.path if p and (Path(p).resolve().is_relative_to(Path(sys.base_prefix).resolve())
                                 or Path(p).resolve().is_relative_to(Path(sys.prefix).resolve())
                                 and "site-packages" in p)
]
runpy.run_path("capture.py",run_name="__main__")
"""


def runtime_hash(directory=PACKAGE):
    return digest(
        encode(
            {
                p.relative_to(directory).as_posix(): digest(p.read_bytes())
                for p in sorted(directory.rglob("*"))
                if p.is_file()
                and "__pycache__" not in p.parts
                and p.name != ".DS_Store"
                and p.suffix not in {".pyc", ".pyo"}
            }
        )
    )


def _stage(root, bundle, name, knowledge):
    inputs = root / "inputs"
    order = inputs / "orders" / name
    order.mkdir(parents=True)
    inventory = read_json((bundle / "manifest.json").read_bytes())["files"]
    local = []
    for record in inventory:
        path = record["path"]
        if not path.startswith(f"orders/{name}/"):
            continue
        role = record["role"]
        if (
            role not in {"logic", "pins", "switches", "trim", "parent-decision", "submission"}
            or path != f"orders/{name}/{role}.xlsx"
            or (bundle / path).is_symlink()
        ):
            raise ValueError("Unexpected order member")
        data = (bundle / path).read_bytes()
        if digest(data) != record["sha256"]:
            raise ValueError("Native bytes changed after rendering")
        (inputs / path).write_bytes(data)
        local.append(record)
    if not local:
        raise ValueError("Missing order")
    (inputs / "manifest.json").write_bytes(encode({"files": local}))
    (inputs / "knowledge").mkdir()
    for file in KNOWLEDGE:
        if (knowledge / file).is_symlink():
            raise ValueError("Invalid knowledge input")
        copyfile(knowledge / file, inputs / "knowledge" / file)
    copyfile(DISPATCH, root / "capture.py")
    copytree(
        PACKAGE, root / "busconfig", ignore=ignore_patterns("__pycache__", "*.pyc", ".DS_Store")
    )
    return runtime_hash(root / "busconfig")


def capture(
    bundle,
    name,
    policy,
    *,
    limit,
    trace=None,
    knowledge=None,
    audit=True,
    advice=False,
    dispatch_digest=None,
):
    if advice and (policy != "function" or audit or knowledge is not None):
        raise ValueError("Limit the separate model comparison to the original function path")
    if not re.fullmatch("[a-zA-Z0-9-]{1,32}", name) or policy not in {
        "row",
        "function",
        "hybrid",
        "fixed",
    }:
        raise ValueError("Invalid isolated request")
    if (
        type(limit) is not int
        or not 1 <= limit <= 100
        or (policy == "fixed") != (trace is not None)
    ):
        raise ValueError("Invalid policy inputs")
    if trace is not None:
        value = read_json(trace)
        if (
            value.get("policy") != "row"
            or value.get("row_limit") != limit
            or encode(value) != trace
        ):
            raise ValueError("Need the canonical row artifact")
    with TemporaryDirectory() as work:
        root = Path(work)
        software = _stage(root, bundle, name, knowledge or bundle / "knowledge")
        if (
            dispatch_digest is not None
            and digest((root / "capture.py").read_bytes()) != dispatch_digest
        ):
            raise ValueError("Staged capture script differs from the registered build")
        if trace is not None:
            (root / "row.json").write_bytes(trace)
        env = {
            "HOME": str(root),
            "TMPDIR": str(root),
            "PATH": os.defpath,
            "TZ": "UTC",
            "BUSCONFIG_MODEL_MODE": "http" if advice else "disabled",
        }
        start = perf_counter_ns()
        reply = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-c",
                BOOT,
                name,
                policy,
                str(limit),
                "advice" if advice else "audit" if audit else "run",
            ],
            cwd=root,
            env=env,
            capture_output=True,
            timeout=300,
        )
        elapsed = perf_counter_ns() - start
        if reply.returncode:
            reason = reply.stderr.decode("utf-8", errors="replace").splitlines()
            detail = reason[-1][:200] if reason else reply.returncode
            raise ValueError(f"Capture failed {name}/{policy}: {detail}")
        result = read_json(reply.stdout)
        result["runtime_sha256"] = software
        result["usage"]["process_ns"] = elapsed
        return result
