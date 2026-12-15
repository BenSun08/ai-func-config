"""Recompute evidence on the first capture, including synchronized application mistakes."""

import pytest

from evals.runners.observations import verify_observations
from evals.runners.records import _identifier, key
from tests.acceptance import test_decision_inventory as inventory
from tests.acceptance.test_capture_origin import _seal_order
from tests.acceptance.test_observed_integrity import _refresh

development_bundle = inventory.development_bundle
draft = inventory.draft


@pytest.mark.parametrize(
    "change",
    ["relationship", "review_state", "method", "empty", "foreign", "one_row", "missing_alias"],
)
def test_each_reported_entity_pair_needs_its_own_current_source_proof(draft, change):
    r = draft("M32-r1")
    source = r["source"]
    order = source["order"]
    assert len(order["links"]) == 3
    target = order["links"][0]
    foreign = next(e for e in order["links"][1:] if e["evidence_ids"] != target["evidence_ids"])
    changes = dict(
        relationship={"relationship": "DIFFERENT_COMPONENT"},
        review_state={"review_state": "REJECTED"},
        method={"method": "EXACT_COMPONENT_ID"},
        empty={"evidence_ids": []},
        foreign={"evidence_ids": foreign["evidence_ids"]},
        one_row={"evidence_ids": target["evidence_ids"][:-1]},
        missing_alias={"evidence_ids": [v for v in target["evidence_ids"] if v.startswith("SRC-")]},
    )
    for layer in [order, *(p["context"] for p in source["preparation"]["packets"].values())]:
        for link in layer["links"]:
            if link["link_id"] == target["link_id"]:
                link.update(changes[change])
    _seal_order(r)
    inventory._reseal(r)
    with pytest.raises(ValueError):
        verify_observations(r)


@pytest.mark.parametrize("refs", [[], ["F-TAG"], ["F-BEACON"]])
def test_family_failure_evidence_is_required_even_when_the_explanation_code_is_unchanged(
    draft, refs
):
    r = draft("M37-r1")
    s = r["source"]
    p = s["plan"]
    [original] = p["issues"]
    assert (
        original["resolution_target"] == "F-BEACON" and original["code"] == "UNCOVERED_REQUIREMENT"
    )
    before = original["issue_id"]
    evidence = set(original["evidence_ids"])
    assert len(evidence) == 20
    after = _identifier(original["code"], original["scope"], original["resolution_target"], refs)
    for layer in (p, s["decision"]["payload"], s["report"]):
        [i] = [i for i in layer["issues"] if i["issue_id"] == before]
        i.update(issue_id=after, evidence_ids=refs)
    r["targets"][after] = r["targets"].pop(before)
    report = s["report"]
    report["evidence_ids"] = [v for v in report["evidence_ids"] if not v.startswith("CHECK-")]
    inventory._reseal(r)
    with pytest.raises(ValueError):
        verify_observations(r)


@pytest.mark.parametrize(
    "change",
    [
        "winner",
        "reason",
        "target",
        "unrelated",
        "empty",
        "prefix",
        "fewer",
        "more",
        "removed",
        "shortened",
        "reverse",
        "empty_leaf",
        "opposite",
        "duplicate",
    ],
)
def test_completed_search_accounts_for_the_winning_leaf_and_each_rejection(draft, change):
    r = draft("M41-r1")
    p = r["source"]["plan"]
    [branch] = p["rejected_branches"]
    assert branch["reasons"] == ["DEPENDENCY_CONFLICT"]
    assert p["selections"] == {"F-CALL": "STORE.1", "F-LAMP": "DC.1"}
    assert p["search"]["nodes_visited"] == 4
    if change == "winner":
        for c in branch["choices"]:
            c["config_revision_id"] = p["selections"][c["function_id"]]
    elif change in {"reason", "target", "unrelated", "empty"}:
        if change in {"reason", "unrelated"}:
            branch["reasons"] = ["MULTIPLE_CONFIGS_FOR_FUNCTION"]
        if change in {"target", "unrelated", "empty"}:
            branch["affected_functions"] = [] if change == "empty" else ["F-BEACON"]
    elif change == "prefix":
        branch["choices"].pop()
    elif change in {"fewer", "more", "removed", "shortened"}:
        if change in {"removed", "shortened"}:
            p["rejected_branches"] = []
        if change != "removed":
            p["search"]["nodes_visited"] = r["usage"]["nodes"] = 5 if change == "more" else 3
    elif change == "reverse":
        branch["choices"].reverse()
    elif change == "empty_leaf":
        branch["choices"] = []
    elif change == "opposite":
        branch["affected_functions"] = ["F-CALL"]
    else:
        branch["reasons"] *= 2
    inventory._reseal(r)
    with pytest.raises(ValueError):
        verify_observations(r)


