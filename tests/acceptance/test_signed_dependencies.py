"""Check negative claims against the registered FOLLOW.1 dependency on native orders."""

from copy import deepcopy

import pytest

from evals.runners.acquire import capture
from evals.runners.decision_inventory import verify_decision_inventory
from evals.runners.freeze import materialize
from evals.runners.observations import inspect_audit, verify_observations
from evals.runners.records import _identifier, key
from evals.runners.references import encode, read_json
from synthetic.renderers.review import COUNT, append_order
from tests.acceptance.test_decision_inventory import _reseal

CODE = "DEPENDENCY_CONFLICT"
CALL = "FUNCTION F-CALL REQUIRED\nSET count_once = TRUE\nSET mode = "
ABSENT = "FUNCTION F-LAMP ABSENT"


@pytest.fixture(scope="module")
def observe(tmp_path_factory):
    folder = tmp_path_factory.mktemp("signed") / "inputs"
    materialize("development", folder)
    manifest = folder / "manifest.json"
    inventory = read_json(manifest.read_bytes())

    def run(name, *, call=CALL + "announced", lamp=None, signed=False):
        tables = {"logic": [{"A": "Stop request", "B": call}]}
        if lamp:
            tables["logic"].append({"A": lamp[0], "B": lamp[1]})
        if signed:
            tables["trim"] = [{"A": "Call lamp", "B": False, "D": "trim desk"}]
        append_order(folder, name, tables, inventory["files"])
        manifest.write_bytes(encode(inventory))
        return capture(folder, name, "function", limit=20, audit=True)

    return run


def _replace_refs(receipt, issue, refs):
    """Keep every digest and issue copy consistent while changing one conflict."""
    wrong = deepcopy(receipt)
    source = wrong["source"]
    order, report = source["order"], source["report"]
    scope = issue["scope"]
    code, target = issue["code"], issue["resolution_target"]
    refs = sorted(refs)
    identity = (
        key([code, scope, target, refs])
        if scope == "mica"
        else _identifier(code, scope, target, refs)
    )
    for layer in (source["plan"], source["decision"]["payload"], report):
        [item] = [i for i in layer["issues"] if i["issue_id"] == issue["issue_id"]]
        item.update(evidence_ids=refs, issue_id=identity)
        layer["issues"].sort(key=lambda i: i["issue_id"])
    wrong["targets"][identity] = wrong["targets"].pop(issue["issue_id"])
    wrong["observed"]["issues"] = [
        dict(code=i["code"], target=i["resolution_target"], severity=i["severity"])
        for i in report["issues"]
    ]
    # No selected revisions or active edges remain in these rejected orders.
    retained = {doc["document_id"] for doc in order["source_documents"]}
    retained.update(r["requirement_id"] for r in order["requirements"])
    for record in order["demand_evidence"] + report["issues"]:
        retained.update(record["evidence_ids"])
    report["evidence_ids"] = sorted(retained)
    _reseal(wrong)
    return wrong


