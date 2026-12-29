"""Cross-check the synthetic release evidence independently of the live disposable tests."""

import hashlib
import re
import subprocess
from datetime import datetime
from io import BytesIO

from scripts.demo_workbook import read_tables
from scripts.release_files import ROOT, digest, encoded, read_json, regular
from scripts.release_wheels import planned

EVIDENCE = ROOT / "docs/examples/operations"


def _source_tree(revision):
    # Read the identified commit even if later development has changed the working copy.
    assert re.fullmatch("[0-9a-f]{40}", revision)
    rows = subprocess.check_output(["git", "ls-tree", "-r", "-z", revision], cwd=ROOT)
    return {
        name: info.split()[2]
        for line in rows.decode().split("\0")[:-1]
        for info, name in [line.split("\t", 1)]
    }


def _check_sources(revision, manifests):
    tree = _source_tree(revision)
    paths = {p for p in tree if p.startswith("src/busconfig/")}
    assert paths == manifests["runtime"].keys()
    expected = {k: v for entries in manifests.values() for k, v in entries.items()}
    assert len(expected) == sum(map(len, manifests.values()))
    request = "".join(tree[name] + "\n" for name in sorted(expected))
    raw = subprocess.check_output(["git", "cat-file", "--batch"], input=request.encode(), cwd=ROOT)
    blobs = BytesIO(raw)
    for name in sorted(expected):
        oid, kind, size = blobs.readline().decode().split()
        assert oid == tree[name] and kind == "blob"
        assert digest(blobs.read(int(size))) == expected[name], name
        assert blobs.read(1) == b"\n"
    assert not blobs.read(1)


def test_delivery_record_identifies_the_archive_and_recovery_outputs():
    record = regular(ROOT / "docs/operations/release-readiness.md").read_text(encoding="utf-8")
    commands = re.findall(r"^export (RELEASE_COMMIT|KIT_SHA256)=(.*)$", record, re.MULTILINE)
    assert len(commands) == 2
    kit = read_json(regular(EVIDENCE / "kit.json"))
    assert dict(commands) == {
        "RELEASE_COMMIT": kit["origin"]["commit"],
        "KIT_SHA256": kit["archive_sha256"],
    }
    deployment = read_json(regular(EVIDENCE / "deployment.json"))
    recovery = deployment["recovery"]
    for value in (
        deployment["build"]["image"],
        recovery["capture"]["archive"]["manifest_sha256"],
        recovery["replay"]["file_hash"].removeprefix("sha256:"),
    ):
        assert f"`{value}`" in record


def test_operator_receipts_identify_the_clean_kit_and_tested_source():
    deployment = read_json(regular(EVIDENCE / "deployment.json"))
    worker = read_json(regular(EVIDENCE / "worker-restart.json"))
    build = deployment["build"]
    assert build["candidate"] is worker["candidate"] is False
    assert build["builds"] == 2
    assert build["image"] == worker["image"]
    assert build["commit"] == worker["commit"]
    assert worker["builds"] == 2
    assert deployment["recovery"]["independent_copy"] is True
    assert worker["operator_confirmed_exit"] is True
    assert worker["same_forward_socket"] is True and worker["unavailable_probes"] == 3
    for key, status in (("before_stop", "identity_verified"), ("stopped", "unavailable")):
        assert worker[key] == {"mode": "http", "status": status, "inference_calls": 0}
    kit = read_json(regular(EVIDENCE / "kit.json"))
    assert kit["schema"] == "busconfig-handoff-v1"
    assert re.fullmatch("[0-9a-f]{64}", kit["archive_sha256"])
    assert kit["bytes"] > 0 and kit["copies_compared"] == 2
    origin = kit["origin"]
    assert origin["schema"] == "busconfig-bundle-v1"
    assert origin["candidate"] is False and origin["commit"] == build["commit"]
    assert build["inputs"] == digest(encoded(origin))
    assert build["operator"] == origin["operator"]
    assert build["build_project"] == "bc-build-" + digest(encoded(origin["runtime"]))[:24]
    assert type(build["wheel_count"]) is int and build["wheel_count"] == len(planned(ROOT))
    host = build["host"]
    assert host["machine"] == "x86_64" and host["system"] == "Linux"
    for key in ("cpus", "memory_bytes"):
        assert type(host[key]) is int and host[key] > 0
    for key in ("engine", "compose", "python", "kernel"):
        assert isinstance(host[key], str) and host[key].strip()
    assert build["software"]["runtime_sha256"] == digest(encoded(origin["runtime"]))
    assert build["software"]["installed_files"] == len(origin["runtime"])
    assert build["software"]["schema"] == deployment["install"]["migrations"]
    assert len(origin["demo"]) == 13 and len(kit["assembly"]) >= 13
    assert "scripts/package_release.py" in kit["assembly"]
    _check_sources(
        build["commit"],
        dict(runtime=origin["runtime"], operator=origin["operator"], assembly=kit["assembly"]),
    )
    assert set(kit["files"]) == {"deployment.json", "worker-restart.json", "approved.xlsx"}
    for name, expected in kit["files"].items():
        assert hashlib.sha256(regular(EVIDENCE / name).read_bytes()).hexdigest() == expected