@pytest.mark.parametrize("mode", ["empty", "foreign", "extra", "unsupported"])
def test_zero_choice_rejection_tracks_the_empty_family_and_actual_failed_checks(draft, mode):
    r = draft("M36-r1")
    [b] = r["source"]["plan"]["rejected_branches"]
    assert not b["choices"] and "SAME_FUNCTION_COMPOSITION_FORBIDDEN" in b["reasons"]
    if mode == "empty":
        b["affected_functions"] = []
    elif mode == "foreign":
        b["affected_functions"] = ["F-TAG"]
    elif mode == "extra":
        b["reasons"].append("UNKNOWN_REQUIRED_FIELD")
    else:
        b["reasons"] = ["UNCOVERED_REQUIREMENT"]
    inventory._reseal(r)
    with pytest.raises(ValueError):
        verify_observations(r)


@pytest.mark.parametrize("arm", ["function", "hybrid"])
def test_advisory_packet_cannot_move_a_different_alternative_to_the_front(draft, arm):
    r = draft("M42-r2", arm)
    packet = r["source"]["preparation"]["packets"]["F-CALL"]
    options = packet["candidates"]
    assert [v["config_revision_id"] for v in options["candidates"]] == ["SEND.1", "STORE.1"]
    options["candidates"].reverse()
    options["material_hash"] = key({k: v for k, v in options.items() if k != "material_hash"})
    _refresh(r)
    assert r["advisory_packet"] == key(packet)
    with pytest.raises(ValueError):
        verify_observations(r)


def test_failed_family_cannot_lose_its_disposition_from_every_layer(draft):
    r = draft("M37-r1")
    s = r["source"]
    p, report, obs = s["plan"], s["report"], r["observed"]
    [issue] = p["issues"]
    assert issue["code"] == "UNCOVERED_REQUIREMENT" and issue["resolution_target"] == "F-BEACON"
    p["issues"] = []
    s["decision"]["payload"]["issues"] = []
    report["issues"] = [i for i in report["issues"] if i != issue]
    r["targets"].pop(issue["issue_id"])
    obs["issues"] = [
        i for i in obs["issues"] if i["target"] != "F-BEACON" or i["code"] != issue["code"]
    ]
    report["evidence_ids"] = [v for v in report["evidence_ids"] if not v.startswith("CHECK-")]
    inventory._reseal(r)
    with pytest.raises(ValueError):
        verify_observations(r)


def test_uncovered_requirement_is_bound_to_its_own_assertions(draft):
    r = draft("M37-r1")
    report = r["source"]["report"]
    first, second = [
        i
        for i in report["issues"]
        if i["code"] == "UNCOVERED_REQUIREMENT" and i["resolution_target"].startswith("REQ-")
    ]
    assert first["evidence_ids"] != second["evidence_ids"]
    first["evidence_ids"], second["evidence_ids"] = second["evidence_ids"], first["evidence_ids"]
    for i in (first, second):
        ref = _identifier(i["code"], i["scope"], i["resolution_target"], i["evidence_ids"])
        r["targets"][ref] = r["targets"].pop(i["issue_id"])
        i["issue_id"] = ref
    inventory._reseal(r)
    with pytest.raises(ValueError):
        verify_observations(r)


def test_versionless_measurement_cannot_add_an_unregistered_link_policy(draft):
    record = draft("E01")
    record["source"]["order"]["context"]["link_policy"] = "other-policy"
    _seal_order(record)
    inventory._reseal(record)
    with pytest.raises(ValueError):
        verify_observations(record)


def test_advisory_replay_independently_checks_the_first_revision(draft):
    from evals.runners.advisory import _obligation

    record = draft("M42-r2", "function")
    assert _obligation(record)[0] == "SEND.1"
    packet = record["source"]["preparation"]["packets"]["F-CALL"]
    options = packet["candidates"]
    options["candidates"].reverse()
    options["material_hash"] = key({k: v for k, v in options.items() if k != "material_hash"})
    record["advisory_packet"] = key(packet)
    with pytest.raises(ValueError, match="candidate order"):
        _obligation(record)
