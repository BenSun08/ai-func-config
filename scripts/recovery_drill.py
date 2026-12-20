"""Check the full recovery path and refusal cases on new synthetic installations only."""

import json
import subprocess
import sys
from pathlib import Path
from time import monotonic

from scripts.release_engine import ENV
from scripts.release_files import ROOT, ReleaseError, digest, read_json, regular, require
from scripts.release_host import request
from scripts.restore import stage_backup


def _invoke(trial, action, t, *params, refusal=None):
    command = [sys.executable, "-B", "-m", "scripts." + action]
    if trial.sudo:
        command.append("--sudo")
    p = subprocess.run(
        [*command, "--state", t.root, *params],
        env={**ENV, "HOME": str(Path.home())},
        cwd=ROOT,
        capture_output=True,
        timeout=3000,
    )
    if refusal:
        require(
            p.returncode == 1 and p.stderr.strip() == refusal.encode() and not p.stdout,
            "Expected recovery refusal was missing",
        )
        return refusal
    if p.returncode:
        print(f"Linux operator step failed ({action})", file=sys.stderr)
        raise ReleaseError("Maintenance exercise failed")
    return json.loads(p.stdout)


def compare(record, original):
    require(
        record["evidence_count"] > 0
        and all(
            record[k] == original[k]
            for k in (
                "revision_id",
                "payload_hash",
                "validation_hash",
                "selections",
                "order_snapshot_id",
                "source_hashes",
                "knowledge_snapshot_id",
                "approval",
                "manifest_hash",
                "manifest",
                "file_hash",
            )
        ),
        "Original signed evidence or workbook changed",
    )


def inspect_order(t, original, *, current=True):
    rid = original["revision_id"]
    decision = request(t, "/decisions/" + rid, authenticated=True)
    detail = request(t, f"/decisions/{rid}/functions/F-TAG", authenticated=True)
    job = "/exports/" + original["export_id"]
    export = request(t, job, authenticated=True)
    require(
        decision["current"] is current
        and export["current"] is current
        and decision["state"] == ("APPROVED" if current else "SUPERSEDED")
        and export["status"] == "READY"
        and export["kind"] == "APPROVED"
        and export["decision_revision_id"] == rid
        and export["file_hash"] == original["file_hash"],
        "Original approval scope was lost",
    )
    values = {
        k: decision[k]
        for k in (
            "selections",
            "payload_hash",
            "validation_hash",
            "order_snapshot_id",
            "knowledge_snapshot_id",
            "approval",
        )
    }
    result = dict(
        **values,
        revision_id=decision["decision_revision_id"],
        current=current,
        source_hashes={d["document_id"]: d["byte_hash"] for d in decision["documents"]},
        evidence_count=len(detail["evidence"]),
        manifest_hash=export["manifest_hash"],
        manifest=export["manifest"],
        file_hash=export["file_hash"],
    )
    if current:
        data = request(t, job + "?download=true", authenticated=True, binary=True)
        require("sha256:" + digest(data) == result["file_hash"], "Original workbook changed")
    compare(result, original)
    return result


def verify_replay(fresh, original):
    require(
        fresh["mode"] == "reproduce"
        and fresh["export_id"] != fresh["previous_export_id"] == original["export_id"]
        and all(
            fresh[k] == original[k]
            for k in (
                "revision_id",
                "payload_hash",
                "validation_hash",
                "selections",
                "approval",
                "source_hashes",
                "knowledge_hashes",
                "workbook_version",
                "workbook_semantic_hash",
                "sheet_hashes",
            )
        ),
        "Expected a new export with the same signed cells",
    )


# Only this exercise owns these installations. No cleanup or database mutation on user input.
_SENTINEL = """
from pathlib import Path
import sys
from busconfig.operations import config
from busconfig.operations.boundary import require_dedicated
operation=sys.argv[1]
db=config.database()
file=config.DATA/"sentinel"
with db.connect() as c:
    if operation=="seed-database":
        require_dedicated(c,empty=True)
        c.execute("CREATE TABLE sentinel AS SELECT 4321 AS keep")
    elif operation=="seed-files":
        require_dedicated(c,empty=True)
        with file.open("xb") as f:
            f.write(b"keep")
    elif operation=="check-database":
        assert c.execute("SELECT * FROM sentinel").fetchall()==[{"keep":4321}]
        assert not list(config.DATA.iterdir())
    elif operation=="check-files":
        require_dedicated(c,empty=True)
        assert file.read_bytes()==b"keep" and list(config.DATA.iterdir())==[file]
    else:
        assert operation=="check-empty"
        require_dedicated(c,empty=True)
        assert not list(config.DATA.iterdir())
print("verified")
"""


def _sentinel(trial, t, operation):
    require(
        t in trial.targets
        and t.purpose == "recovery"
        and t.root.parent == trial.directory
        and not (t.root / "ready.json").exists()
        and not (t.root / "restored.json").exists(),
        "Expected unused disposable instance",
    )
    result = t.compose(
        trial.engine,
        "run",
        "--rm",
        "--no-deps",
        "--pull",
        "never",
        "-T",
        "migrate",
        "python",
        "-IB",
        "-c",
        _SENTINEL,
        operation,
        step="Recovery sentinel",
    )
    require(result == "verified", "Recovery changed existing data")
    return True


