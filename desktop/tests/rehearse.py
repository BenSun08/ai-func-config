"""External synthetic crash drill. Run from a verified test kit with Python -I -B."""

import argparse
import ctypes
import hashlib
import json
import math
import os
import shutil
import sys
import time
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path

from openpyxl import load_workbook

from busconfig.desktop.backup import verify as verify_backup
from busconfig.desktop.boundary import Fault

KIT = Path(__file__).resolve().parent
SAMPLE = KIT / "sample"
sys.path.append(str(KIT))
from tests.desktop.pipe_host import Pipe  # noqa: E402
from tests.desktop.prior import PRIOR, evidence  # noqa: E402

# Only this separate drill selects crash points or installs a transport double.
# No debug pipe commands, tokens or network calls are needed.
CHILD = """
import os, sys
from pathlib import Path
from busconfig.desktop.application import Workstation
from busconfig.desktop.boundary import Grants
from busconfig.desktop.protocol import Session

class Recording(Session):
    def execute(self, request):
        self.op = request.body.op
        return super().execute(request)

def inject(point):
    if point == sys.argv[2] and (sys.argv[1] == "async" or session.op == sys.argv[1]):
        os._exit(86)

class Local:
    def get(self, name):
        return "synthetic"
    def prepare(self, config):
        return None
    def send(self, pin, headers, body, *, authorize):
        authorize()
        with open("mock-attempts", "ab") as f:
            f.write(b"1")
            f.flush()
            os.fsync(f.fileno())
        return 503, b""

grants = Grants()
app = Workstation(Path(os.environ["BUSCONFIG_WORKSTATION_HOME"]), grants,
                  inject=inject, credentials=Local(), transport=Local())
session = Recording(app, grants=grants)
session.serve(sys.stdin.buffer, sys.stdout.buffer)
"""


class Drill(Pipe):
    def worker_command(self, crash):
        if crash:
            return ["-c", CHILD, *crash]
        return super().worker_command(None)

    def reopen_after(self, slot, crash=None):
        self.start(crash)
        return self.send("project.open", project=slot)


@contextmanager
def expect(code):
    try:
        yield
    except Fault as exc:
        assert exc.code == code, exc.code
    else:
        raise AssertionError("Expected " + code)


def now():
    return time.perf_counter_ns() / 1_000_000


def peak(child):
    if os.name == "nt":
        # PROCESS_MEMORY_COUNTERS has two DWORD fields followed by eight SIZE_Ts.
        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_uint32),
                ("faults", ctypes.c_uint32),
                ("working_set_peak", ctypes.c_size_t),
                ("remaining", ctypes.c_size_t * 7),
            ]

        value = Counters()
        value.cb = ctypes.sizeof(value)
        handle = ctypes.c_void_p(int(child._handle))
        if not ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(value), value.cb):
            raise ctypes.WinError()
        return value.working_set_peak
    # Linux supplementary observation.
    for line in Path(f"/proc/{child.pid}/status").read_text().splitlines():
        if line.startswith("VmHWM:"):
            return int(line.split()[1]) * 1024
    raise RuntimeError("Missing worker memory observation")


def distribution(values):
    ordered = sorted(values)
    return {
        "n": len(values),
        "min": ordered[0],
        "p50": ordered[math.ceil(len(values) * 0.5) - 1],
        "p95": ordered[math.ceil(len(values) * 0.95) - 1],
        "max": ordered[-1],
        "samples": values,
    }


def bind(c):
    c.publish_library(SAMPLE / "library.xlsx")
    c.publish_experience(c.import_experience(SAMPLE)["draft"])
    c.bind(SAMPLE)


def observe(root, metrics):
    root.mkdir()
    started = now()
    with Drill(root) as c:
        metrics["worker_start_ms"].append(round(now() - started, 2))
        for _ in range(10):
            start = now()
            assert c.send("health")["ready"]
            metrics["pipe_health_ms"].append(round(now() - start, 3))
        before = now()
        c.create()
        bind(c)
        t = now()
        head = c.run()
        metrics["selection_ms"].append(round(now() - t, 2))
        assert head["selected"] == 9 and head["eligible"]
        c.confirm(head)
        c.mutate("export.pair", destination=c.pick(root, "destination"))
        metrics["create_to_pair_ms"].append(round(now() - before, 2))
        metrics["worker_peak_bytes"].append(peak(c.child))


