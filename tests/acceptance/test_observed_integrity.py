"""Resealed development receipts must still agree with their source records."""

from copy import deepcopy

import pytest

from evals.runners.acquire import capture
from evals.runners.comparison import compare, measure, signed
from evals.runners.freeze import materialize
from evals.runners.observations import inspect_audit, key
from evals.runners.references import digest, encode, scoring_references
from evals.runners.study import collect_case, inputs, software


@pytest.fixture(scope="module")
def records(tmp_path_factory):
    work = tmp_path_factory.mktemp("integrity")
    folder = work / "native"
    materialize("development", folder)
    pins = inputs("development", folder, work, software("b" * 40))
    refs = scoring_references("development")
    records = {}
    for name in ("complete", "M40-r1", "E01", "M32-r1", "M36-r1"):
        if name == "M36-r1":
            record = collect_case(folder, pins[name])
            compare(pins[name], record, refs[name])
        else:
            arm = "hybrid" if name in {"complete", "M40-r1"} else "audit"
            record = capture(
                folder,
                name,
                "function" if arm == "audit" else arm,
                limit=pins[name]["k"],
                audit=arm == "audit",
            )
            assert measure(pins[name], record, arm, refs[name])["correct"]
            if arm == "audit":
                inspect_audit(record)
        records[name] = pins[name], record, refs[name]
    return records


def _seal_trace(record):
    prep = record["source"]["preparation"]
    plan = record["source"]["plan"]
    prep["discovery_hash"] = record["trace_hash"] = key(record["trace"])
    record["row_hit_hash"] = key(record["trace"]["queries"])
    prep["preparation_hash"] = key({k: v for k, v in prep.items() if k != "preparation_hash"})
    plan["preparation_hash"] = record["preparation_hash"] = prep["preparation_hash"]
    record["plan_hash"] = key(plan)


def _seal_report(report):
    parts = [
        report["decision_revision_id"],
        report["payload_hash"],
        report["validator_version"],
        {c["check_id"]: c for c in report["checks"]},
        {i["issue_id"]: i for i in report["issues"]},
    ]
    report["report_id"] = "REPORT-" + digest(encode(parts))
    report["report_hash"] = key({k: v for k, v in report.items() if k != "report_hash"})


@pytest.mark.parametrize(
    "change", ["clear", "scope", "evidence", "duplicate", "tie", "optimal", "packet"]
)
def test_approved_plan_requires_the_recorded_coverage_and_unique_search(records, change):
    pins, record, ref = deepcopy(records["complete"])
    plan = record["source"]["plan"]
    claims = plan["coverage_claims"]
    if change == "clear":
        claims.clear()
    elif change == "scope":
        claims[0]["result"]["verification_scope"] = "another device"
    elif change == "evidence":
        claims[0]["result"]["evidence_ids"].pop()
    elif change == "duplicate":
        claims.append(claims[0])
    elif change == "tie":
        plan["best_plan_count"] = 2
    elif change == "optimal":
        plan["preference_optimal"] = False
    else:
        for packet in record["source"]["preparation"]["packets"].values():
            packet["assessments"].clear()
        record["advisory_packet"] = None
    _seal_trace(record)
    with pytest.raises(ValueError):
        measure(pins, record, "hybrid", ref)


@pytest.mark.parametrize("change", ["omit", "fail", "port", "operand", "evidence", "scope"])
def test_connected_coverage_requires_both_participants_and_each_port_check(records, change):
    pins, record, ref = deepcopy(records["M40-r1"])
    report = record["source"]["report"]
    assert not report["approval_eligible"]
    version = record["components"]["composition"]
    joint = [c for c in report["checks"] if c["comparator"] == version]
    traces = [c for c in joint if c["method"] == "EVENT_TRACE"]
    port = next(c for c in joint if c["method"] == "EXACT_FIELD")
    if change == "omit":
        report["checks"] = [c for c in report["checks"] if c not in joint]
    elif change == "fail":
        for c in traces:
            c["outcome"] = "FAIL"
    elif change == "port":
        report["checks"].remove(port)
    elif change == "operand":
        port["operands"]["candidate_value"] = ["another port"]
    elif change == "evidence":
        traces[0]["evidence_ids"].pop()
    else:
        traces[0]["verification_scope"] = "another trace"
    _seal_report(report)
    record["report_hash"] = report["report_hash"]
    record["observed"]["required_checks"] = [
        {k: c[k] for k in ("config_revision_id", "method", "outcome", "applicable", "evidence_ids")}
        for c in report["checks"]
        if c.get("decision_role", "REQUIRED_CONDITION") == "REQUIRED_CONDITION"
    ]
    with pytest.raises(ValueError):
        measure(pins, record, "hybrid", ref)


