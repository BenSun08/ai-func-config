"""Mica v1 measurement of competing row identities and conditional signal use."""

from copy import deepcopy

import pytest

from evals.runners.acquire import capture
from evals.runners.composition_evidence import representatives
from evals.runners.decision_inventory import verify_decision_inventory
from evals.runners.freeze import materialize
from evals.runners.link_evidence import verify_links
from evals.runners.native_evidence import _cells
from evals.runners.observations import inspect_audit, verify_observations
from evals.runners.references import encode, read_json
from synthetic.renderers.review import COUNT, LAMP, append_order
from tests.acceptance.test_decision_inventory import _reseal
from tests.acceptance.test_signed_dependencies import _replace_refs

ANNOUNCED = "FUNCTION F-CALL REQUIRED\nSET count_once = TRUE\nSET mode = announced"


@pytest.fixture(scope="module")
def observe(tmp_path_factory):
    folder = tmp_path_factory.mktemp("competing") / "native"
    materialize("development", folder)
    manifest = folder / "manifest.json"
    inventory = read_json(manifest.read_bytes())

    def run(name, **tables):
        append_order(folder, name, tables, inventory["files"])
        manifest.write_bytes(encode(inventory))
        return capture(folder, name, "function", limit=20, audit=True)

    return run


@pytest.mark.parametrize(
    "label,third,pin,method,instances",
    [
        ("F-LEVEL", "F-LEVEL", "/", "COMPETING_IDENTITY_SCOPE", 3),
        ("F-LEVEL", "F-LEVEL", "MOON/P.2", "SCOPED_ENDPOINT", 2),
        ("Shelf dial", "F-LEVEL", "MOON/P.1", "REVIEWED_ALIAS", 2),
    ],
)
def test_a_structural_join_needs_the_whole_identity_group(
    observe, label, third, pin, method, instances
):
    pair = [{"A": label, "B": "MOON/P.1"} for _ in range(2)]
    receipt = observe(method.replace("_", "-"), pins=pair + [{"A": third, "B": pin}])
    order = receipt["source"]["order"]
    assert len(order["instances"]) == instances
    [edge] = [link for link in order["links"] if link["method"] == method]
    assert edge["disposition"] == ("UNCERTAIN" if instances == 3 else "ACCEPTED")
    verify_observations(receipt)
    inspect_audit(receipt)

    # Reuse the actual endpoints, original refs and link ID. The competing
    # possibility is the only difference from a conclusive structural match.
    cells = _cells(receipt)
    joined = representatives(order)
    rows = {a["subject_id"] for a in cells.values()}
    identities = {row: joined.get(row, row) for row in rows}
    if instances == 3:
        edge.update(method="SCOPED_ENDPOINT", disposition="ACCEPTED")
    else:
        edge.update(method="COMPETING_IDENTITY_SCOPE", disposition="UNCERTAIN")
    with pytest.raises(ValueError, match="Different current row proof"):
        verify_links(order, cells, identities)
    if instances == 3:
        edge.update(method=method, disposition="UNCERTAIN")
        edge["evidence_ids"].pop()
        with pytest.raises(ValueError, match="Different current row proof"):
            verify_links(order, cells, identities)