def compare_pair(root, result, selected):
    folder = root / result["folder"]
    assert (
        {p.name for p in folder.iterdir()}
        == set(result["files"])
        == {"审核明细.xlsx", "交付配置.xlsx"}
    )
    for name, pin in result["files"].items():
        file = folder / name
        assert "sha256:" + hashlib.sha256(file.read_bytes()).hexdigest() == pin
        book = load_workbook(file, read_only=True)
        try:
            rows = list(book.active.values)
            assert rows[0][3] == result["title"]
            choices = [(r[1], r[3]) for r in rows[2:] if r[6] == "是"]
            assert dict(choices) == selected and len(choices) == 9
        finally:
            book.close()


def receipt(c):
    return {
        name: c.rows(name) for name in ("inputs", "runs", "revisions", "confirmations", "exports")
    } | {name: c.state[name] for name in ("library", "experience", "revision", "confirmed")}


def recover(c, slot, metrics, label, *, crash=None):
    start = now()
    current = c.reopen_after(slot, crash)
    metrics[label + "_reopen_ms"].append(round(now() - start, 2))
    return current


def interrupted_pair(c, slot, root, metrics, reference):
    # Repeatedly interrupt a single delivery. The original key and confirmation
    # must survive, even though every worker needs a fresh destination grant.
    points = ("audit_written", "delivery_written", "before_pair_publish", "after_pair_publish")
    c.reopen_after(slot, ("export.pair", points[0]))
    with expect("DISCONNECTED"):
        c.mutate("export.pair", title="演练 · 交付", destination=c.pick(root, "destination"))
    original = c.pending
    for index, point in enumerate(points):
        assert c.child.wait(timeout=10) == 86
        last = index == len(points) - 1
        crash = None if last else ("export.recover", points[index + 1])
        recover(c, slot, metrics, "export" if last else point, crash=crash)
        (pending,) = c.rows("exports", target="pending")
        assert pending["key"] == original and not c.rows("exports")
        destination = c.pick(root, "destination")
        if last:
            result = c.mutate("export.recover", original=original, destination=destination)
        else:
            with expect("DISCONNECTED"):
                c.mutate("export.recover", original=original, destination=destination)

    assert len(c.rows("exports")) == len(c.rows("confirmations")) == 1
    assert not c.rows("exports", target="pending")
    assert sum(row["op"] == "export.pair" for row in c.rows("events")) == 1
    # Inspect everything in the disposable destination, including dot directories.
    assert set(root.iterdir()) == {c.home, root / result["folder"]}
    compare_pair(root, result, reference)
    return result