def _refusals(trial, source, folder, pin):
    def expect(instance, path, error):
        return _invoke(
            trial, "restore", instance, "--input", path, "--manifest-sha256", pin, refusal=error
        )

    active = expect(source, folder, "Use a new recovery installation")
    # Mutate a separate copy while keeping the independently retained manifest pin.
    changed = trial.directory / "altered-backup"
    stage_backup(folder, changed)
    dump = regular(changed / "transfer/archive/database.dump")
    with dump.open("r+b") as f:
        first = f.read(1)
        f.seek(0)
        f.write(bytes([first[0] ^ 1]))
    occupied_db, _ = trial.create("occupied-db", purpose="recovery")
    archive = expect(occupied_db, changed, "Maintenance: ARCHIVE_MISMATCH")
    empty = _sentinel(trial, occupied_db, "check-empty")
    _sentinel(trial, occupied_db, "seed-database")
    database = expect(occupied_db, folder, "Maintenance: TARGET_NOT_EMPTY")
    retained_db = _sentinel(trial, occupied_db, "check-database")
    occupied_files, _ = trial.create("occupied-files", purpose="recovery")
    _sentinel(trial, occupied_files, "seed-files")
    volume = expect(occupied_files, folder, "Maintenance: TARGET_NOT_EMPTY")
    retained_file = _sentinel(trial, occupied_files, "check-files")
    for refused in (occupied_db, occupied_files):
        require(
            not refused.compose(trial.engine, "ps", "-q", "api", "worker"),
            "A refused installation became active",
        )
    return dict(
        active=active,
        archive=archive,
        database=database,
        files=volume,
        before_import=empty,
        retained_database=retained_db,
        retained_file=retained_file,
        not_activated=True,
    )


def _disabled(report):
    require(
        report["model"] == dict(mode="disabled", status="disabled", inference_calls=0),
        "Recovery must use the model-disabled profile",
    )
    return report["model"]


def exercise(trial, source, demo):
    """Measure a fresh replacement, excluding independent negative controls and build time."""
    before = inspect_order(source, demo)
    history = inspect_order(source, demo["history"], current=False)
    folder = trial.directory / "backup"
    capture = _invoke(trial, "backup", source, "--output", folder)
    archive = capture["archive"]
    pin = archive["manifest_sha256"]
    require(
        read_json(regular(folder / "receipt.json")) == archive and capture["resumed"] == 200,
        "Incomplete backup receipt",
    )
    require(inspect_order(source, demo) == before, "Backup changed the original")
    refusals = _refusals(trial, source, folder, pin)
    staged = trial.directory / "private-copy"
    stage_backup(folder, staged)
    original = folder / "transfer/archive/database.dump"
    require(
        not original.samefile(staged / "transfer/archive/database.dump"),
        "Recovery must read an independent copy",
    )
    start = monotonic()
    fresh, installation = trial.create("recovery")
    recovered = _invoke(trial, "restore", fresh, "--input", staged, "--manifest-sha256", pin)
    ready = monotonic()
    require(
        archive == recovered["archive"] == read_json(regular(fresh.root / "restored.json"))
        and archive["source"] == source.instance
        and recovered["target"] == fresh.instance
        and fresh.instance != source.instance,
        "Backup and restored inventory differ",
    )
    after = inspect_order(fresh, demo)
    require(
        before == after and history == inspect_order(fresh, demo["history"], current=False),
        "Original or superseded approval changed",
    )
    first = trial.run(fresh, "monitor")
    previous = trial.directory / "demo/report.json"
    dest = trial.directory / "replay"
    trial.run(fresh, "smoke", "--output", dest, "--previous", previous)
    replay = read_json(regular(dest / "report.json"))
    verify_replay(replay, demo)
    end = monotonic()
    last = trial.run(fresh, "monitor")
    old = trial.run(source, "monitor")
    source_after = inspect_order(source, demo)
    require(
        before == source_after == inspect_order(fresh, demo)
        and first["workflow"] == last["workflow"] == old["workflow"]
        and first["exports"]["total"] == old["exports"]["total"]
        and last["exports"]["total"] == first["exports"]["total"] + 1
        and not last["exports"]["failed"],
        "Unexpected job or evidence change after replay",
    )
    return dict(
        capture=capture,
        independent_copy=True,
        refusals=refusals,
        installation=installation,
        recovered=recovered,
        before=before,
        after=after,
        source_after_replay=source_after,
        history=history,
        replay=replay,
        model_before=_disabled(first),
        model_after=_disabled(last),
        runs_before=first["workflow"]["total"],
        runs_after=last["workflow"]["total"],
        exports_before=first["exports"]["total"],
        exports_after=last["exports"]["total"],
        source_exports_after=old["exports"]["total"],
        recovery_to_ready_seconds=round(ready - start, 3),
        recovery_through_export_seconds=round(end - start, 3),
    )
