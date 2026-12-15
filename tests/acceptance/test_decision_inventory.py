"""Resealing an automatic result must not redefine its revision or function inventory."""

from copy import deepcopy
from functools import cache
from uuid import NAMESPACE_URL, uuid5

import pytest

from evals.runners.acquire import capture
from evals.runners.comparison import measure
from evals.runners.observations import verify_observations
from evals.runners.records import key
from evals.runners.references import encode, scoring_references
from evals.runners.study import _execute_arm, inputs, software
from tests.acceptance import test_evaluation_capture
from tests.acceptance.test_observed_integrity import _seal_report, _seal_trace

development_bundle = test_evaluation_capture.bundle


@pytest.fixture(scope="module")
def draft(development_bundle):
    @cache
    def original(name, arm):
        trace = encode(original(name, "row")["trace"]) if arm == "fixed" else None
        receipt = capture(development_bundle, name, arm, limit=1, audit=False, trace=trace)
        verify_observations(receipt)
        return receipt

    def copy(name, arm="hybrid"):
        return deepcopy(original(name, arm))

    return copy


def _reseal(record):
    source = record["source"]
    decision, plan, report = (source[k] for k in ("decision", "plan", "report"))
    record["plan_hash"] = key(plan)
    payload = decision["payload"]
    digest = key(payload)
    record["decision_hash"] = report["payload_hash"] = decision["payload_hash"] = digest
    decision["decision_revision_id"] = report["decision_revision_id"] = str(
        uuid5(NAMESPACE_URL, digest)
    )
    _seal_report(report)
    record["report_hash"] = report["report_hash"]


def _change_assessment(record, owner, **changes):
    source = record["source"]
    plan = source["plan"]
    for obj in (plan, source["decision"]["payload"]):
        row = next(a for a in obj["assessments"] if a["function_id"] == owner)
        row.update(changes)
    record["observed"]["assessments"][owner] = [row["demand_state"], row["resolution"]]
    plan["search"]["unresolved_function_ids"] = sorted(
        a["function_id"]
        for a in plan["assessments"]
        if a["resolution"] not in {"EXCLUDED", "PROPOSED"}
    )
    _reseal(record)


@pytest.mark.parametrize("name", ["E01", "complete"])
@pytest.mark.parametrize(
    "changes",
    [
        dict(preferred_config_revision_id="LEVEL-B.1"),
        dict(preferred_config_revision_id=None),
        dict(candidate_revision_ids=[]),
        dict(candidate_revision_ids=["PULSE.1"]),
        dict(candidate_revision_ids=["LEVEL-A.1"]),
        dict(candidate_revision_ids=["LEVEL-A.1", "LEVEL-A.1"]),
        dict(unresolved_questions=["Choose again"]),
        dict(resolution="NEEDS_EVIDENCE"),
        dict(demand_state="UNDETERMINED"),
    ],
)
def test_resealed_preference_and_candidates_follow_all_actual_assessments(draft, name, changes):
    record = draft(name)
    assert record["observed"]["decisions"] == [["F-LEVEL", "LEVEL-A.1"]]
    assert record["observed"]["approval_eligible"] is (name == "complete")
    _change_assessment(record, "F-LEVEL", **changes)
    with pytest.raises(ValueError):
        verify_observations(record)


