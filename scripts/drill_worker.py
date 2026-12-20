"""Optional disruptive exercise on a *new disposable* synthetic installation only."""

import argparse
import json
import os
import re
import select
import socket
import stat
import subprocess
import sys
from contextlib import closing, contextmanager
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from time import monotonic, sleep

from scripts.rehearsal import Exercise, discard, invoke, readback
from scripts.release_engine import BASE_ARGS, ENV
from scripts.release_files import (
    ROOT,
    ReleaseError,
    read_json,
    regular,
    require,
    verify_bundle,
    write_json,
)
from scripts.release_host import _location, request, service_id


def _pointer(order):
    return order["current_revision_id"], order["working_revision_id"], order["revisions"]


def verify_cancel(before, after, run):
    require(
        before["order_id"] == after["order_id"] == run["order_id"]
        and before["input_generation"] == after["input_generation"] == 1
        and _pointer(before) == _pointer(after)
        and run["status"] == "CANCELLED"
        and run["result_revision_id"] is None
        and run["stale_responses"] == 1
        and [a["stage"] for a in run["attempts"]] == ["INGEST", "ASSESS"]
        and run["attempts"][-1]["outcome"] == "CANCELLED"
        and run["attempts"][-1]["output_hash"] is None,
        "Cancellation did not preserve the original pointer",
    )


def verify_retry(before, after, run, active, *, orphan=None):
    steps = run["attempts"]
    require(
        [a["stage"] for a in steps] == ["INGEST", "ASSESS", "ASSESS", "PLAN", "VALIDATE"],
        "Wrong recovered stage sequence",
    )
    first, second = steps[1:3]
    rid = run["result_revision_id"]
    require(
        run["status"] == "WAITING_REVIEW"
        and run["model_pin"]
        and rid
        and before["order_id"] == after["order_id"] == run["order_id"]
        and before["input_generation"] == after["input_generation"] == 1
        and after["working_revision_id"] == after["current_revision_id"] == rid
        and before["working_revision_id"] != rid
        and after["revisions"][0]["decision_revision_id"] == rid
        and after["revisions"][1:] == before["revisions"],
        "Recovered run published an unexpected revision history",
    )
    require(
        active["outcome"] == "RUNNING"
        and active["stage"] == "ASSESS"
        and first["number"] == active["number"] == 1
        and second["number"] == 2
        and first["attempt_id"] == active["attempt_id"] != second["attempt_id"]
        and first["input_hash"] == active["input_hash"] == second["input_hash"]
        and first["output_hash"] is None
        and second["output_hash"] != orphan
        and first["outcome"] == "EXPIRED"
        and all(a["outcome"] == "SUCCEEDED" and a["output_hash"] for a in steps if a != first),
        "Expired attempt was attached or recovered with different inputs",
    )


def until(read, seconds, failure):
    end = monotonic() + seconds
    while monotonic() < end:
        result = read()
        if result:
            return result
        sleep(0.15)
    raise ReleaseError(failure)


@contextmanager
def relay(engine, worker, image, directory, provider):
    directory.mkdir(mode=0o700)
    cid = engine.run(
        "run",
        "--rm",
        "-d",
        *BASE_ARGS,
        "--network",
        "container:" + worker,
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "--mount",
        f"type=bind,src={provider},dst=/provider.sock,readonly",
        "--mount",
        f"type=bind,src={directory},dst=/events",
        "--mount",
        f"type=bind,src={ROOT}/scripts/drill_relay.py,dst=/relay.py,readonly",
        image,
        "python",
        "-IB",
        "/relay.py",
        step="Worker relay",
    )
    require(re.fullmatch("[0-9a-f]{64}", cid), "Unexpected relay ID")
    try:
        until((directory / "ready").exists, 10, "Worker relay not ready")
        yield
    finally:
        (directory / "release").touch()
        engine.run("stop", "-t", "2", cid, step="Worker relay teardown")