def test_interrupted_worker_receipt_excludes_late_or_unattached_answers():
    worker = read_json(regular(EVIDENCE / "worker-restart.json"))
    assert worker["live"] == worker["ready"] == 200
    approval = worker["approved"]
    assert approval["revision_id"] == approval["approval"]["decision_revision_id"]
    assert approval["payload_hash"] == approval["approval"]["payload_hash"]
    assert approval["evidence_count"] > 0 and re.fullmatch(
        "sha256:[0-9a-f]{64}", approval["file_hash"]
    )
    cases = worker["cases"]
    assert set(cases) == {"cancel", "during_request", "after_checkpoint"}
    assert len({r["run_id"] for r in cases.values()}) == 3
    assert len({r["order_id"] for r in cases.values()}) == 1
    assert all(r["model_pin"] == cases["cancel"]["model_pin"] for r in cases.values())
    for name, row in cases.items():
        assert re.fullmatch("sha256:[0-9a-f]{64}", row["model_pin"])
        usage = row["provider"]
        assert set(usage) == {"prompt_tokens", "completion_tokens"}
        assert all(type(v) is int and v > 0 for v in usage.values())
        sample = row["model_sample"]
        window = row["request_window"]
        if name == "during_request":
            assert sample is None
            assert set(window) == {"submit_to_exit_seconds", "timeout_seconds"}
            assert type(window["submit_to_exit_seconds"]) in (int, float)
            assert type(window["timeout_seconds"]) in (int, float)
            assert 0 < window["submit_to_exit_seconds"] < window["timeout_seconds"] <= 30
            previous = cases["cancel"]["model_sample"]
            assert window["timeout_seconds"] == previous["timeout_seconds"]
            assert row["attempts"][1]["attempt_id"] != previous["attempt_id"]
            continue
        assert window is None
        assert set(sample) == {
            "attempt_id",
            "model_pin",
            "status",
            "provider_input",
            "provider_output",
            "elapsed_ms",
            "timeout_seconds",
        }
        first = row["attempts"][1]
        assert first["stage"] == "ASSESS" and first["number"] == 1
        assert sample["attempt_id"] == first["attempt_id"]
        assert sample["model_pin"] == row["model_pin"]
        assert type(sample["provider_input"]) is type(sample["provider_output"]) is int
        assert sample["provider_input"] == usage["prompt_tokens"]
        assert sample["provider_output"] == usage["completion_tokens"]
        assert type(sample["elapsed_ms"]) in (int, float)
        assert type(sample["timeout_seconds"]) in (int, float)
        assert 0 < sample["elapsed_ms"] < sample["timeout_seconds"] * 1000 <= 30000
        assert sample["status"] in {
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
        }
    cancelled = cases["cancel"]
    assert cancelled["status"] == "CANCELLED" and cancelled["stale_responses"] == 1
    assert cancelled["previous"] == cancelled["current"] == cases["during_request"]["previous"]
    assert cancelled["revisions_added"] == 0
    assert [s["stage"] for s in cancelled["attempts"]] == ["INGEST", "ASSESS"]
    attempt = cancelled["attempts"][-1]
    assert attempt["outcome"] == "CANCELLED" and attempt["output_hash"] is None
    assert datetime.fromisoformat(attempt["finished_at"]) < datetime.fromisoformat(
        attempt["lease_until"]
    )
    assert cancelled["unattached"] is None
    assert cases["during_request"]["current"] == cases["after_checkpoint"]["previous"]
    for name in ("during_request", "after_checkpoint"):
        row = cases[name]
        assert row["status"] == "WAITING_REVIEW" and row["revisions_added"] == 1
        assert (
            row["current"] != row["previous"] and row["recovery_model_error"] == "MODEL_UNAVAILABLE"
        )
        steps = row["attempts"]
        assert [s["stage"] for s in steps] == ["INGEST", "ASSESS", "ASSESS", "PLAN", "VALIDATE"]
        lost, replay = steps[1:3]
        assert lost["outcome"] == "EXPIRED" and lost["output_hash"] is None
        assert lost["attempt_id"] != replay["attempt_id"]
        assert lost["input_hash"] == replay["input_hash"]
        assert all(s["outcome"] == "SUCCEEDED" and s["output_hash"] for s in steps if s is not lost)
        if name == "after_checkpoint":
            assert row["unattached"]["advice"] == row["model_sample"]["status"]
            assert re.fullmatch("sha256:[0-9a-f]{64}", row["unattached"]["digest"])
            assert row["unattached"]["digest"] not in {s["output_hash"] for s in steps}
        else:
            assert row["unattached"] is None


