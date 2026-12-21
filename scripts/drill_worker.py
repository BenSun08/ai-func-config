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
from datetime import datetime
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

from scripts.rehearsal import Exercise, discard, invoke, readback
from scripts.release_engine import BASE_ARGS, ENV
from scripts.release_files import (
    ROOT,
    ReleaseError,
    read_json,
    regular,
    require,
    unique,
    verify_bundle,
    write_json,
)
from scripts.release_host import _location, request, service_id

# A complete HTTP reply can still fail schema or semantic validation.
_REPLY_STATUSES = (
    "VALID_PROPOSAL",
    "INVALID_SCHEMA",
    "INCOMPLETE_RESPONSE",
    "INVALID_FUNCTION_ID",
    "INVALID_CANDIDATE_ID",
    "INVALID_REQUIREMENT_ID",
    "INVALID_EVIDENCE_ID",
    "INCOMPLETE_PROPOSAL",
    "DUPLICATE_PROPOSAL",
    "INCOMPLETE_COMPARISON",
    "UNVERIFIED_COMPARISON",
    "UNSUPPORTED_CLAIM",
    "HARD_FAILURE",
)


def _worker_sample(engine, worker, rid):
    # Only the disposable worker's stdout. Never copy log lines into diagnostics.
    output = engine.run("logs", "--tail", "16", worker, timeout=5, step="Worker diagnostics")
    rows = []
    for line in output.splitlines():
        if rid not in line:
            continue
        try:
            row = json.loads(line, object_pairs_hook=unique)
        except (ValueError, RecursionError):
            raise ReleaseError("Malformed worker diagnostic") from None
        if isinstance(row, dict) and row.get("run_id") == rid and row.get("stage") == "ASSESS":
            rows.append(row)
    if not rows:
        return None
    row = rows[0]
    require(
        len(rows) == 1
        and set(row) == {"run_id", "stage", "attempt", "status", "error_code", "model_sample"}
        and row["status"] == "CANCELLED"
        and type(row["attempt"]) is int
        and row["attempt"] == 1
        and row["error_code"] is None
        and isinstance(row["model_sample"], dict),
        "Expected a single cancelled assessment diagnostic",
    )
    return row["model_sample"]


def _verify_sample(sample, active, pin, usage):
    require(
        isinstance(sample, dict)
        and set(sample)
        == {
            "attempt_id",
            "model_pin",
            "status",
            "provider_input",
            "provider_output",
            "elapsed_ms",
            "timeout_seconds",
        }
        and sample["attempt_id"] == active["attempt_id"]
        and sample["model_pin"] == pin
        and sample["status"] in _REPLY_STATUSES
        and type(sample["timeout_seconds"]) in (float, int)
        and 0 < sample["timeout_seconds"] <= 30
        and type(sample["elapsed_ms"]) in (float, int)
        and 0 < sample["elapsed_ms"] < sample["timeout_seconds"] * 1000
        and type(sample["provider_input"]) is int
        and sample["provider_input"] == usage["prompt_tokens"]
        and type(sample["provider_output"]) is int
        and sample["provider_output"] == usage["completion_tokens"],
        "Worker did not confirm the same model reply within budget",
    )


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
    require(
        run.get("model_error_code") == "MODEL_UNAVAILABLE",
        "Expected the retried worker to find the model unavailable",
    )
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
            yield lambda: json.loads(line(38), object_pairs_hook=unique)
            p.stdin.write(b"done\n")
            p.stdin.flush()
            require(p.wait(timeout=10) == 0, "Lost checkpoint observation")
        finally:
            if p.poll() is None:
                p.terminate()


def interrupt(trial, t, scenario, events, provider, case, *, cancel_sample=None):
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
    sample = None
    request_window = None
    cancelled = case == "cancel"
    print("Exercising", case, file=sys.stderr, flush=True)
    with relay(engine, worker, t.image, events, provider):
        # Model timing includes tokenizer preflight. Submission precedes even INGEST.
        submitted = monotonic()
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
        observed = monotonic()
        current = get(path)
        active = current["attempts"][-1]
        require(
            current["run_id"] == rid
            and current["model_pin"] == admitted["model_pin"]
            and current["status"] == "RUNNING"
            and current["stale_responses"] == 0
            and active["outcome"] == "RUNNING"
            and active["stage"] == "ASSESS"
            and active["number"] == 1,
            "Expected first assessment in flight",
        )

        def held():
            return not any(
                (events / name).exists() for name in ("returned", "release", "interrupted")
            )

        def release():
            require(
                monotonic() - observed < 30 and held(),
                "Reply was not held for this active attempt",
            )
            (events / "release").touch(exist_ok=False)

        def halt():
            engine.run(
                "stop", "--signal", "SIGKILL", "--timeout", "0", worker, step="Worker interruption"
            )
            require(
                engine.run("inspect", "--format", "{{.State.ExitCode}}", worker) == "137",
                "Worker was not killed",
            )

        if cancelled:
            confirmed = post(path + "/cancel", {})
            last = confirmed["attempts"][-1]
            require(
                confirmed["run_id"] == rid
                and confirmed["status"] == last["outcome"] == "CANCELLED"
                and confirmed["stale_responses"] == 0
                and last["lease_until"] == active["lease_until"]
                and datetime.fromisoformat(last["finished_at"])
                < datetime.fromisoformat(last["lease_until"])
                and last["attempt_id"] == active["attempt_id"]
                and last["input_hash"] == active["input_hash"]
                and last["stage"] == "ASSESS"
                and last["number"] == 1
                and _worker_sample(engine, worker, rid) is None,
                "Cancellation did not precede the worker response",
            )
            release()
        elif case == "during_request":
            # Reuse the verified client's deadline only for the identical model profile.
            # The relay holds its response even if the provider finishes immediately.
            limit = cancel_sample.get("timeout_seconds") if cancel_sample else None
            require(
                type(limit) in (int, float)
                and 0 < limit <= 30
                and cancel_sample.get("model_pin") == admitted["model_pin"]
                and cancel_sample.get("attempt_id") != active["attempt_id"]
                and monotonic() - submitted < limit
                and held(),
                "Cannot establish the active request deadline",
            )
            halt()
            elapsed = monotonic() - submitted
            require(
                0 < elapsed < limit and held() and _worker_sample(engine, worker, rid) is None,
                "Cannot confirm worker exit during the held request",
            )
            request_window = dict(submit_to_exit_seconds=elapsed, timeout_seconds=limit)
        else:
            with barrier(engine, api, rid, active) as wait:
                release()
                checkpoint = wait()
                orphan = checkpoint["digest"]
                halt()
        if case != "during_request":
            until((events / "returned").exists, 34, "No actual model reply")
        until((events / "reply.json").exists, 38, "Missing provider accounting")
        tokens = read_json(events / "reply.json")
        require(
            isinstance(tokens, dict)
            and set(tokens) == {"prompt_tokens", "completion_tokens"}
            and all(type(v) is int and v > 0 for v in tokens.values()),
            "Invalid provider accounting",
        )
        if checkpoint is not None:
            sample = checkpoint.pop("model_sample", None)
            _verify_sample(sample, active, admitted["model_pin"], tokens)
            require(
                set(checkpoint) == {"digest", "advice"}
                and re.fullmatch("sha256:[0-9a-f]{64}", orphan)
                and checkpoint["advice"] == sample["status"],
                "Inconsistent checkpoint observation",
            )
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
        require(run["attempts"] == confirmed["attempts"], "Cancelled attempt changed")
        sample = until(
            lambda: _worker_sample(engine, worker, rid), 10, "Missing late worker diagnostic"
        )
        _verify_sample(sample, active, admitted["model_pin"], tokens)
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
        model_sample=sample,
        request_window=request_window,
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


