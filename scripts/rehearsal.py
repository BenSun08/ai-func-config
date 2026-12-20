"""Build and exercise new disposable projects. Existing instance paths are never accepted."""

import argparse
import http.client
import json
import os
import re
import socket
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from time import monotonic

from scripts.recovery_drill import exercise
from scripts.release import ensure_unused
from scripts.release_engine import BASE_ARGS, ENV, Docker
from scripts.release_files import (
    ROOT,
    ReleaseError,
    digest,
    encoded,
    read_json,
    require,
    verify_bundle,
    write_json,
)
from scripts.release_host import Target, _location, request


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def invoke(sudo, action, *args, refusal=None):
    options = ["--sudo"] if sudo else []
    p = subprocess.run(
        [sys.executable, "-B", "-m", "scripts.release", *options, action, *args],
        env={**ENV, "HOME": str(Path.home())},
        cwd=ROOT,
        timeout=1500,
        capture_output=True,
    )
    if refusal:
        require(
            p.returncode == 1 and p.stderr.strip() == refusal.encode() and not p.stdout,
            "Expected operator refusal was missing",
        )
        return refusal
    if p.returncode:
        # The operator CLI returns fixed diagnostics. Do not emit raw subprocess logs.
        print(f"Linux operator step failed ({action})", file=sys.stderr)
        raise ReleaseError("Cannot complete rehearsal")
    return json.loads(p.stdout)


def storage_interruption(engine, image):
    # /demo is the verified synthetic input. This anonymous volume is never
    # shared with an application, database, backup or recovery installation.
    result = engine.run(
        "run",
        "--rm",
        "-i",
        *BASE_ARGS,
        "--network",
        "none",
        "--tmpfs",
        "/tmp:rw,nosuid,nodev,noexec,size=512m",
        "--mount",
        "type=volume,dst=/var/lib/busconfig",
        "--mount",
        f"type=bind,src={ROOT}/demo,dst=/demo,readonly",
        image,
        "python",
        "-IB",
        "-",
        data=(ROOT / "scripts/drill_files.py").read_bytes(),
        step="Interrupted file recovery",
    )
    return json.loads(result)


def readback(target, report):
    rid = report["revision_id"]
    view = request(target, "/decisions/" + rid, authenticated=True)
    detail = request(target, f"/decisions/{rid}/functions/F-TAG", authenticated=True)
    workbook = request(
        target,
        "/exports/" + report["export_id"] + "?download=true",
        authenticated=True,
        binary=True,
    )
    result = dict(
        revision_id=view["decision_revision_id"],
        approval=view["approval"],
        payload_hash=view["payload_hash"],
        file_hash="sha256:" + digest(workbook),
        evidence_count=len(detail["evidence"]),
    )
    require(
        view["current"]
        and view["state"] == "APPROVED"
        and result["evidence_count"]
        and all(
            result[k] == report[k] for k in ("approval", "revision_id", "payload_hash", "file_hash")
        ),
        "Approval, evidence or original download changed",
    )
    return result


def discard(engine, target):
    # Only called for instances allocated by this rehearsal inside a fresh private parent.
    require(Target.load(target.root) == target, "Instance changed before teardown")
    credentials = [target.private / name for name in ("database", "bootstrap", "reviewer")]

    def fingerprint():
        return [(s.st_dev, s.st_ino, s.st_ctime_ns) for s in (p.stat() for p in credentials)]

    before = fingerprint()
    target.compose(engine, "down", "--volumes", "--timeout", "20", step="Disposable teardown")
    ensure_unused(engine, target, check_port=False)
    require(
        Target.load(target.root) == target and before == fingerprint(),
        "Instance changed during teardown",
    )
    for path in credentials:
        path.unlink()


def credentials(targets, report):
    markers = {
        (t.private / key).read_bytes().strip()
        for t in targets
        for key in ("database", "bootstrap", "reviewer")
    }
    require(len(markers) == len(targets) * 3, "Unexpected credential reuse")
    evidence = encoded(report)
    require(not any(key in evidence for key in markers), "Private credential in report")
    return dict(credentials_found=0, credentials_checked=len(markers))