def test_restored_example_reopens_with_the_recorded_approval_and_source_evidence():
    result = read_json(regular(EVIDENCE / "deployment.json"))
    assert result["cleaned"] and result["credentials_found"] == 0
    drill = result["recovery"]
    original = result["demo"]
    archive = drill["capture"]["archive"]
    assert archive == drill["recovered"]["archive"]
    assert archive["source"] != drill["recovered"]["target"]
    assert archive["release"]["image"] == result["build"]["image"]
    assert archive["release"]["commit"] == result["build"]["commit"]
    assert drill["before"] == drill["after"] == drill["source_after_replay"]
    assert drill["runs_before"] == drill["runs_after"] == 4
    assert (
        drill["model_before"]
        == drill["model_after"]
        == {
            "mode": "disabled",
            "status": "disabled",
            "inference_calls": 0,
        }
    )
    assert drill["history"]["selections"] == {"F-TAG": "INK.2"}
    replay = drill["replay"]
    assert replay["export_id"] != replay["previous_export_id"] == original["export_id"]
    for field in (
        "revision_id",
        "payload_hash",
        "validation_hash",
        "approval",
        "source_hashes",
        "selections",
    ):
        assert drill["after"][field] == original[field] == replay[field]
    raw = regular(EVIDENCE / "approved.xlsx").read_bytes()
    assert "sha256:" + digest(raw) == replay["file_hash"] == replay["manifest"]["file_hash"]
    tables, sheets = read_tables(raw, original["order_id"], original["revision_id"])
    assert sheets == original["sheet_hashes"] == replay["sheet_hashes"]
    rows = tables["Configuration Results"]
    assert all(type(row["selected"]) is bool for row in rows)
    selected = [(r["function_id"], r["config_revision_id"]) for r in rows if r["selected"]]
    assert selected == [("F-TAG", "WAX.1")]
    assert not tables["Open Issues"]
    assert [r["coverage_state"] for r in tables["Coverage"]] == ["VERIFIED"]
    locations = {
        r["source_locator"] for r in tables["Match Evidence"] if r["entry_kind"] == "SOURCE"
    }
    assert all(
        any((s or "").startswith(cell + " ") for s in locations) for cell in ("logic!B4", "trim!C4")
    )
    cells = tables["Run Manifest"]
    manifest = {(r["section"], r["key"]): r["value"] for r in cells}
    assert len(manifest) == len(cells)
    for section, key in (("Decision", "payload_hash"), ("Validation", "validation_hash")):
        assert manifest[section, key] == original[key]
        assert manifest["Approval", "signed_" + key] == original["approval"][key] == original[key]
    assert (
        manifest["Decision", "decision_revision_id"] == original["approval"]["decision_revision_id"]
    )
    assert manifest["Validation", "approval_eligible"] is True
    assert manifest["Knowledge", "knowledge_snapshot_id"] == original["knowledge_snapshot_id"]
    assert manifest["Order", "order_snapshot_id"] == original["order_snapshot_id"]
