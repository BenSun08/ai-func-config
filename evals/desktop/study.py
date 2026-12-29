"""Isolated desktop study commands. Never put these files in a workstation payload."""

import argparse
import json
import os
import re
from pathlib import Path

from evals.desktop.acquire import collect, save, sealed
from evals.desktop.protocol import Labels, Registration, identity, implementation, read
from evals.desktop.score import capacity, inventory_report, judge


def frozen_worker(directory, build):
    from desktop.installer.verify import verify

    if not re.fullmatch(r"sha256:[0-9a-f]{64}", build):
        raise ValueError("Malformed application pin")
    root = directory.resolve(strict=True)
    info = verify(root, build[7:])
    if (
        os.name != "nt"
        or info["target"] != "x86_64-pc-windows-msvc"
        or info["webview2"] != "embedded"
        or "runtime/python.exe" not in info["files"]
    ):
        raise ValueError("Expected a verified full Windows application")
    return root / "runtime" / "python.exe"


def clients(record, plan):
    # The independent custodian must retain the underlying signed-off observations.
    # A matching digest alone does not make an arbitrary JSON document D12 evidence.
    from desktop.tests.acceptance import METRICS, check_machine, distribution

    def pin(value):
        return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)

    if (
        identity(record) != plan.client_evidence
        or record["format"] != "desktop-clients-v1"
        or record["status"] != "passed"
        or "sha256:" + record["manifest"] != plan.build
        or not all(pin(record.get(k)) for k in ("installer", "kit", "candidate"))
        or [c["system"] for c in record["clients"]] != ["win10", "win11"]
    ):
        raise ValueError("Unmatched client rehearsal")
    names = {"machine.json", "host.json", "runs/metrics.json", "manual.json", "notes.txt"}
    for client in record["clients"]:
        check_machine(
            client["system"],
            client["version"],
            client["cpu"],
            client["webview"],
            client["cores"],
            client["memory_kib"],
            client["install_ms"],
        )
        n = client["runs"]
        if (
            type(n) is not int
            or n not in range(1, 21)
            or set(client["records"]) != names
            or not all(pin(p) for p in client["records"].values())
            or set(client["worker"]) != set(METRICS)
        ):
            raise ValueError("Incomplete client rehearsal")
        metrics = [(client[k], 2) for k in ("host_ready_ms", "host_peak_at_ready_bytes")]
        for name in METRICS:
            metrics.append((client["worker"][name], n * (10 if name == "pipe_health_ms" else 1)))
        for summary, count in metrics:
            if len(summary["samples"]) != count or summary != distribution(summary["samples"]):
                raise ValueError("Inconsistent observation")


def registration(args):
    plan = Registration.parse(read(args.registration))
    if identity(plan) != args.pin:
        raise ValueError("Registration changed")
    return plan


def execute(args):
    if args.operation == "inventory":
        report = inventory_report()
        return {
            "scorer": implementation(),
            "eligible_families": report["eligible_families"],
            "decision": report["decision"],
            "report": save(args.output, report),
        }
    if args.operation == "demo":
        from evals.desktop.development import demo

        if (args.runtime is None) != (args.build is None):
            raise ValueError("Installed controls need both runtime and build")
        worker = frozen_worker(args.runtime, args.build) if args.runtime else None
        return demo(args.output, worker, args.build)
    if args.operation == "schema":
        return {
            "schema": save(
                args.output,
                {
                    "scorer": implementation(),
                    "registration": Registration.model_json_schema(),
                    "labels": Labels.model_json_schema(),
                },
            )
        }
    if args.operation == "pin":
        return {"commitment": identity(read(args.document))}
    if args.operation == "register":
        plan = Registration.parse(read(args.spec))
        return {"registration": save(args.output, plan), "capacity": capacity(plan)}

    plan = registration(args)
    if args.operation == "collect":
        if plan.purpose != "blind" or bool(args.previous_runtime) != bool(plan.previous_build):
            raise ValueError("Expected blind registration and matching applications")
        if not all(row["could_meet_minimum"] for row in capacity(plan).values()):
            raise ValueError("Declared sample cannot meet the pre-registered minimum")
        clients(read(args.client_evidence), plan)
        python = frozen_worker(args.runtime, plan.build)
        previous = (
            frozen_worker(args.previous_runtime, plan.previous_build)
            if args.previous_runtime
            else None
        )
        return {
            "seal": collect(
                plan,
                args.inputs,
                read(args.settings),
                args.output,
                python,
                authorize=args.authorize_live,
                ledger=args.ledger,
                previous=previous,
            )
        }
    # A separate offline process verifies the locked capture in its entirety
    # before opening a single reference. It has no route to launch a worker.
    attempts = sealed(args.receipts, plan, args.seal)
    report = judge(plan, attempts, Labels.parse(read(args.labels)))
    report["capture"] = args.seal
    return {"decision": report["decision"], "report": save(args.output, report)}


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    for name, paths in {
        "inventory": ["output"],
        "schema": ["output"],
        "pin": ["document"],
        "demo": ["output"],
        "register": ["spec", "output"],
        "collect": [
            "registration",
            "inputs",
            "settings",
            "runtime",
            "client-evidence",
            "ledger",
            "output",
        ],
        "judge": ["registration", "receipts", "labels", "output"],
    }.items():
        op = commands.add_parser(name)
        for arg in paths:
            op.add_argument("--" + arg, required=True, type=Path)
        if name in ("judge", "collect"):
            op.add_argument("--pin", required=True)
        if name == "demo":
            op.add_argument("--runtime", type=Path)
            op.add_argument("--build")
        if name == "collect":
            op.add_argument("--previous-runtime", type=Path)
            op.add_argument(
                "--authorize-live", help="Only with separate authorization for this pin"
            )
        if name == "judge":
            op.add_argument("--seal", required=True)
    return parser.parse_args(argv)


def main(argv=None):
    args = arguments(argv)
    try:
        result = execute(args)
    except (
        ValueError,
        OSError,
        LookupError,
        AttributeError,
        TypeError,
        RecursionError,
        OverflowError,
    ):
        # Do not print paths, validation inputs, provider settings or label fragments.
        raise SystemExit(
            "Study rejected. Preserve first attempts and check the protocol pins."
        ) from None
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