@pytest.mark.parametrize(
    "name,lamp,signed,excluded",
    [
        ("signed", ("Call lamp", ABSENT), True, True),
        ("partial", ("F-LAMP", "SET steady_supply = FALSE"), True, False),
        ("domains", ("Call lamp", ABSENT + "\nSET steady_supply = TRUE"), False, False),
    ],
)
def test_activated_rule_preserves_the_exact_native_negative(observe, name, lamp, signed, excluded):
    receipt = observe(name, lamp=lamp, signed=signed)
    source = receipt["source"]
    order, plan = source["order"], source["plan"]
    [branch] = plan["rejected_branches"]
    assert branch["choices"] == [dict(function_id="F-CALL", config_revision_id="SEND.1")]
    assert branch["reasons"] == [CODE] and not plan["selections"]
    [root] = [r for r in order["root_demands"] if r["function_id"] == "F-LAMP"]
    assert root["demand_state"] == ("NOT_REQUIRED" if excluded else "UNDETERMINED")
    [negative] = [d for d in order["demand_evidence"] if d["function_id"] == "F-LAMP"]
    [fact] = [f for f in order["facts"] if f["property"] == "count_once"]
    [rule] = source["knowledge"]["contents"]["rules"]["rules"]
    assert rule["rule_revision_id"] == "FOLLOW.1" and fact["value"] is True
    proof = {
        rule["source_block_id"],
        _identifier("RULE-FACT", "mica", fact["fact_id"]),
        *fact["assertion_ids"],
    }
    evidence = {"FOLLOW.1", *proof, *negative["evidence_ids"]}
    if excluded:
        evidence.add("F-LAMP")
    snapshot = order["order_snapshot_id"]
    conflicts = [i for i in plan["issues"] if i["code"] == CODE]
    [issue] = [i for i in conflicts if i["scope"] == snapshot]
    assert issue["evidence_ids"] == sorted(evidence)
    assert issue["issue_id"] == _identifier(CODE, snapshot, "F-LAMP", sorted(evidence))
    if name == "domains":
        [domain] = [i for i in conflicts if i["scope"] == "mica"]
        assert proof < set(domain["evidence_ids"])
        assert "FOLLOW.1" not in domain["evidence_ids"]
        assert set(domain["evidence_ids"]).isdisjoint(negative["evidence_ids"])
    verify_observations(receipt)
    inspect_audit(receipt)

    for refs in [
        {"F-LAMP"},
        evidence | {"F-TAG"},
        *(evidence - {ref} for ref in sorted(evidence)),
    ]:
        with pytest.raises(ValueError, match="Unsubstantiated dependency conflict"):
            verify_observations(_replace_refs(receipt, issue, refs))
    if name == "domains":
        mixed = {*domain["evidence_ids"], "FOLLOW.1"}
        with pytest.raises(ValueError, match="Unsubstantiated dependency conflict"):
            verify_observations(_replace_refs(receipt, domain, mixed))


@pytest.mark.parametrize("name,call", [("inactive", CALL + "local"), ("alternative", COUNT)])
def test_local_counter_does_not_inherit_a_dependency_conflict(observe, name, call):
    receipt = observe(name, call=call, lamp=("Call lamp", ABSENT), signed=True)
    source = receipt["source"]
    plan = source["plan"]
    assert plan["selections"] == {"F-CALL": "STORE.1"}
    assert not plan["dependency_edges"]
    if name == "alternative":
        [rejected] = plan["rejected_branches"]
        assert rejected["choices"] == [dict(function_id="F-CALL", config_revision_id="SEND.1")]
        assert rejected["reasons"] == [CODE]
    else:
        assert not plan["rejected_branches"]
    for layer in (plan, source["report"]):
        assert not any(i["code"] == CODE for i in layer["issues"])
    verify_observations(receipt)


@pytest.mark.parametrize("disputed", [False, True])
def test_silence_and_disputed_claims_are_not_pending_negatives(observe, disputed):
    lamp = ("Call lamp", ABSENT + "\nFUNCTION F-LAMP REQUIRED") if disputed else None
    receipt = observe("disputed" if disputed else "silent", lamp=lamp)
    source = receipt["source"]
    [root] = [r for r in source["order"]["root_demands"] if r["function_id"] == "F-LAMP"]
    assert root["resolution"] == ("CONFLICT" if disputed else "NEEDS_EVIDENCE")
    [branch] = source["plan"]["rejected_branches"]
    assert branch["choices"] == [dict(function_id="F-CALL", config_revision_id="SEND.1")]
    assert CODE not in branch["reasons"]
    verify_observations(receipt)


def test_composition_conflict_precedes_search_and_must_be_inherited(observe):
    request = (
        "Powered and initially idle, count on the press edge and light the lamp within 12 ms. "
        "Hold until ACK, then clear within 12 ms. Input edges are at least 30 ms apart."
    )
    receipt = observe("participant", call=request, lamp=("Call lamp", ABSENT))
    source = receipt["source"]
    assert source["plan"]["search"]["nodes_visited"] == 0
    [conflict] = [i for i in source["preparation"]["issues"] if i["code"] == CODE]
    assert "RELAY.1" in conflict["evidence_ids"]
    verify_observations(receipt)
    inspect_audit(receipt)
    for stage in ("plan", "report"):
        wrong = deepcopy(receipt)
        wrong["source"][stage]["issues"].remove(conflict)
        _reseal(wrong)
        with pytest.raises(ValueError, match="Unsubstantiated dependency conflict"):
            verify_decision_inventory(wrong)
