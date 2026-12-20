"""Operate one private, loopback-only Linux release using the verified kit directory."""

import argparse
import fcntl
import http.client
import json
import os
import re
import socket
import sys
from contextlib import contextmanager
from pathlib import Path

from scripts.release_engine import BASE_ARGS, Docker, build, verify_build
from scripts.release_files import (
    ROOT,
    ReleaseError,
    digest,
    encoded,
    read_json,
    regular,
    require,
    verify_bundle,
    write_json,
)
from scripts.release_host import (
    Target,
    _location,
    health,
    inspect,
    monitor,
    service_id,
)

MODEL_PORT = 18193


def identity(t):
    return dict(instance=t.instance, image=t.image, port=t.port, purpose=t.purpose)


def db_image(build):
    return build["toolchain"]["database"]["image"]


def ensure_unused(engine, t, *, check_port=True):
    key = "label=com.docker.compose.project=" + t.project
    for kind in ("container", "volume", "network"):
        options = ["-a"] if kind == "container" else []
        require(
            not engine.run(kind, "ls", "-q", *options, "--filter", key),
            "Choose a new installation identity",
        )
    for kind, suffixes in (
        ("volume", ["postgres", "artifacts"]),
        ("network", ["default", "loopback"]),
    ):
        names = engine.run(kind, "ls", "--format", "{{.Name}}").splitlines()
        require(
            all(t.project + "_" + suffix not in names for suffix in suffixes),
            "Installation resources already exist",
        )
    if check_port:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", t.port))


def provision(engine, t, receipt):
    ensure_unused(engine, t)
    write_json(t.root / "build.json", receipt)
    t.compose(engine, "config", "--quiet", step="Installation configuration")
    t.compose(
        engine,
        "up",
        "-d",
        "--pull",
        "never",
        "--wait",
        "--wait-timeout",
        "90",
        "db",
        step="Database startup",
    )
    database = inspect(engine, t, "db", db_image(receipt))
    applied = {}
    if t.purpose == "active":
        result = t.compose(
            engine,
            "run",
            "--rm",
            "--no-deps",
            "--pull",
            "never",
            "-T",
            "migrate",
            step="Schema migration",
        )
        expected = receipt["software"]["schema"]
        require(
            result.splitlines() == [f"applied {k} sha256:{v}" for k, v in sorted(expected.items())],
            "Fresh migrations differ from the installed schema",
        )
        applied = expected
    installation = dict(
        **identity(t),
        database=database,
        migrations=applied,
        inputs=receipt["inputs"],
        commit=receipt["commit"],
    )
    write_json(t.root / "installation.json", installation)
    if t.purpose == "active":
        write_json(t.root / "ready.json", identity(t))
    return installation


@contextmanager
def locked(t):
    with regular(t.root / "instance.json").open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(Target.load(t.root) == t, "Instance changed during acquisition")
        yield


def load_installation(engine, t):
    receipt = read_json(regular(t.root / "build.json"))
    setup = read_json(regular(t.root / "installation.json"))
    require(
        all(setup[k] == v for k, v in identity(t).items())
        and receipt["image"] == t.image
        and setup["inputs"] == receipt["inputs"]
        and setup["commit"] == receipt["commit"],
        "Mixed installation receipts",
    )
    verify_build(engine, receipt)
    return receipt


def check_participants(engine, t):
    """An interrupted operator can leave a live one-off after the file lock closes."""
    running = {}
    for name in ("db", "api", "worker"):
        cid = t.compose(engine, "ps", "-q", name)
        if cid:
            require(re.fullmatch("[0-9a-f]{64}", cid), "Expected one service per role")
            running[name] = cid
    for selector, roles in (
        ("label=com.docker.compose.project=" + t.project, set(running)),
        ("network=" + t.project + "_default", set(running)),
        ("volume=" + t.project + "_postgres", {"db"}),
        ("volume=" + t.project + "_artifacts", {"api", "worker"}),
    ):
        allowed = {running[r] for r in roles if r in running}
        rows = engine.run(
            "container",
            "ls",
            "--all",
            "--no-trunc",
            "--filter",
            selector,
            "--format",
            '{{.ID}} {{.State}} {{.Label "com.docker.compose.oneoff"}}',
            step="Check for unfinished maintenance",
        )
        for row in rows.splitlines():
            fields = row.split()
            if len(fields) >= 2 and fields[1] == "exited":
                continue
            require(
                len(fields) == 3
                and fields[0] in allowed
                and fields[1] == "running"
                and fields[2].lower() == "false",
                "Resolve unfinished maintenance or unexpected storage users first",
            )


def up(engine, t, receipt, *, local_model=False):
    require(
        read_json(regular(t.root / "ready.json")) == identity(t),
        "An empty recovery instance must be restored first",
    )
    check_participants(engine, t)
    for name in ("postgres", "artifacts"):
        owner = engine.run(
            "volume",
            "inspect",
            "--format",
            '{{index .Labels "com.docker.compose.project"}}',
            f"{t.project}_{name}",
            step="Persistent volume check",
        )
        require(owner == t.project, "Unexpected storage identity")
    t.compose(
        engine,
        "up",
        "-d",
        "--pull",
        "never",
        "--wait",
        "--wait-timeout",
        "90",
        "db",
        step="Database restart",
    )
    inspect(engine, t, "db", db_image(receipt))
    # Compose accepts a second in-memory definition. No additional published ports.
    overlay = []
    data = None
    if local_model:
        profile = dict(
            BUSCONFIG_MODEL_MODE="http",
            BUSCONFIG_MODEL_BASE_URL=f"http://127.0.0.1:{MODEL_PORT}/v1",
            BUSCONFIG_MODEL_NAME="qwen-m2-"
            + receipt["software"]["model"]["weights"].removeprefix("sha256:"),
        )
        data = encoded(dict(services={k: {"environment": profile} for k in ("api", "worker")}))
        overlay = ["-f", "-"]
    t.compose(
        engine,
        *overlay,
        "up",
        "-d",
        "--no-deps",
        "--pull",
        "never",
        "--wait",
        "--wait-timeout",
        "100",
        "api",
        "worker",
        data=data,
        timeout=150,
        step="Application startup",
    )
    return health(engine, t, db_image(receipt))