@pytest.mark.parametrize(
    "name,call,foreign,reason,owner",
    [
        ("both", COUNT, True, "UNKNOWN_REQUIRED_FIELD", None),
        ("different", COUNT, False, "UNKNOWN_REQUIRED_FIELD", None),
        ("strict", ANNOUNCED, True, "UNKNOWN_REQUIRED_FIELD", "FOLLOW.1"),
        ("local", COUNT, None, "RESOURCE_CONFLICT", None),
        ("shared", ANNOUNCED, None, "RESOURCE_CONFLICT", "CALL-EDGE"),
    ],
)
def test_no_implicit_rule_operand_or_shared_port(observe, name, call, foreign, reason, owner):
    rows = [{"A": "Stop request", "B": call}, {"A": "Call lamp", "B": LAMP}]
    if foreign is not None:
        rows.append({"A": "Route tag", "B": "SET count_once = " + str(foreign).upper()})
    receipt = observe(name, logic=rows)
    source = receipt["source"]
    plan = source["plan"]
    [branch] = plan["rejected_branches"]
    assert branch["affected_functions"] == [] and branch["reasons"] == [reason]
    assert not plan["dependency_edges"]
    if owner:
        assert not plan["selections"]
        [issue] = [i for i in plan["issues"] if i["resolution_target"] == owner]
        assert issue["code"] == reason
        if foreign is not None:
            assert issue["scope"] == "mica" and len(issue["evidence_ids"]) == 1
        else:
            assert {"SEND.1", "PULSE.1"} < set(issue["evidence_ids"])
    else:
        assert plan["selections"] == {"F-CALL": "STORE.1"}
        assert not {"FOLLOW.1", "CALL-EDGE"}.intersection(
            i["resolution_target"] for i in plan["issues"]
        )
    verify_observations(receipt)
    inspect_audit(receipt)

    wrong = deepcopy(receipt)
    wrong["source"]["plan"]["rejected_branches"][0]["affected_functions"] = ["F-CALL"]
    _reseal(wrong)
    with pytest.raises(ValueError, match="Different rejection path or reason"):
        verify_decision_inventory(wrong)
    if owner:
        # Replace a real citation and rebind every issue digest. Test the
        # cause of the failure after both the plan and the report agree.
        refs = set(issue["evidence_ids"])
        foreign_ref = source["order"]["source_blocks"][0]["block_id"]
        assert foreign_ref not in refs
        assert len(refs) == (1 if owner == "FOLLOW.1" else 10)
        for removed in sorted(refs):
            swapped = (refs - {removed}) | {foreign_ref}
            with pytest.raises(ValueError, match="Unaccounted family disposition"):
                verify_observations(_replace_refs(receipt, issue, swapped))
        for layer in (plan, source["decision"]["payload"], source["report"]):
            for item in layer["issues"]:
                if item["resolution_target"] == owner:
                    item["message"] = "Unrelated blockage."
        _reseal(receipt)
        with pytest.raises(ValueError, match="Unaccounted family disposition"):
            verify_observations(receipt)


@pytest.mark.parametrize("foreign", [False, True])
def test_only_a_bound_rule_and_joint_permission_can_share_a_signal(observe, foreign):
    from tests.acceptance.test_composition_disposition import _REQUEST, _WIRE

    rows = [{"A": "Stop request", "B": _REQUEST}, {"A": "Call lamp", "B": LAMP}]
    if foreign:
        rows.append({"A": "Route tag", "B": "SET count_once = TRUE"})
    receipt = observe("relay" + str(foreign), logic=rows, pins=_WIRE)
    source = receipt["source"]
    assert len(source["preparation"]["allocations"]) == 4
    plan = source["plan"]
    if foreign:
        assert not plan["selections"]
        [issue] = [i for i in plan["issues"] if i["scope"] == "mica"]
        assert issue["code"] == "UNKNOWN_REQUIRED_FIELD"
    else:
        assert plan["selections"] == {"F-CALL": "SEND.1", "F-LAMP": "PULSE.1"}
        assert {e["origin"] for e in plan["dependency_edges"]} == {"RULE", "COMPOSITION"}
    verify_observations(receipt)
    inspect_audit(receipt)


@pytest.mark.parametrize("choose_local", [True, False])
def test_shared_port_and_unknown_guard_are_both_visible_on_one_prefix(observe, choose_local):
    rows = [
        {"A": "Stop request", "B": COUNT if choose_local else ANNOUNCED},
        {"A": "Call lamp", "B": "FUNCTION F-LAMP REQUIRED\n" + LAMP},
        {"A": "Route tag", "B": "SET count_once = FALSE"},
    ]
    receipt = observe("overlap" + str(choose_local), logic=rows)
    plan = receipt["source"]["plan"]
    [branch] = plan["rejected_branches"]
    # With only one candidate on each side, the parent is visited
    # first. The unmet guard then stops the branch before the port pair.
    if choose_local:
        assert branch["reasons"] == ["RESOURCE_CONFLICT", "UNKNOWN_REQUIRED_FIELD"]
        assert [c["config_revision_id"] for c in branch["choices"]] == ["PULSE.1", "SEND.1"]
    else:
        assert branch["reasons"] == ["UNKNOWN_REQUIRED_FIELD"]
        assert [c["config_revision_id"] for c in branch["choices"]] == ["SEND.1"]
    assert branch["affected_functions"] == []
    expected = {"F-CALL": "STORE.1", "F-LAMP": "PULSE.1"} if choose_local else {}
    assert plan["selections"] == expected
    problems = {i["resolution_target"] for i in plan["issues"]}
    assert problems & {"CALL-EDGE", "FOLLOW.1"} == (set() if choose_local else {"FOLLOW.1"})
    verify_observations(receipt)
    inspect_audit(receipt)
    for missed in branch["reasons"]:
        wrong = deepcopy(receipt)
        wrong["source"]["plan"]["rejected_branches"][0]["reasons"].remove(missed)
        _reseal(wrong)
        with pytest.raises(ValueError, match="Different rejection path or reason"):
            verify_decision_inventory(wrong)
