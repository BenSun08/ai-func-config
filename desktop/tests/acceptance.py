"""Reconcile two retained client rehearsals without reading projects or workbook contents."""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

MANUAL = (
    "disposable_clean_profile",
    "no_preinstalled_python_or_app_services",
    "disconnected_through_readback",
    "keyboard_100_percent",
    "keyboard_150_percent",
    "conflict_cannot_confirm",
    "long_chinese_evidence",
    "picker_cancel",
    "lost_reply_one_change",
    "failed_export_recovered",
    "reopened_pair_matches_rn_and_title",
    "prior_project_rollback",
    "no_unresolved_failures",
)
METRICS = (
    "worker_start_ms",
    "pipe_health_ms",
    "selection_ms",
    "create_to_pair_ms",
    "worker_peak_bytes",
    "import_reopen_ms",
    "selection_reopen_ms",
    "confirm_reopen_ms",
    "export_reopen_ms",
    "restore_ms",
    "dispatch_reopen_ms",
    "backup_database_recovery_ms",
    "migration_recovery_ms",
    "project_published_recovery_ms",
)


def pin(file):
    if file.is_symlink() or not file.is_file():
        raise ValueError("Missing or linked evidence file")
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(file):
    def unique(rows):
        if len(dict(rows)) != len(rows):
            raise ValueError("Duplicate evidence key")
        return dict(rows)

    if file.is_symlink() or not file.is_file() or file.stat().st_size > 4_194_304:
        raise ValueError("Invalid evidence file")
    return json.loads(file.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def package(folder):
    """Check the same inventory used by rehearsal.ps1, without following links."""
    check(
        folder.is_dir() and not folder.is_symlink() and not folder.is_junction(), "Invalid bundle"
    )
    files = {}
    for entry in folder.rglob("*"):
        check(not entry.is_symlink() and not entry.is_junction(), "Unexpected bundle link")
        if entry.is_file() and entry != folder / "SHA256SUMS":
            files[entry.relative_to(folder).as_posix()] = pin(entry)
    checks = folder / "SHA256SUMS"
    lines = sorted(f"{v}  {k}" for k, v in files.items())
    check(
        files and sorted(checks.read_text(encoding="utf-8").splitlines()) == lines,
        "Bundle inventory mismatch",
    )
    return pin(checks), files


def distribution(values):
    check(
        values and all(type(n) in (float, int) and math.isfinite(n) and n >= 0 for n in values),
        "Invalid measurement",
    )
    data = sorted(values)
    return {
        "n": len(values),
        "min": data[0],
        "p50": data[math.ceil(len(values) * 0.50) - 1],
        "p95": data[math.ceil(len(values) * 0.95) - 1],
        "max": data[-1],
        "samples": values,
    }


def check_machine(system, version, cpu, webview, cores, memory_kib, install_ms):
    """Use the same client requirements for the observations and the D13 handoff."""
    check(
        isinstance(version, str) and re.fullmatch(r"10\.0\.\d+(?:\.\d+)?", version),
        "Unknown Windows version",
    )
    build = int(version.split(".")[2])
    check(
        (system == "win10" and build == 19045) or (system == "win11" and build >= 26100),
        "Wrong client build",
    )
    check(
        isinstance(cpu, str)
        and cpu.strip()
        and all(type(k) is int and k > 0 for k in (cores, memory_kib, install_ms)),
        "Missing machine observations",
    )
    check(
        isinstance(webview, str)
        and webview != "0.0.0.0"
        and re.fullmatch(r"\d+\.\d+\.\d+\.\d+", webview),
        "Missing WebView2 version",
    )


def client(folder, system, pins, sample):
    machine = read(folder / "machine.json")
    runs = read(folder / "runs" / "metrics.json")
    host = read(folder / "host.json")
    manual = read(folder / "manual.json")
    check(all(machine.get(key) == value for key, value in pins.items()), "Unmatched candidate")
    check(machine["client"] is True and machine["x64"] is True, "Expected an x64 client")
    expected = "Windows 10" if system == "win10" else "Windows 11"
    check(expected in machine["os"], "Wrong client build")
    check_machine(
        system,
        machine["version"],
        machine["cpu"],
        machine["webviewAfter"],
        machine["cores"],
        machine["memoryKiB"],
        machine["installMs"],
    )
    check(
        machine["webviewBefore"] == "absent",
        "Cold offline WebView2 provisioning unverified",
    )
    check(
        all(item["status"] == "passed" and item["stage"] == "complete" for item in (machine, runs)),
        "Incomplete run",
    )
    check(
        runs["kit_sha256"] == pins["kit"]
        and runs["prism_sha256"] == sample
        and runs["platform"] == "win32"
        and runs["python"] == "3.12.14",
        "Wrong worker or kit",
    )
    n = runs["completed"]
    check(
        type(n) is int and n in range(1, 21) and n == runs["requested"] == machine["requested"],
        "Missing repetitions",
    )
    check(set(runs["distributions"]) == set(METRICS), "Missing rehearsal observations")
    for metric, summary in runs["distributions"].items():
        expected = n * (10 if metric == "pipe_health_ms" else 1)
        check(
            len(summary["samples"]) == expected and summary == distribution(summary["samples"]),
            "Inconsistent measured distribution",
        )
    check([s["round"] for s in host] == [1, 2], "Missing host restart")
    check(
        set(manual) == set(MANUAL) | {"notes_sha256"}
        and all(manual[key] is True for key in MANUAL)
        and manual["notes_sha256"] == pin(folder / "notes.txt"),
        "Incomplete manual observations",
    )
    check((folder / "notes.txt").stat().st_size > 0, "Missing manual notes")
    # Only selected non-identifying machine facts, digests and observations leave this folder.
    return {
        "system": system,
        "version": machine["version"],
        "cpu": machine["cpu"],
        "webview": machine["webviewAfter"],
        "cores": machine["cores"],
        "memory_kib": machine["memoryKiB"],
        "install_ms": machine["installMs"],
        "runs": n,
        "host_ready_ms": distribution([s["readyMs"] for s in host]),
        "host_peak_at_ready_bytes": distribution([s["hostPeakAtReady"] for s in host]),
        "worker": runs["distributions"],
        "records": {
            key: pin(folder / key)
            for key in (
                "machine.json",
                "host.json",
                "runs/metrics.json",
                "manual.json",
                "notes.txt",
            )
        },
    }


def assemble(candidate, kit, win10, win11):
    build = read(candidate / "BUILD.json")
    check(
        build["format"] == 1
        and build["webview2"] == "embedded"
        and build["target"] == "x86_64-pc-windows-msvc",
        "Need the full MSVC installer",
    )
    candidate_id, files = package(candidate)
    kit_id, contents = package(kit)
    manifest = files["BUILD.json"]
    installer = "BusConfig-" + build["version"] + "-x64-" + manifest[:12] + "-offline.exe"
    pins = {
        "manifest": manifest,
        "candidate": candidate_id,
        "kit": kit_id,
        "installer": files[installer],
    }
    sample = contents["sample/manifest.json"]
    clients = [
        client(path, target, pins, sample) for path, target in ((win10, "win10"), (win11, "win11"))
    ]
    return {"format": "desktop-clients-v1", "status": "passed", **pins, "clients": clients}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("candidate", "kit", "win10", "win11", "output"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    output = args.output
    try:
        result = assemble(args.candidate, args.kit, args.win10, args.win11)
        data = json.dumps(
            result, sort_keys=True, separators=(",", ":"), allow_nan=False, ensure_ascii=False
        ).encode("utf-8")
        with output.open("xb") as stream:
            stream.write(data)
        print("Client record sha256:" + hashlib.sha256(data).hexdigest())
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        raise SystemExit(
            "No accepted client record. Check the retained evidence and output."
        ) from exc


if __name__ == "__main__":
    main()
