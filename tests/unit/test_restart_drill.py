"""The optional real-model restart drill must fail if any recovery proof is missing."""

from copy import deepcopy

import pytest


def attempts():
    return [
        dict(
            stage="INGEST",
            attempt_id="ingested",
            number=1,
            outcome="SUCCEEDED",
            input_hash="native",
            output_hash="source",
        ),
        dict(
            stage="ASSESS",
            attempt_id="early",
            number=1,
            outcome="EXPIRED",
            input_hash="assessment",
            output_hash=None,
        ),
        dict(
            stage="ASSESS",
            attempt_id="later",
            number=2,
            outcome="SUCCEEDED",
            input_hash="assessment",
            output_hash="stored",
        ),
        dict(
            stage="PLAN",
            attempt_id="planned",
            number=1,
            outcome="SUCCEEDED",
            input_hash="plan",
            output_hash="draft",
        ),
        dict(
            stage="VALIDATE",
            attempt_id="validated",
            number=1,
            outcome="SUCCEEDED",
            input_hash="proof",
            output_hash="validation",
        ),
    ]


def order(*ids):
    return dict(
        order_id="M4-case",
        input_generation=1,
        current_revision_id=ids[0],
        working_revision_id=ids[0],
        revisions=[{"decision_revision_id": v} for v in ids],
    )


def test_recovery_requires_distinct_attempt_and_one_published_revision():
    from scripts.drill_worker import verify_retry
    from scripts.release_files import ReleaseError

    before, after = order("old"), order("new", "old")
    run = dict(
        run_id="run",
        order_id="M4-case",
        result_revision_id="new",
        status="WAITING_REVIEW",
        attempts=attempts(),
        model_pin="model",
    )
    active = deepcopy(run["attempts"][1])
    active["outcome"] = "RUNNING"
    verify_retry(before, after, run, active, orphan="private")
    verify_retry(before, after, run, active)
    for broken in (order("new", "extra", "old"), order("old"), order("other", "old")):
        with pytest.raises(ReleaseError):
            verify_retry(before, broken, run, active)
    for field, value in [
        ("attempt_id", "early"),
        ("input_hash", "changed"),
        ("stage", "INGEST"),
        ("number", 3),
        ("outcome", "FAILED"),
        ("output_hash", "private"),
    ]:
        other = deepcopy(run)
        other["attempts"][2][field] = value
        with pytest.raises(ReleaseError):
            verify_retry(before, after, other, active, orphan="private")
    other = deepcopy(run)
    other["attempts"][1]["output_hash"] = "leaked"
    with pytest.raises(ReleaseError):
        verify_retry(before, after, other, active)


def test_cancel_requires_actual_stale_response_and_unchanged_pointer():
    from scripts.drill_worker import verify_cancel
    from scripts.release_files import ReleaseError

    current = order("old")
    late = dict(
        status="CANCELLED",
        result_revision_id=None,
        stale_responses=1,
        order_id="M4-case",
        attempts=attempts()[:2],
    )
    late["attempts"][1]["outcome"] = "CANCELLED"
    verify_cancel(current, current, late)
    for changed in ({"stale_responses": 0}, {"result_revision_id": "new"}, {"status": "FAILED"}):
        with pytest.raises(ReleaseError):
            verify_cancel(current, current, {**late, **changed})
    with pytest.raises(ReleaseError):
        verify_cancel(current, order("new", "old"), late)


def test_recorded_worker_drill_matches_real_lease_and_stop_receipts():
    import json
    from pathlib import Path

    from busconfig.models.endpoint import SERVED

    record = json.loads(Path("docs/examples/operations/worker-restart.json").read_bytes())
    assert record["schema"] == "busconfig-restart-v1" and record["provider"] == SERVED
    assert record["live"] == record["ready"] == 200 and record["stopped"]["status"] == "unavailable"
    approved = record["approved"]
    assert approved["approval"]["payload_hash"] == approved["payload_hash"]
    assert approved["approval"]["decision_revision_id"] == approved["revision_id"]
    assert approved["evidence_count"] and approved["file_hash"].startswith("sha256:")
    cases = record["cases"]
    assert set(cases) == {"cancel", "during_request", "after_checkpoint"}
    assert len({item["run_id"] for item in cases.values()}) == 3
    assert len({item["order_id"] for item in cases.values()}) == 1
    cancel = cases["cancel"]
    assert cancel["status"] == "CANCELLED" and cancel["revisions_added"] == 0
    assert cancel["previous"] == cancel["current"] and cancel["stale_responses"] == 1
    assert cases["during_request"]["previous"] == cancel["current"]
    assert cases["after_checkpoint"]["previous"] == cases["during_request"]["current"]
    for key, item in cases.items():
        assert min(item["provider"]["prompt_tokens"], item["provider"]["completion_tokens"]) > 0
        if key == "cancel":
            continue
        assert item["revisions_added"] == 1 and item["previous"] != item["current"]
        assert item["status"] == "WAITING_REVIEW" and item["seconds"] >= 180
        early, late = item["attempts"][1:3]
        assert early["stage"] == late["stage"] == "ASSESS"
        assert early["number"] == 1 and late["number"] == 2
        assert early["attempt_id"] != late["attempt_id"]
        assert early["input_hash"] == late["input_hash"]
        assert early["outcome"] == "EXPIRED" and early["output_hash"] is None
        assert late["outcome"] == "SUCCEEDED" and late["output_hash"]
        if key == "after_checkpoint":
            assert item["unattached"]["digest"] not in {r["output_hash"] for r in item["attempts"]}
        else:
            assert item["unattached"] is None