def fault_drill(root, metrics):
    root.mkdir()
    with Drill(root) as c:
        slot = c.create()["project"]
        c.reopen_after(slot, ("library.import", "before_commit"))
        with expect("DISCONNECTED"):
            c.publish_library(SAMPLE / "library.xlsx")
        assert not recover(c, slot, metrics, "import")["library_draft"]
        assert len(c.rows("events")) == 1
        bind(c)
        c.reopen_after(slot, ("async", "run_planning"))
        run = c.mutate("run.start")["run"]
        assert c.child.wait(timeout=90) == 86
        assert recover(c, slot, metrics, "selection")["run"] == run
        assert c.wait(run)["status"] == "interrupted" and not c.rows("revisions")
        c.mutate("run.resume", run=run)
        head = c.wait(run)["r0"]
        reference = c.selections()
        assert len(reference) == 9 and len(c.rows("revisions")) == 1
        c.reopen_after(slot, ("review.confirm", "after_commit"))
        with expect("DISCONNECTED"):
            c.confirm(head)
        assert recover(c, slot, metrics, "confirm")["confirmed"]
        assert len(c.rows("confirmations")) == 1
        assert c.rows("command", target=c.pending)[0]["stage"] == "committed"
        result = interrupted_pair(c, slot, root, metrics, reference)
        # Backup and replay an actual delivery on both a damaged and a good copy.
        good = c.backup(root)
        before = receipt(c)
        events = c.rows("events")
        bad = shutil.copytree(good, root / "damaged")
        (bad / "project.sqlite").write_bytes(b"damaged")
        with expect("INVALID_BACKUP"):
            c.send("project.restore", key="bad", handle=c.pick(bad, "restore"))
        assert receipt(c) == before and c.state["project"] == slot
        start = now()
        c.send("project.restore", key="valid", handle=c.pick(good, "restore"))
        restored = c.reopen()
        metrics["restore_ms"].append(round(now() - start, 2))
        assert restored["project"] != slot and receipt(c) == before
        # The snapshot predates the backup-completed event and adds a restore.
        assert c.rows("events")[1:] == events[1:]
        compare_pair(root, result, c.selections())

        c.reopen_after(slot, ("async", "after_dispatch"))
        c.mutate(
            "connection.set",
            mode="intranet",
            endpoint="http://127.0.0.1:50123/v1",
            model="fixture-v1",
            allow_redacted=True,
            credential_ref="synthetic",
        )
        run = c.mutate("run.start")["run"]
        assert c.child.wait(timeout=90) == 86
        recover(c, slot, metrics, "dispatch", crash=("async", "none"))
        c.mutate("run.resume", run=run)
        assert c.wait(run)["r0"]["payload"] == head["payload"]
        (advice,) = c.rows("trace", target="model")
        assert advice["fallback"] == "DISPATCH_UNCERTAIN" and advice["dispatches"] == 1
        assert (root / "mock-attempts").read_bytes() == b"1"
        assert c.selections() == reference
        c.mutate("connection.set", mode="disabled")


def upgrade_drill(root, metrics):
    root.mkdir()
    with Drill(root) as c:
        prior = shutil.copytree(KIT / "prior" / PRIOR, c.home / PRIOR)
        baseline = evidence(prior)
        (source,) = c.rows("projects")
        assert source["project"] == PRIOR and source["upgrade"]
        for point in ("backup_database", "migration", "project_published"):
            c.start(("project.upgrade", point))
            with expect("DISCONNECTED"):
                c.send(
                    "project.upgrade", key=point, project=PRIOR, destination=c.pick(root, "backup")
                )
            started = now()
            c.start()
            known = c.rows("projects", target=point)
            if point == "project_published":
                (installed,) = known
                assert installed["identity"] == source["identity"]
                state = c.send("project.open", project=installed["project"])
                assert state["confirmed"] and len(c.selections()) == 9
                assert c.rows("command", target=point)[0]["stage"] == "committed"
                assert len(c.rows("projects")) == 2
            else:
                assert not known and c.rows("projects")[0]["upgrade"]
            metrics[point + "_recovery_ms"].append(round(now() - started, 2))
            assert evidence(prior) == baseline
        backups = set(root.glob("backup-*"))
        assert backups and set(root.iterdir()) == {c.home, *backups}
        for backup in backups:
            assert verify_backup(backup)["project"] == source["identity"]
        assert set(c.home.iterdir()) == {prior, c.home / installed["project"]}


def main():
    if not __debug__ or not sys.flags.isolated or not sys.flags.dont_write_bytecode:
        raise ValueError("Use isolated Python -I -B with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--repeat", type=int, default=3, choices=range(1, 21))
    args = parser.parse_args()
    root = args.work.resolve()
    root.mkdir(parents=True)
    metrics = defaultdict(list)
    record = {
        "kit_sha256": hashlib.sha256((KIT / "SHA256SUMS").read_bytes()).hexdigest(),
        "prism_sha256": hashlib.sha256((SAMPLE / "manifest.json").read_bytes()).hexdigest(),
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "requested": args.repeat,
        "completed": 0,
        "status": "incomplete",
    }
    try:
        for index in range(args.repeat):
            for exercise in (observe, fault_drill, upgrade_drill):
                record["stage"] = exercise.__name__
                exercise(root / f"{index}-演练-{exercise.__name__}", metrics)
            record["completed"] += 1
        record.update(status="passed", stage="complete")
    finally:
        record["distributions"] = {k: distribution(v) for k, v in metrics.items() if v}
        (root / "metrics.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        print(json.dumps(record))


if __name__ == "__main__":
    main()
