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


def test_only_conflicts_from_visited_paths_without_a_winner_reach_the_report(
    development_bundle, tmp_path, monkeypatch
):
    from copy import deepcopy

    from evals.runners.acquire import capture
    from evals.runners.comparison import measure
    from evals.runners.decision_inventory import verify_decision_inventory
    from evals.runners.observations import inspect_audit
    from evals.runners.references import scoring_references
    from evals.runners.study import software
    from tests.acceptance.development_pins import development_inputs
    from tests.acceptance.test_native_clauses import _inject

    name = "M41-r1"
    pins = development_inputs(development_bundle, tmp_path, software("c" * 40))[name]
    ref = scoring_references("development")[name]

    def timeout(visits):
        with monkeypatch.context() as fault:
            _inject(
                tmp_path,
                fault,
                f"""
from busconfig.selection import planner
ticks = iter([0.0] + [0.01] * {2 * visits - 1} + [30.01])
planner.monotonic = lambda: next(ticks)
""",
            )
            record = capture(development_bundle, name, "function", limit=pins["k"])
        assert record["usage"]["nodes"] == visits and record["usage"]["search_exhausted"]
        return record

    record = timeout(3)
    source = record["source"]
    code = "DEPENDENCY_CONFLICT"
    [conflict] = [i for i in source["plan"]["issues"] if i["code"] == code]
    target = conflict["resolution_target"]
    refs = conflict["evidence_ids"]
    assert target == "F-LAMP" and len(refs) == 11 and conflict["scope"] == "mica"
    assert conflict["issue_id"] == key([code, "mica", target, refs])
    assert not measure(pins, record, "audit", ref)["correct"]
    assert code in inspect_audit(record)[1]["codes"]

    def altered(original, new):
        wrong = deepcopy(original)
        s = wrong["source"]
        for layer in (s["plan"], s["decision"]["payload"], s["report"]):
            layer["issues"] = [i for i in layer["issues"] if i["code"] != code]
            if new:
                layer["issues"].append(new)
            layer["issues"].sort(key=lambda i: i["issue_id"])
        wrong["targets"].pop(conflict["issue_id"], None)
        if new:
            wrong["targets"][new["issue_id"]] = [code, new["resolution_target"]]
        wrong["observed"]["issues"] = [
            dict(code=i["code"], target=i["resolution_target"], severity=i["severity"])
            for i in s["report"]["issues"]
        ]
        inventory._reseal(wrong)
        return wrong

    snapshot = source["order"]["order_snapshot_id"]
    for replacement in [
        None,
        dict(
            conflict,
            scope=snapshot,
            evidence_ids=[],
            issue_id=_identifier(code, snapshot, target, []),
        ),
        dict(conflict, issue_id=_identifier(code, "mica", target, refs)),
        dict(conflict, resolution_target="F-TAG", issue_id=key([code, "mica", "F-TAG", refs])),
        dict(conflict, message="Other conflict"),
        *(
            dict(conflict, evidence_ids=other, issue_id=key([code, "mica", target, other]))
            for other in (
                [],
                refs[1:],
                refs[:-1],
                sorted([*refs, "F-TAG"]),
                [x for x in refs if not x.startswith("CHECK-")],
                [x for x in refs if not x.startswith("RULE-FACT-")],
            )
        ),
    ]:
        modified = altered(record, replacement)
        with pytest.raises(ValueError, match="Unsubstantiated dependency conflict"):
            verify_decision_inventory(modified)
        with pytest.raises(ValueError):
            verify_observations(modified)

    # Before the failed branch, or with the STORE.1 witness, no final rule blocker.
    for visits in (2, 4):
        other = timeout(visits)
        assert not measure(pins, other, "audit", ref)["correct"]
        assert code not in inspect_audit(other)[1]["codes"]
        with pytest.raises(ValueError, match="Unsubstantiated dependency conflict"):
            verify_decision_inventory(altered(other, conflict))