@pytest.mark.parametrize(
    ("name", "owner", "changes"),
    [
        ("E01", "F-LAMP", dict(candidate_revision_ids=["PULSE.1"])),
        ("E01", "F-LAMP", dict(unresolved_questions=[])),
        ("E01", "F-LAMP", dict(unresolved_questions=["Confirm whether F-CALL is required."])),
        ("E01", "F-LAMP", dict(demand_state="NOT_REQUIRED", resolution="EXCLUDED")),
        ("complete", "F-LAMP", dict(unresolved_questions=["Another question"])),
        ("M34-r1", "F-TAG", dict(preferred_config_revision_id="INK.1")),
        ("M39-r1", "F-TAG", dict(resolution="CONFLICT")),
        ("M39-r1", "F-TAG", dict(unresolved_questions=[])),
        ("M40-r1", "F-LAMP", dict(demand_state="UNDETERMINED")),
        ("M40-r1", "F-LAMP", dict(preferred_config_revision_id="DC.1")),
        ("E19", "F-LEVEL", dict(resolution="NEEDS_EVIDENCE")),
        ("E19", "F-LEVEL", dict(unresolved_questions=[])),
    ],
)
def test_open_excluded_and_joint_functions_keep_their_disposition(draft, name, owner, changes):
    record = draft(name)
    _change_assessment(record, owner, **changes)
    with pytest.raises(ValueError):
        verify_observations(record)


def test_unassessed_family_member_cannot_enter_fixed_pool_inventory(draft):
    record = draft("M32-r1", "fixed")
    assert record["missing"] == ["LEVEL-A.1"]
    assert not record["observed"]["complete"]
    _change_assessment(record, "F-LEVEL", candidate_revision_ids=record["families"]["F-LEVEL"])
    with pytest.raises(ValueError):
        verify_observations(record)


@pytest.mark.parametrize(
    ("where", "changes"),
    [
        ("payload", dict(input_generation=-7)),
        ("payload", dict(input_generation=1)),
        ("payload", dict(input_generation=False)),
        ("payload", dict(input_generation=0.0)),
        ("payload", dict(parent_revision_id="7edb9874-f09c-4763-bde9-5beb5378dfdb")),
        ("payload", dict(schema_version="1.1")),
        ("payload", dict(approval_eligible=True)),
        ("decision", dict(schema_version="2.0")),
        ("decision", dict(parent_revision_id="other-revision")),
        ("plan", dict(schema_version="2.0")),
        ("report", dict(schema_version="2.0")),
    ],
)
def test_offline_initial_revision_cannot_claim_other_identity_or_approval(draft, where, changes):
    record = draft("complete")
    source = record["source"]
    obj = source["decision"]["payload"] if where == "payload" else source[where]
    obj.update(changes)
    _reseal(record)
    with pytest.raises(ValueError):
        verify_observations(record)


@pytest.mark.parametrize("change", ["omit", "repeat", "catalog", "basis", "review", "owner"])
def test_signed_exclusion_requires_complete_unreviewed_roots(draft, change):
    record = draft("M33-r1", "function")
    source = record["source"]
    order = source["order"]
    roots = order["root_demands"]
    assert not source["preparation"]["packets"]
    if change == "omit":
        roots.pop(0)
    elif change == "repeat":
        roots.append(roots[0])
    elif change == "catalog":
        order["context"]["catalog_function_ids"].pop()
    elif change == "basis":
        order["demand_evidence"][0]["policy_id"] = None
    elif change == "review":
        order["context"]["review"] = {}
    else:
        next(r for r in roots if r["function_id"] == "F-TAG").update(
            demand_state="UNDETERMINED", resolution="NEEDS_EVIDENCE"
        )
    record["obligations"]["root"] = key(roots)
    record["order_hash"] = record["trace"]["order_content_hash"] = key(order)
    for obj in (source["preparation"], source["plan"]):
        obj["order_content_hash"] = record["order_hash"]
    _seal_trace(record)
    with pytest.raises(ValueError):
        verify_observations(record)


@pytest.fixture(scope="module")
def passive(development_bundle):
    name = "M42-r2"
    setup = inputs("development", development_bundle, development_bundle.parent, software("b" * 40))
    pins, reference = setup[name], scoring_references("development")[name]

    @cache
    def original(arm):
        previous = {"row": original("row")} if arm == "fixed" else {}
        receipt = _execute_arm(development_bundle, pins, arm, previous, capture)
        measure(pins, receipt, arm, reference)
        return receipt

    def copy(arm):
        return pins, deepcopy(original(arm)), reference

    return copy