class Exercise:
    def __init__(self, directory, sudo):
        self.directory = directory
        self.engine = Docker(sudo=sudo)
        self.sudo = sudo
        self.targets = []
        self.build = directory / "build.json"

    def run(self, target, command, *args):
        return invoke(self.sudo, command, "--state", target.root, *args)

    def create(self, name, *, purpose=None):
        root = self.directory / name
        require(not root.exists(), "Choose a new rehearsal path")
        try:
            install = invoke(
                self.sudo,
                "create",
                "--state",
                root,
                "--purpose",
                purpose or name,
                "--build",
                self.build,
                "--port",
                str(port()),
            )
        finally:
            if (root / "build.json").is_file():
                self.targets.append(Target.load(root))
        return self.targets[-1], install

    def refused_start(self, target):
        # Exercise a real maintenance container that outlived its operator.
        # It holds the volume in a stopped rehearsal project and does no work.
        cid = target.compose(
            self.engine,
            "run",
            "--rm",
            "-d",
            "--no-deps",
            "--pull",
            "never",
            "-T",
            "migrate",
            "python",
            "-IB",
            "-c",
            "import time; time.sleep(90)",
            step="Temporary maintenance holder",
        )
        require(re.fullmatch("[0-9a-f]{64}", cid), "Unexpected maintenance ID")
        try:
            outcome = invoke(
                self.sudo,
                "up",
                "--state",
                target.root,
                refusal="Resolve unfinished maintenance or unexpected storage users first",
            )
            require(
                not target.compose(self.engine, "ps", "-q", "db", "api", "worker"),
                "A stopped service restarted during maintenance",
            )
            return outcome
        finally:
            self.engine.run("stop", "-t", "2", cid, step="Remove temporary maintenance holder")

    def demonstrate(self, wheels):
        build = invoke(
            self.sudo, "build", "--wheelhouse", wheels, "--output", self.build, "--repeat"
        )
        storage = storage_interruption(self.engine, build["image"])
        t, install = self.create("active")
        first = self.run(t, "up")
        dest = self.directory / "demo"
        self.run(t, "smoke", "--output", dest)
        demo = read_json(dest / "report.json")
        observation = self.run(t, "monitor", "--run-id", demo["scenarios"]["E19"]["run_id"])
        self.run(t, "stop")
        maintenance = self.refused_start(t)
        restart = self.run(t, "up")
        readback(t, demo)
        health = self.run(t, "up", "--local-model")
        declined = self.directory / "declined"
        smoke = invoke(
            self.sudo,
            "smoke",
            "--state",
            t.root,
            "--output",
            declined,
            refusal="Ordinary smoke requires model-disabled API and worker",
        )
        state = self.run(t, "monitor")
        require(
            not declined.exists()
            and all(state[k] == observation[k] for k in ("workflow", "exports")),
            "Refused smoke changed the installation",
        )
        require(state["model"]["status"] == "unavailable", "Expected absent optional model")
        outage = dict(health=health, model=state["model"], **readback(t, demo))
        self.run(t, "up")
        return dict(
            build=build,
            storage=storage,
            refused_start=maintenance,
            refused_smoke=smoke,
            install=install,
            first=first,
            demo=demo,
            observation=observation,
            restart=restart,
            outage=outage,
        )


def rehearse(folder, wheels, sudo):
    started = monotonic()
    verify_bundle()
    _location(folder)
    folder.mkdir(mode=0o700)
    trial = Exercise(folder, sudo)
    try:
        result = trial.demonstrate(wheels)
        result["recovery"] = exercise(trial, trial.targets[0], result["demo"])
        result.update(credentials(trial.targets, result))
    finally:
        # Still check and retire the other instances if an identity changed
        # or one engine operation failed. No success report on any failure.
        with ExitStack() as cleanup:
            for target in trial.targets:
                cleanup.callback(discard, trial.engine, target)
    result.update(cleaned=True, elapsed_s=round(monotonic() - started, 3))
    write_json(folder / "rehearsal.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sudo", action="store_true")
    parser.add_argument("--wheelhouse", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        result = rehearse(args.output, args.wheelhouse, args.sudo)
        print(json.dumps(result, allow_nan=False, sort_keys=True))
        return 0
    except ReleaseError as error:
        print(error, file=sys.stderr)
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        subprocess.TimeoutExpired,
        http.client.HTTPException,
    ):
        print("Check the isolated rehearsal environment and operator steps.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
