"""Use development orders only at the isolated observation boundary."""

import pytest

from evals.runners.acquire import capture
from evals.runners.freeze import materialize
from evals.runners.judge import observe
from evals.runners.references import encode, scoring_references


@pytest.fixture(scope="module")
def bundle(tmp_path_factory):
    root = tmp_path_factory.mktemp("native") / "source"
    materialize("development", root)
    return root


@pytest.fixture(scope="module")
def captures(bundle):
    return {
        key: capture(bundle, key, "function", limit=20)
        for key in ("complete", "E19", "M34-r1", "M40-r1", "M32-r1")
    }


def test_offline_observer_receives_one_native_order_and_no_reference(captures):
    refs = scoring_references("development")
    for name, receipt in captures.items():
        assert receipt["isolation"] == dict(orders=[name], reference_visible=False)
        assert b"acceptable_plans" not in encode(receipt)
        assert receipt["policy"] == "function" and receipt["usage"]["model_calls"] == 0
        assert observe(refs[name], receipt["observed"])["correct"], name
    combined = captures["M40-r1"]["observed"]
    assert combined["dependencies"] == [["F-CALL", "F-LAMP", "FOLLOW.1"]]
    assert combined["connections"] == [["F-CALL", "F-LAMP", "RELAY.1"]]
    assert "PULSE.1" in combined["checked"]
    relay = combined["connections"][0]
    for damaged in ([], [relay, relay], [combined["dependencies"][0]], [relay[::-1]]):
        changed = dict(combined, connections=damaged)
        assert "composition mismatch" in observe(refs["M40-r1"], changed)["failures"]
    stale = dict(captures["complete"]["observed"], connections=[relay])
    assert "composition mismatch" in observe(refs["complete"], stale)["failures"]
    historical = captures["M32-r1"]["observed"]
    assert historical["evidence"]["pins/pins/D6"] == "HISTORICAL_REFERENCE"
    assert "pins/pins/D6" not in historical["fact_inputs"]


def test_marginal_validation_audit_and_interpretation_only(captures):
    full = captures["complete"]
    comparison = full["order_check"]
    assert comparison["plan_hash"] == full["plan_hash"]
    assert comparison["planner_only"] and comparison["validated"]
    bad = comparison["coverage_removed"]
    assert bad["planner_only"] and not bad["validated"]
    assert "COVERAGE_REPLAY_MISMATCH" in bad["codes"]
    normalized = full["normalization"]
    assert normalized["with"]["requirements"] > normalized["without"]["requirements"]
    assert normalized["with"]["native"] == normalized["without"]["native"]


def test_frozen_pool_is_not_family_completion(bundle):
    row = capture(bundle, "M32-r1", "row", limit=1)
    frozen = capture(bundle, "M32-r1", "fixed", limit=1, trace=encode(row["trace"]))
    assert row["observed"]["decisions"] == [["F-LEVEL", "LEVEL-A.1"]]
    assert row["trace"]["raw_revision_ids"] == frozen["pool"]
    assert row["obligations"] == frozen["obligations"]
    assert row["trace_hash"] == frozen["trace_hash"]
    assert frozen["missing"] == ["LEVEL-A.1"]
    assert not frozen["observed"]["decisions"]
    assert not frozen["observed"]["complete"]
    assert not frozen["observed"]["approval_eligible"]
    assert set(frozen["observed"]["checked"]) <= set(frozen["pool"])


def test_unexpected_input_is_not_passed_to_worker(bundle, tmp_path):
    with pytest.raises(ValueError):
        capture(bundle, "../knowledge", "function", limit=20)
    with pytest.raises(ValueError):
        capture(bundle, "M32-r1", "fixed", limit=20, trace=b"{}")


def test_separate_advice_arm_has_no_effect_without_an_applicable_packet(bundle):
    from evals.runners.advisory import verify_pair

    name = "M33-r1"
    baseline = capture(bundle, name, "function", limit=1, audit=False)
    assisted = capture(bundle, name, "function", limit=1, audit=False, advice=True)
    pair = verify_pair(baseline, assisted)
    assert pair["status"] == "NO_COMPARISON"
    assert pair["usage"]["calls"] == 0
    assert not pair["changed"]
    assert pair["packet"] is None
    with pytest.raises(ValueError):
        verify_pair(baseline, dict(assisted, decision_hash="sha256:" + "0" * 64))
    assisted["advice"]["usage"]["calls"] = 1
    with pytest.raises(ValueError):
        verify_pair(baseline, assisted)
    with pytest.raises(ValueError):
        capture(bundle, name, "hybrid", limit=1, advice=True)


def test_disabled_and_live_profiles_are_disjoint():
    from evals.runners.advisory import validate_usage

    with pytest.raises(ValueError):
        validate_usage(dict(mode="fake", calls=1), None)
