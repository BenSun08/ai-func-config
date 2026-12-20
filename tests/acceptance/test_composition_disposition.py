"""A rejected joint request must retain its cause and only the relevant sources."""

from copy import deepcopy
from functools import cache

import pytest

from evals.runners import acquire
from evals.runners.disposition import verify_disposition
from evals.runners.freeze import materialize
from evals.runners.native_clauses import CALL_INTERFACE
from evals.runners.observations import verify_observations
from evals.runners.records import _identifier
from evals.runners.references import encode, read_json
from synthetic.renderers.review import append_order

_REQUEST = (
    "Powered and initially idle, count on the press edge and light the lamp within 12 ms. "
    "Hold until ACK, then clear within 12 ms. Input edges are at least 30 ms apart."
)
_WIRE = [{"A": "Call button and lamp", "B": CALL_INTERFACE}]


@pytest.fixture(scope="module")
def example(tmp_path_factory):
    folder = tmp_path_factory.mktemp("joint") / "inputs"
    materialize("development", folder)
    path = folder / "manifest.json"
    inventory = read_json(path.read_bytes())

    def add(name, text=_REQUEST, *, owner="Stop request", **tables):
        rows = [{"A": owner, "B": text}, *tables.pop("extra", [])]
        append_order(folder, name, {"logic": rows, **tables}, inventory["files"])

    add("wired", pins=_WIRE)
    add("missing")
    add("ambiguous", pins=[{"A": "Stop request", "B": CALL_INTERFACE}])
    add("excluded", pins=_WIRE, trim=[{"A": "Call lamp", "B": False, "D": "trim desk"}])
    add("opposed", pins=_WIRE, extra=[{"A": "Call lamp", "B": "FUNCTION F-LAMP ABSENT"}])
    add("owner", owner="F-LEVEL")
    add("repeated", _REQUEST + "\n" + _REQUEST, pins=_WIRE)
    add("clauses", "COMPOSE COUNT_AND_LIGHT CLAUSES emit,activate DOMAIN powered INTERFACE linked")
    add(
        "domain",
        "COMPOSE COUNT_AND_LIGHT CLAUSES activate,clear,count,emit DOMAIN powered INTERFACE linked",
    )
    path.write_bytes(encode(inventory))

    @cache
    def capture(name, policy="function", limit=20, trace=None):
        return acquire.capture(folder, name, policy, limit=limit, trace=trace, audit=False)

    return capture


@pytest.mark.parametrize("name", ["wired", "opposed"])
def test_fixed_pool_distinguishes_missing_choices_from_disputed_allocation(example, name):
    from tests.acceptance.test_decision_inventory import _reseal

    row = example(name, "row", 2)
    raw = encode(row["trace"])
    fixed = example(name, "fixed", 2, raw)
    assert encode(fixed["trace"]) == raw
    assert not fixed["source"]["report"]["approval_eligible"]
    assert not fixed["source"]["plan"]["search"]["complete"]
    assert fixed["pool"] and "REPLAY_ONLY" in {
        i["code"] for i in fixed["source"]["preparation"]["issues"]
    }
    verify_observations(row)
    verify_observations(fixed)
    if name == "wired":
        assert set(fixed["missing"]) == {"DC.1", "PULSE.1"} and fixed["usage"]["nodes"] > 0
        return
    assert not fixed["missing"] and fixed["usage"]["nodes"] == 0
    wrong = deepcopy(fixed)
    wrong["usage"]["nodes"] = wrong["source"]["plan"]["search"]["nodes_visited"] = 1
    _reseal(wrong)
    with pytest.raises(ValueError, match="Searched despite an unresolved prerequisite"):
        verify_observations(wrong)


def test_complete_interface_allocates_the_original_request(example):
    record = example("wired")
    assert len(record["source"]["preparation"]["allocations"]) == 4
    verify_observations(record)


@pytest.mark.parametrize(
    "name,reason",
    [
        ("missing", "Missing current interface evidence"),
        ("ambiguous", "Unresolved evidence in the composition scope"),
        ("excluded", "Excluded composition participant"),
        ("opposed", "Resolve the negative claim against this required participant."),
        ("owner", "Request is not assigned to a required participant"),
        ("repeated", "Missing unique order scope or selected participant"),
        ("clauses", "Unallocated or unmatched composition clause"),
        ("domain", "Unverified operating domain or interface assumptions"),
    ],
)
def test_refusal_matches_the_actual_composition_scope(example, name, reason):
    record = example(name)
    source = record["source"]
    assert not source["preparation"]["allocations"]
    assert not source["report"]["approval_eligible"]
    assert source["plan"]["search"]["nodes_visited"] == 0
    issues = [i for i in source["preparation"]["issues"] if i["message"] == reason]
    assert len(issues) == (2 if name == "repeated" else 1)
    verify_observations(record)


@pytest.mark.parametrize("name", ["excluded", "opposed", "missing", "repeated"])
@pytest.mark.parametrize("change", ["drop", "citation", "message", "extra"])
def test_composition_rejections_cannot_be_invented_or_omitted(example, name, change):
    record = deepcopy(example(name))
    verify_disposition(record)
    for stage in ("preparation", "plan", "report"):
        issues = record["source"][stage]["issues"]
        issue = next(
            i for i in issues if i["code"] in {"UNSUPPORTED_COMPOSITION", "DEPENDENCY_CONFLICT"}
        )
        if change == "drop":
            issues.remove(issue)
            continue
        if change == "extra":
            issue = deepcopy(issue)
            issues.append(issue)
            issue["resolution_target"] = "F-TAG"
        elif change == "citation":
            issue["evidence_ids"] = issue["evidence_ids"][1:]
        else:
            issue["message"] = "Missing or ambiguous released composition"
        issue["issue_id"] = _identifier(
            issue["code"], issue["scope"], issue["resolution_target"], issue["evidence_ids"]
        )
    with pytest.raises(ValueError, match="composition disposition"):
        verify_disposition(record)
