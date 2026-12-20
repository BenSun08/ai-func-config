"""Require a real second installation, native artifacts, and signed workbook replay."""

import hashlib
import json
import re


def _digest(value):
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def test_restore_preserves_approved_revision(deployed):
    demo = deployed["demo"]
    drill = deployed["recovery"]
    backup = drill["capture"]
    original = backup["archive"]
    restored = drill["recovered"]
    assert backup["admission_stopped"] and backup["worker_stopped"] and backup["resumed"] == 200
    assert backup["drained"]["mode"] == "disabled" and backup["drained"]["samples"] >= 1
    assert backup["maintenance_seconds"] >= backup["capture_seconds"] > 0
    assert drill["independent_copy"] is True
    assert original == restored["archive"]
    assert original["source"] == deployed["install"]["instance"] != restored["target"]
    assert drill["installation"]["purpose"] == "recovery"
    assert drill["installation"]["instance"] == restored["target"]
    assert drill["installation"]["migrations"] == {}
    assert original["release"] == {
        k: deployed["build"][k] for k in ("image", "commit", "inputs", "candidate")
    }
    assert original["tables"] == 21 and original["sequences"] == 2 and original["rows"] > 0
    assert original["objects"] >= original["referenced_objects"] > 6
    assert original["object_bytes"] > 0 and original["dump"]["bytes"] > 0
    for key in (
        "manifest_sha256",
        "objects_sha256",
        "schema_sha256",
        "inventory_sha256",
        "storage_sha256",
    ):
        assert re.fullmatch("[a-f0-9]{64}", original[key])
    assert re.fullmatch("[a-f0-9]{64}", original["dump"]["sha256"])
    counts = original["counts"]
    assert counts["orders"] == counts["runs"] == 4
    assert counts["knowledge"] == counts["imports"] == 1
    assert counts["revisions"] == 6 and counts["approvals"] == counts["exports"] == 2
    assert drill["before"] == drill["after"] == drill["source_after_replay"]
    for key in (
        "revision_id",
        "selections",
        "approval",
        "payload_hash",
        "validation_hash",
        "source_hashes",
        "manifest_hash",
        "manifest",
        "file_hash",
        "order_snapshot_id",
        "knowledge_snapshot_id",
    ):
        assert demo[key] == drill["after"][key]
    assert drill["after"]["selections"] == {"F-TAG": "WAX.1"}
    assert drill["after"]["manifest_hash"] == _digest(demo["manifest"])
    assert drill["after"]["evidence_count"] > 0
    assert drill["history"]["manifest_hash"] == demo["history"]["manifest_hash"]
    assert drill["history"]["approval"] == demo["history"]["approval"]
    assert drill["history"]["selections"] == {"F-TAG": "INK.2"}
    assert not drill["history"]["current"]
    assert (
        drill["installation"]["database"]["volumes"] != deployed["install"]["database"]["volumes"]
    )
    for service in ("worker", "api"):
        instance = restored["health"]["services"][service]
        assert instance["image"] == deployed["build"]["image"]
        assert instance["volumes"] != deployed["first"]["services"][service]["volumes"]
    assert restored["health"]["ready"] == restored["health"]["reviewer"] == 200
    assert (
        drill["recovery_to_ready_seconds"]
        >= restored["ready_seconds"]
        >= restored["restore_seconds"]
        > 0
    )
    assert drill["recovery_through_export_seconds"] > drill["recovery_to_ready_seconds"]


def test_restore_refuses_nonempty_target(deployed):
    drill = deployed["recovery"]
    negative = drill["refusals"]
    assert negative["active"] == "Use a new recovery installation"
    assert negative["database"] == negative["files"] == "Maintenance: TARGET_NOT_EMPTY"
    assert negative["archive"] == "Maintenance: ARCHIVE_MISMATCH"
    assert negative["retained_database"] and negative["retained_file"] and negative["before_import"]
    assert negative["not_activated"]
    assert deployed["credentials_checked"] == 12 and deployed["credentials_found"] == 0
    assert deployed["cleaned"]


def test_restore_reproduces_original_sheets_with_no_inference(deployed):
    drill = deployed["recovery"]
    fresh = drill["replay"]
    original = deployed["demo"]
    assert fresh["mode"] == "reproduce"
    assert fresh["export_id"] != fresh["previous_export_id"] == original["export_id"]
    for key in (
        "revision_id",
        "payload_hash",
        "validation_hash",
        "approval",
        "knowledge_hashes",
        "selections",
        "source_hashes",
        "sheet_hashes",
        "workbook_semantic_hash",
        "workbook_version",
    ):
        assert fresh[key] == original[key]
    assert len(fresh["sheet_hashes"]) == 5
    assert _digest(fresh["sheet_hashes"]) == fresh["workbook_semantic_hash"]
    assert _digest(fresh["manifest"]) == fresh["manifest_hash"]
    for k in ("payload_hash", "validation_hash", "decision_revision_id", "label"):
        assert fresh["manifest"][k] == original["manifest"][k]
    assert fresh["file_hash"] == fresh["manifest"]["file_hash"]
    assert (
        drill["model_before"]
        == drill["model_after"]
        == dict(mode="disabled", status="disabled", inference_calls=0)
    )
    assert drill["runs_before"] == drill["runs_after"] == 4
    assert drill["exports_before"] == drill["source_exports_after"] == 2
    assert drill["exports_after"] == 3
