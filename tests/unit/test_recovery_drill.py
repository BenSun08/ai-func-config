"""Deliberately mismatch the restored view and the actual synthetic receipt."""

import copy
import json
from pathlib import Path

import pytest

from scripts.release_files import ReleaseError


def demo():
    return json.loads(Path("docs/examples/operations/deployment.json").read_bytes())["demo"]


def test_restored_identity_is_checked_on_each_side():
    from scripts.recovery_drill import compare

    data = demo()
    original = dict(data, evidence_count=7)
    compare(original, data)
    for key in (
        "approval",
        "selections",
        "manifest",
        "source_hashes",
        "file_hash",
        "manifest_hash",
        "payload_hash",
        "revision_id",
        "validation_hash",
        "order_snapshot_id",
        "knowledge_snapshot_id",
    ):
        changed = copy.deepcopy(original)
        changed[key] = None
        with pytest.raises(ReleaseError):
            compare(changed, data)


def test_replay_rejects_semantic_change_or_reused_job():
    from scripts.recovery_drill import verify_replay

    data = demo()
    replay = dict(
        data, mode="reproduce", export_id="EX-" + "a" * 32, previous_export_id=data["export_id"]
    )
    verify_replay(replay, data)
    for k, v in (
        ("export_id", data["export_id"]),
        ("previous_export_id", "other"),
        ("workbook_semantic_hash", "other"),
        ("sheet_hashes", {}),
        ("approval", {}),
        ("knowledge_hashes", {}),
        ("selections", {}),
    ):
        with pytest.raises(ReleaseError):
            verify_replay({**replay, k: v}, data)