@contextmanager
def barrier(engine, api, rid, attempt):
    source = regular(ROOT / "scripts/drill_checkpoint.py").read_text()
    command = [
        *engine.prefix,
        "exec",
        "-i",
        api,
        "python",
        "-IB",
        "-c",
        source,
        rid,
        attempt["attempt_id"],
    ]
    with subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={**ENV, "HOME": str(Path.home())},
        cwd=ROOT,
    ) as p:
        try:

            def line(seconds):
                require(select.select([p.stdout], [], [], seconds)[0], "Checkpoint probe timed out")
                value = p.stdout.readline()
                require(value, "Checkpoint probe unavailable")
                return value

            require(line(12) == b"locked\n", "Run lock failed")
            yield lambda: json.loads(line(38))
            p.stdin.write(b"done\n")
            p.stdin.flush()
            require(p.wait(timeout=10) == 0, "Lost checkpoint observation")
        finally:
            if p.poll() is None:
                p.terminate()


def interrupt(trial, t, scenario, events, provider, case):
    engine = trial.engine
    route = "/orders/" + scenario["order_id"]

    def get(path):
        return request(t, path, authenticated=True)

    def post(path, value, expected=200):
        return request(t, path, authenticated=True, payload=value, expected=expected)

    before = get(route)
    require(
        len(before["revisions"]) < 95
        and before["current_approval"] is None
        and before["input_generation"] == 1
        and before["current_revision_id"] == before["working_revision_id"],
        "Use an unsigned synthetic decision",
    )
    worker, api = [service_id(engine, t, k) for k in ("worker", "api")]
    started = monotonic()
    orphan = None
    checkpoint = None
    cancelled = case == "cancel"
    print("Exercising", case, file=sys.stderr, flush=True)
    with relay(engine, worker, t.image, events, provider):
        admitted = post(
            route + "/runs",
            dict(
                expected_generation=1,
                expected_decision_revision_id=before["current_revision_id"],
                knowledge_snapshot_id=before["knowledge_snapshot_id"],
                policy="function",
            ),
            202,
        )
        rid = admitted["run_id"]
        path = "/runs/" + rid
        require(
            admitted["model_pin"] and re.fullmatch("RUN-[0-9a-f]{32}", rid),
            "Missing real-model admission",
        )
        until((events / "sent").exists, 45, "No model request reached the local provider")
        current = get(path)
        active = current["attempts"][-1]
        require(
            current["status"] == "RUNNING"
            and active["stage"] == "ASSESS"
            and active["number"] == 1,
            "Expected first assessment in flight",
        )

        def halt():
            engine.run(
                "stop", "--signal", "SIGKILL", "--timeout", "0", worker, step="Worker interruption"
            )
            require(
                engine.run("inspect", "--format", "{{.State.ExitCode}}", worker) == "137",
                "Worker was not killed",
            )

        if cancelled:
            require(post(path + "/cancel", {})["status"] == "CANCELLED", "Cancellation failed")
            (events / "release").touch()
            until((events / "returned").exists, 34, "No actual late model reply")
        elif case == "during_request":
            halt()
        else:
            with barrier(engine, api, rid, active) as wait:
                (events / "release").touch()
                checkpoint = wait()
                orphan = checkpoint["digest"]
                halt()
        until((events / "reply.json").exists, 38, "Missing provider accounting")
        tokens = read_json(events / "reply.json")
    if not cancelled:
        interrupted = get(path)
        require(
            interrupted["status"] == "RUNNING"
            and interrupted["attempts"][-1] == active
            and _pointer(get(route)) == _pointer(before),
            "Unexpected publication before worker restart",
        )
        engine.run("start", worker, step="Restart worker")

    def finished():
        row = get(path)
        if cancelled:
            return row if row["stale_responses"] else None
        return row if row["status"] not in ("QUEUED", "RUNNING") else None

    run = until(finished, 30 if cancelled else 265, "Worker recovery timed out")
    require(
        run["run_id"] == rid
        and run["model_pin"] == admitted["model_pin"]
        and run["input_generation"] == 1,
        "Worker recovery identity changed",
    )
    after = get(route)
    if cancelled:
        verify_cancel(before, after, run)
    else:
        verify_retry(before, after, run, active, orphan=orphan)
        decision = get("/decisions/" + run["result_revision_id"])
        require(
            decision["selections"] == {"F-LEVEL": "LEVEL-A.1"}
            and decision["parent_revision_id"] == before["current_revision_id"],
            "Recovered deterministic selection changed",
        )
    return dict(
        run_id=rid,
        order_id=after["order_id"],
        previous=before["current_revision_id"],
        current=after["current_revision_id"],
        revisions_added=len(after["revisions"]) - len(before["revisions"]),
        status=run["status"],
        attempts=run["attempts"],
        stale_responses=run["stale_responses"],
        model_pin=run["model_pin"],
        recovery_model_error=run["model_error_code"],
        provider=tokens,
        unattached=checkpoint,
        seconds=round(monotonic() - started, 3),
    )