@pytest.mark.parametrize(
    "arm", ["hybrid", "row", "function", "fixed", "audit", "rules", "attributes"]
)
def test_inactive_dependency_is_still_prepared_before_a_choice(passive, arm):
    pins, record, reference = passive(arm)
    source, observed = record["source"], record["observed"]
    plan, prep = source["plan"], source["preparation"]
    assert not plan["dependency_edges"] and not prep["allocations"]
    assert record["trace"]["confirmed_function_ids"] == ["F-CALL"]
    packet = prep["packets"].pop("F-LAMP")
    prep["assessments"].pop(key(packet["context"]))
    prep["completeness"]["supported_regions"].remove("F-LAMP")
    for revision in record["families"].pop("F-LAMP"):
        observed["checked"].remove(revision)
        observed["checks"].pop(revision)
        plan["search"]["searched_revision_ids"].remove(revision)
    checks = [c for a in observed["checks"].values() for c in a["checks"]]
    assert len(checks) < record["usage"]["candidate_checks"]
    record["usage"].update(
        candidate_checks=len(checks),
        unique_definitions=len(observed["checked"]),
        unique_retrieved=len(set(observed["checked"] + observed["raw"] + observed["expanded"])),
        incomplete_comparisons=sum(
            c["role"] == "REQUIRED_CONDITION" and c["result"] == "UNKNOWN" for c in checks
        ),
    )
    _seal_trace(record)
    _change_assessment(record, "F-LAMP", candidate_revision_ids=[])
    with pytest.raises(ValueError, match="reachable"):
        measure(pins, record, arm, reference)


@pytest.mark.parametrize("change", ["guard", "predicate", "parent", "packet", "template"])
def test_potential_obligations_must_come_from_the_pinned_catalog(passive, change):
    pins, record, reference = passive("hybrid")
    prep = record["source"]["preparation"]
    packet = prep["packets"]["F-CALL"]
    if change == "guard":
        prep["guards"].clear()
    elif change == "predicate":
        prep["guards"][0]["predicate"] = "false"
    elif change == "parent":
        prep["guards"][0]["config_revision_id"] = "STORE.1"
    else:
        field = "rules" if change == "packet" else "composition_templates"
        packet[field].clear()
        options = packet["candidates"]
        options[field].clear()
        options["material_hash"] = key({k: v for k, v in options.items() if k != "material_hash"})
        record["advisory_packet"] = key(packet)
    record["obligations"]["guards"] = key(prep["guards"])
    _seal_trace(record)
    with pytest.raises(ValueError):
        measure(pins, record, "hybrid", reference)


@pytest.mark.parametrize(
    "change", ["parent", "rule", "proof", "origin", "action", "condition", "assertions", "scope"]
)
def test_active_dependencies_require_the_selected_parent_and_cited_fact(draft, change):
    record = draft("M40-r1")
    plan = record["source"]["plan"]
    edge = next(e for e in plan["dependency_edges"] if e["origin"] == "RULE")
    (requirement,) = plan["active_derived_requirements"]
    if change == "parent":
        edge["source_function_id"] = "F-LEVEL"
    elif change == "rule":
        edge["rule_revision_id"] = "RELAY.1"
    elif change == "proof":
        edge["evidence_ids"].remove(requirement["source_assertion_ids"][0])
    elif change == "origin":
        edge["origin"] = "HISTORICAL"
    elif change == "action":
        requirement["action"] = requirement["action"].replace("SEND.1", "STORE.1")
    elif change == "condition":
        requirement["condition"] = requirement["condition"].replace("true", "false")
    elif change == "assertions":
        requirement["source_assertion_ids"].clear()
    else:
        requirement["scope"] = "another release"
    record["observed"]["dependencies"] = sorted(
        [e["source_function_id"], e["target_function_id"], e["rule_revision_id"]]
        for e in plan["dependency_edges"]
        if e["origin"] == "RULE"
    )
    _reseal(record)
    with pytest.raises(ValueError):
        verify_observations(record)
