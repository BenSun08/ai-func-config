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


def test_real_hybrid_may_broaden_but_a_row_is_still_cut_off(tmp_path):
    from evals.runners.comparison import signed
    from evals.runners.observations import verify_observations
    from evals.runners.references import read_json
    from synthetic.renderers.review import append_order

    b = tmp_path / "native"
    materialize("development", b)
    m = read_json((b / "manifest.json").read_bytes())
    append_order(b, "alone", {"logic": [{"A": "Shelf", "B": "SEND.1 STORE.1 GLINT.1"}]}, m["files"])
    (b / "manifest.json").write_bytes(encode(m))
    for arm, limits, n in (("row", [1], 1), ("hybrid", [1, 100], 7)):
        obj = capture(b, "alone", arm, limit=1, audit=False)
        t = obj["trace"]
        assert [p["limit"] for p in t["queries"][0]["search"]["passes"]] == limits
        assert len(signed(encode(t))["pool"]) == n
        verify_observations(obj)
        t["queries"][0]["search"]["passes"][-1]["limit"] = 999
        from evals.runners.observations import _passes

        with pytest.raises(ValueError):
            _passes(t["queries"][0], t)


def test_original_checks_and_issue_targets_cannot_disappear(captures):
    import copy

    from evals.runners.observations import verify_observations

    for name in ("complete", "M40-r1"):
        r = copy.deepcopy(captures[name])
        verify_observations(r)
        assert len(r["observed"]["required_checks"]) > 1
        r["observed"]["required_checks"] = r["observed"]["required_checks"][:1]
        with pytest.raises(ValueError):
            verify_observations(r)
    with pytest.raises(ValueError):
        verify_observations(dict(captures["complete"], preparation_complete=False))
    with pytest.raises(ValueError):
        verify_observations(dict(captures["E19"], targets={}))


@pytest.mark.parametrize("field", ["unparsed", "planner_only", "validated"])
def test_audit_outcomes_must_follow_the_original_records(captures, field):
    import copy

    from evals.runners.observations import inspect_audit

    record = copy.deepcopy(captures["complete"])
    inspect_audit(record)
    if field == "unparsed":
        record["normalization"]["without"][field] = 99999
    else:
        for x in (record["order_check"], record["order_check"]["coverage_removed"]):
            x[field] = not x[field]
    with pytest.raises(ValueError):
        inspect_audit(record)


@pytest.fixture(scope="module")
def audit_sample(native_bundle):
    return capture(native_bundle, "E01", "function", limit=1, audit=True)


@pytest.mark.parametrize("arm", ["with", "without"])
@pytest.mark.parametrize("elapsed", [0, -1, True, 1.0, None])
def test_normalization_needs_positive_integer_nanoseconds(audit_sample, arm, elapsed):
    import copy

    from evals.runners.observations import inspect_audit

    record = copy.deepcopy(audit_sample)
    record["normalization"][arm]["elapsed_ns"] = elapsed
    with pytest.raises(ValueError, match="Invalid normalization clock"):
        inspect_audit(record)


def test_normalization_and_pipeline_share_one_process_clock(audit_sample):
    import copy

    from evals.runners.observations import inspect_audit

    record = copy.deepcopy(audit_sample)
    usage = record["usage"]
    samples = record["normalization"]
    elapsed = sum(samples[k]["elapsed_ns"] for k in ("with", "without"))
    usage["process_ns"] = usage["input_ns"] + usage["elapsed_ns"] + elapsed
    inspect_audit(record)
    usage["process_ns"] -= 1
    with pytest.raises(ValueError, match="Clock disagreement"):
        inspect_audit(record)


@pytest.fixture(scope="module")
def advice_baseline(native_bundle):
    return capture(native_bundle, "complete", "function", limit=20, audit=False)


@pytest.mark.parametrize(
    ("mutation", "reason"),
    [
        ("wrong coverage", "Wrong candidate coverage"),
        ("wrong target", "Unsupported proposal"),
        ("negative time", "Invalid paired clocks"),
    ],
)
def test_advice_summary_must_describe_the_compared_revision(advice_baseline, mutation, reason):
    # Deliberate negative control. No server, transport, or inference.
    import copy

    from evals.runners.advisory import COMPARE, SETTINGS, ModelClient, key, pin, verify_pair

    base = advice_baseline
    record = copy.deepcopy(base)
    usage = ModelClient(SETTINGS).report()
    req = record["source"]["preparation"]["packets"]["F-LEVEL"]["context"]["requirements"][0]
    coverage = [key(["LEVEL-A.1", req["requirement_id"]])]
    event = dict(
        attempt_id="a" * 32,
        request_id="b" * 32,
        packet_hash=base["advisory_packet"],
        rendered_hash="sha256:" + "c" * 64,
        trigger="INITIAL",
        model_revision=usage["model_revision"],
        contract=COMPARE.name,
        prompt_hash=key(COMPARE.prompt),
        schema_hash=key(COMPARE.output.model_json_schema()),
        elapsed_ms=3.0,
        sent=True,
        local_input=100,
        provider_input=100,
        provider_output=16,
        reserved_output=512,
        coverage=coverage,
        status="VALID_PROPOSAL",
    )
    usage.update(
        attempts=[event],
        elapsed_ms=3.0,
        calls=1,
        peak_input=100,
        peak_request=612,
        input_tokens=100,
        charged_tokens=612,
        provider_input=100,
        provider_output=16,
    )
    record["advice"] = dict(
        profile=pin(SETTINGS),
        usage=usage,
        status=event["status"],
        proposal="sha256:" + "d" * 64,
        suggestion=["LEVEL-A.1", "SUPPORT"],
        elapsed_ns=5_000_000,
    )
    assert verify_pair(base, record)["changed"] is False
    if mutation == "wrong coverage":
        event["coverage"] = ["irrelevant"]
    elif mutation == "wrong target":
        record["advice"]["suggestion"][0] = "LEVEL-D.1"
    else:
        record["usage"]["process_ns"] = -1
    with pytest.raises(ValueError, match=f"^{reason}$"):
        verify_pair(base, record)