def serving(socket_path):
    with closing(HTTPConnection("127.0.0.1", 18193, timeout=4)) as transport:
        transport.sock = socket.socket(socket.AF_UNIX)
        transport.sock.settimeout(4)
        transport.sock.connect(str(socket_path))
        transport.request("GET", "/v1/models", headers={"Connection": "close"})
        response = transport.getresponse()
        require(response.status == 200, "Model readiness failed")
        return json.loads(response.read(100000))["data"]


def drill(folder, wheels, provider, sudo):
    start = monotonic()
    verify_bundle()
    _location(folder)
    _location(provider)
    require(
        provider.is_socket()
        and stat.S_IMODE(provider.parent.stat().st_mode) == 0o700
        and provider.stat().st_uid == provider.parent.stat().st_uid == os.getuid()
        and not stat.S_IMODE(provider.stat().st_mode) & 0o077,
        "Use a private provider socket",
    )
    folder.mkdir(mode=0o700)
    trial = Exercise(folder, sudo)
    build = invoke(sudo, "build", "--wheelhouse", wheels, "--output", trial.build)
    name = "qwen-m2-" + build["software"]["model"]["weights"].removeprefix("sha256:")
    require(any(row["id"] == name for row in serving(provider)), "Model identity changed")
    results = {}
    try:
        target, _ = trial.create("active")
        trial.run(target, "up")
        demo = folder / "demo"
        trial.run(target, "smoke", "--output", demo)
        report = read_json(demo / "report.json")
        trial.run(target, "up", "--local-model")
        for case in ("cancel", "during_request", "after_checkpoint"):
            result = interrupt(
                trial, target, report["scenarios"]["E01"], folder / case, provider, case
            )
            results[case] = result
            write_json(folder / (case + ".json"), result)
            print(
                "Verified", case, result["status"], result["seconds"], file=sys.stderr, flush=True
            )
        require(any(row["id"] == name for row in serving(provider)), "Model stopped too early")
        (folder / "stop-provider").touch(exist_ok=False)
        print("Stop the dedicated local model now", file=sys.stderr, flush=True)
        end = monotonic() + 240
        while monotonic() < end:
            try:
                serving(provider)
            except (OSError, HTTPException):
                break
            sleep(2)
        else:
            raise ReleaseError("Provider was still running")
        observation = trial.run(target, "monitor")
        require(observation["model"]["status"] == "unavailable", "Unexpected inference service")
        status = trial.run(target, "health")
        approved = readback(target, report)
        output = dict(
            schema="busconfig-restart-v1",
            commit=build["commit"],
            candidate=build["candidate"],
            image=build["image"],
            provider=name,
            cases=results,
            stopped=observation["model"],
            approved=approved,
            live=status["live"],
            ready=status["ready"],
        )
    finally:
        for t in trial.targets:
            discard(trial.engine, t)
    output.update(elapsed_s=round(monotonic() - start, 3))
    write_json(folder / "restart.json", output)
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--wheelhouse", required=True, type=Path)
    p.add_argument("--provider", required=True, type=Path)
    p.add_argument("--sudo", action="store_true")
    args = p.parse_args()
    os.umask(0o077)
    try:
        result = drill(args.output, args.wheelhouse, args.provider, args.sudo)
    except ReleaseError as error:
        print(error, file=sys.stderr)
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired, HTTPException):
        print("Check the private Linux project, provider and loopback services.", file=sys.stderr)
    else:
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