def _forward_identity(provider):
    _location(provider)
    info = provider.lstat()
    require(
        stat.S_ISSOCK(info.st_mode)
        and stat.S_IMODE(provider.parent.stat().st_mode) == 0o700
        and info.st_uid == provider.parent.stat().st_uid == os.getuid()
        and not stat.S_IMODE(info.st_mode) & 0o077,
        "Use a private provider socket",
    )
    return info.st_dev, info.st_ino, info.st_ctime_ns


def _wait_for_exit(folder):
    # Only the operator can observe the workstation process from outside the VM.
    confirmation = folder / "provider-exited"
    require(not os.path.lexists(confirmation), "Unexpected early exit confirmation")
    token = (uuid4().hex + "\n").encode("ascii")
    expected = b"exited " + token
    with (folder / "stop-provider").open("xb") as stream:
        stream.write(token)
    print("Stop the dedicated local model now", file=sys.stderr, flush=True)

    def confirmed():
        try:
            fd = os.open(confirmation, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            return False
        except OSError:
            raise ReleaseError("Cannot open private exit confirmation") from None
        try:
            info = os.fstat(fd)
            require(
                stat.S_ISREG(info.st_mode)
                and stat.S_IMODE(info.st_mode) == 0o600
                and info.st_uid == os.getuid()
                and info.st_nlink == 1,
                "Expected a private exit confirmation",
            )
            value = os.read(fd, len(expected) + 1)
        finally:
            os.close(fd)
        # Exclusive creation may be visible just before the operator's write.
        require(expected.startswith(value), "Wrong exit confirmation")
        return value == expected

    until(confirmed, 240, "No operator confirmation of provider exit")


def _outage(trial, target, folder, provider, identity, report):
    worker = service_id(trial.engine, target, "worker")
    events = folder / "outage"
    with relay(trial.engine, worker, target.image, events, provider):
        probes = events / "models"
        probes.touch(exist_ok=False)

        def observe(count):
            model = trial.run(target, "monitor")["model"]
            status = "unavailable" if count else "identity_verified"
            require(
                model == dict(mode="http", status=status, inference_calls=0)
                and _forward_identity(provider) == identity
                and probes.read_bytes() == b"response\n" + b"closed\n" * count,
                "Cannot verify model status through the same provider forward",
            )
            return model

        before = observe(0)
        _wait_for_exit(folder)
        observe(1)
        sleep(2)
        observe(2)
        status = trial.run(target, "health")
        approved = readback(target, report)
        sleep(2)
        stopped = observe(3)
    return dict(
        operator_confirmed_exit=True,
        before_stop=before,
        stopped=stopped,
        same_forward_socket=True,
        unavailable_probes=3,
        approved=approved,
        live=status["live"],
        ready=status["ready"],
    )


def drill(folder, wheels, provider, sudo):
    start = monotonic()
    verify_bundle()
    _location(folder)
    identity = _forward_identity(provider)
    folder.mkdir(mode=0o700)
    trial = Exercise(folder, sudo)
    build = invoke(sudo, "build", "--wheelhouse", wheels, "--output", trial.build, "--repeat")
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
                trial,
                target,
                report["scenarios"]["E01"],
                folder / case,
                provider,
                case,
                cancel_sample=results["cancel"]["model_sample"]
                if case == "during_request"
                else None,
            )
            results[case] = result
            write_json(folder / (case + ".json"), result)
            print(
                "Verified", case, result["status"], result["seconds"], file=sys.stderr, flush=True
            )
        output = dict(
            schema="busconfig-restart-v1",
            commit=build["commit"],
            builds=build["builds"],
            candidate=build["candidate"],
            image=build["image"],
            provider=name,
            cases=results,
            **_outage(trial, target, folder, provider, identity, report),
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