def stop_service(engine, t, service, *, optional=False):
    if optional:
        cid = t.compose(engine, "ps", "--all", "-q", service)
        if not cid:
            return
        require(re.fullmatch("[0-9a-f]{64}", cid), "Expected one service per role")
    else:
        cid = service_id(engine, t, service)
    t.compose(engine, "stop", "-t", "60", service, step="Stop " + service)
    status = engine.run(
        "inspect", "--format", "{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}", cid
    )
    require(
        status == "exited 0 false" and not t.compose(engine, "ps", "-q", service),
        "Expected a graceful " + service + " stop",
    )


def stop(engine, t, *, database=True):
    for service in ("api", "worker", "db") if database else ("api", "worker"):
        stop_service(engine, t, service, optional=True)


def smoke(engine, t, dest, previous=None):
    _location(dest)
    if previous is None:
        for service in ("api", "worker"):
            mode = t.compose(
                engine,
                "exec",
                "-T",
                service,
                "python",
                "-IB",
                "-c",
                "from busconfig.settings import load_settings; print(load_settings().model_mode)",
                step="Verify the live demo profile",
            )
            require(mode == "disabled", "Ordinary smoke requires model-disabled API and worker")
    api = service_id(engine, t, "api")
    dest.mkdir(mode=0o700)
    mounts = [
        (ROOT / "scripts", "/client/scripts"),
        (t.private / "reviewer", "/run/secrets/reviewer"),
    ]
    more = []
    if previous is None:
        mounts.append((ROOT / "demo", "/demo"))
    else:
        _location(previous)
        mounts.append((regular(previous), "/prior.json"))
        more = ["--reproduce", "/prior.json"]
    options = []
    for source, target in mounts:
        options.extend(("--mount", f"type=bind,src={source},dst={target},readonly"))
    engine.run(
        "run",
        "--rm",
        *BASE_ARGS,
        "--network",
        "container:" + api,
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "--workdir",
        "/client",
        "--mount",
        f"type=bind,src={dest},dst=/handoff",
        *options,
        t.image,
        "python",
        "-B",
        "-m",
        "scripts.smoke",
        "--url",
        "http://127.0.0.1:8000",
        "--input",
        "/demo",
        "--token-file",
        "/run/secrets/reviewer",
        "--output",
        "/handoff/report.json",
        *more,
        timeout=600,
        step="Synthetic review",
    )
    report = read_json(regular(dest / "report.json"))
    require(
        "sha256:" + digest(regular(dest / "approved.xlsx").read_bytes()) == report["file_hash"],
        "Host workbook readback failed",
    )
    return dict(
        mode=report["mode"],
        revision_id=report["revision_id"],
        file_hash=report["file_hash"],
        manifest_hash=report["manifest_hash"],
    )


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    root.add_argument("--sudo", action="store_true", help="Run Docker with sudo -n")
    commands = root.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build")
    make.add_argument("--wheelhouse", required=True, type=Path)
    make.add_argument("--output", required=True, type=Path)
    make.add_argument(
        "--repeat", action="store_true", help="Compare two cold builds (required for installation)"
    )
    actions = {}
    for name in ("create", "up", "stop", "health", "monitor", "smoke"):
        p = commands.add_parser(name)
        p.add_argument("--state", type=Path, required=True)
        actions[name] = p
    create = actions["create"]
    create.add_argument("--build", type=Path, required=True)
    create.add_argument("--purpose", choices=["active", "recovery"], required=True)
    create.add_argument("--port", type=int, default=8000)
    actions["up"].add_argument(
        "--local-model",
        action="store_true",
        help="Expect the pinned service on each container's loopback",
    )
    actions["monitor"].add_argument("--run-id")
    actions["smoke"].add_argument("--output", type=Path, required=True)
    actions["smoke"].add_argument("--previous", type=Path)
    return root


def dispatch(engine, args):
    verify_bundle()
    engine.host()
    if args.command == "build":
        _location(args.output)
        require(not args.output.exists(), "Choose a new build receipt")
        receipt = build(engine, args.wheelhouse, repeat=args.repeat)
        write_json(args.output, receipt)
        return receipt
    if args.command == "create":
        receipt = read_json(regular(args.build))
        verify_build(engine, receipt)
        t = Target.create(args.state, receipt["image"], args.port, args.purpose)
        with locked(t):
            return provision(engine, t, receipt)
    t = Target.load(args.state)
    with locked(t):
        if args.command == "stop":
            stop(engine, t)
            return {"stopped": True}
        receipt = load_installation(engine, t)
        if args.command == "up":
            return up(engine, t, receipt, local_model=args.local_model)
        if args.command == "monitor":
            return monitor(engine, t, args.run_id)
        status = health(engine, t, db_image(receipt))
        if args.command == "health":
            return status
        if args.command == "smoke":
            return smoke(engine, t, args.output, args.previous)
    raise ReleaseError("Unsupported release action")


def main():
    args = parser().parse_args()
    os.umask(0o077)
    try:
        result = dispatch(Docker(sudo=args.sudo), args)
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0
    except ReleaseError as error:
        print(error, file=sys.stderr)
    except (ValueError, KeyError, TypeError, OSError, http.client.HTTPException):
        print(
            "Check the Linux kit, private files, instance lock and loopback services.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
