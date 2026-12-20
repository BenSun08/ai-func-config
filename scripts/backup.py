"""Stop admissions, drain both queues and capture one consistent offline backup."""

import argparse
import hashlib
import os
import time
from pathlib import Path

from scripts.release import db_image, identity, up
from scripts.release_files import ReleaseError, read_json, regular, require, write_json
from scripts.release_host import _location, health, monitor, service_id
from scripts.release_transfer import run, transfer


def stop_service(engine, t, service):
    cid = service_id(engine, t, service)
    t.compose(engine, "stop", "-t", "60", service, step="Stop " + service)
    status = engine.run(
        "inspect", "--format", "{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}", cid
    )
    require(
        status == "exited 0 false" and not t.compose(engine, "ps", "-q", service),
        "Expected a graceful " + service + " stop",
    )


def drain(engine, t, *, seconds=600):
    stop_service(engine, t, "api")
    deadline = time.monotonic() + seconds
    samples = 0
    while time.monotonic() < deadline:
        status = monitor(engine, t)
        samples += 1
        if all(
            status[key]["running"] == status[key]["queued"] == 0 for key in ("workflow", "exports")
        ):
            stop_service(engine, t, "worker")
            return dict(samples=samples, mode=status["model"]["mode"])
        time.sleep(1)
    raise ReleaseError("Queues did not drain. API remains offline.")


def capture(engine, t, receipt, output):
    _location(output)
    require(
        not output.is_relative_to(t.root) and not t.root.is_relative_to(output),
        "Keep backups separate from the installation",
    )
    output.mkdir(mode=0o700)
    exchange = output / "transfer"
    exchange.mkdir()
    exchange.chmod(0o2770)
    require(exchange.stat().st_gid == os.getegid(), "Use the operator's own group")
    require(read_json(regular(t.root / "ready.json")) == identity(t), "Uninitialized installation")
    health(engine, t, db_image(receipt))
    start = time.monotonic()
    stop = drain(engine, t)
    stopped = time.monotonic()
    archive = transfer(engine, t, receipt, output)
    with regular(exchange / "archive/manifest.json").open("rb") as f:
        require(
            hashlib.file_digest(f, "sha256").hexdigest() == archive["manifest_sha256"],
            "Capture digest readback failed",
        )
    write_json(output / "receipt.json", archive)
    require(read_json(regular(output / "receipt.json")) == archive, "Capture receipt changed")
    captured = time.monotonic()
    # Fail closed. An incomplete archive never triggers an automatic restart.
    restored = up(engine, t, receipt, local_model=stop["mode"] == "http")
    return dict(
        archive=archive,
        admission_stopped=True,
        drained=stop,
        worker_stopped=True,
        drain_seconds=round(stopped - start, 3),
        capture_seconds=round(captured - stopped, 3),
        maintenance_seconds=round(time.monotonic() - start, 3),
        resumed=restored["ready"],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sudo", action="store_true")
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return run(args, capture, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