@pytest.mark.parametrize("change", ["row", "empty", "partial", "token", "lineage", "field"])
def test_same_row_replay_is_bound_to_native_queries_and_match_provenance(records, change):
    pins, pair, ref = deepcopy(records["M36-r1"])
    dropped = next(
        q["row_id"] for q in pair["row"]["trace"]["queries"] if q["document"]["role"] == "switches"
    )
    for arm, record in pair.items():
        if arm == "score":
            continue
        if change == "row":
            record["observed"]["query_rows"].remove(dropped)
        if arm not in {"row", "fixed"}:
            continue
        trace = record["trace"]
        if change == "row":
            trace["queries"] = [q for q in trace["queries"] if q["row_id"] != dropped]
            trace["scores"] = {"GLINT.1": 0, "SHADE.1": 2}
            record["usage"]["truncated_queries"] -= 1
            record["usage"]["row_queries" if arm == "row" else "replayed_queries"] -= 1
        elif change == "empty":
            for query in trace["queries"]:
                for hit in query["hits"]:
                    hit["matches"].clear()
        else:
            matches = next(
                h["matches"] for q in trace["queries"] for h in q["hits"] if len(h["matches"]) > 1
            )
            if change == "partial":
                matches.pop()
            else:
                field = {"token": "token", "field": "candidate_field", "lineage": "lineage_id"}[
                    change
                ]
                matches[0][field] = key(["unrelated"])
        _seal_trace(record)
    pair["score"]["result"] = signed(encode(pair["row"]["trace"]))
    if change == "row":
        assert pair["score"]["result"]["selections"] == {"F-BEACON": "SHADE.1"}
    with pytest.raises(ValueError):
        compare(pins, pair, ref)


@pytest.mark.parametrize("change", ["order", "checks", "scope", "evidence", "revision", "payload"])
def test_coverage_removal_is_the_same_order_with_only_the_claims_removed(records, change):
    _, record, _ = deepcopy(records["E01"])
    marginal = record["order_check"]
    other = records["M32-r1"][1]["order_check"]["removed_report"]
    gap = marginal["removed_report"]
    assert gap["decision_revision_id"] != record["source"]["decision"]["decision_revision_id"]
    mismatch = next(i for i in gap["issues"] if i["code"] == "COVERAGE_REPLAY_MISMATCH")
    if change == "order":
        marginal["removed_report"] = other
    elif change == "checks":
        gap["checks"] = other["checks"]
    elif change == "scope":
        mismatch["scope"] = "unrelated"
    elif change == "evidence":
        mismatch["evidence_ids"].clear()
    elif change == "revision":
        gap["decision_revision_id"] = other["decision_revision_id"]
    else:
        gap["payload_hash"] = other["payload_hash"]
    _seal_report(gap)
    with pytest.raises(ValueError):
        inspect_audit(record)


def test_hybrid_zero_hit_residual_is_still_a_required_query(tmp_path):
    from evals.runners.observations import verify_observations
    from evals.runners.references import read_json
    from synthetic.renderers.review import append_order

    folder = tmp_path / "native"
    materialize("development", folder)
    path = folder / "manifest.json"
    manifest = read_json(path.read_bytes())
    append_order(folder, "nohit", {"logic": [{"A": "ZXQ1", "B": "ZZQ99"}]}, manifest["files"])
    path.write_bytes(encode(manifest))
    record = capture(folder, "nohit", "hybrid", limit=1, audit=False)
    verify_observations(record)
    (query,) = record["trace"]["queries"]
    assert query["disposition"] == "ZERO_HITS"
    record["trace"]["queries"].clear()
    record["usage"].update(row_queries=0, zero_hits=0)
    _seal_trace(record)
    with pytest.raises(ValueError):
        verify_observations(record)
