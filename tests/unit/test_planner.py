"""Global selection over prepared, independently supported alternatives."""

import pytest
from test_candidate_validation import reviewed
from test_order_interpretation import interpret, link, source
from test_retrieval import catalog, config

from busconfig.domain.contracts import AttributeSpec, SelectionPlan
from busconfig.domain.serialization import canonical_json
from busconfig.retrieval.evidence import prepare_assessments


def select(order, knowledge, *, preparation=None, **settings):
    from busconfig.selection.planner import SearchBudget, plan_selection

    if preparation is None:
        preparation = prepare_assessments(order, knowledge)
    result = plan_selection(order, preparation, knowledge, SearchBudget(**settings))
    assert SelectionPlan.model_validate_json(canonical_json(result)) == result
    return result


def codes(plan):
    return {i.code for i in plan.issues}


def inventory(plan):
    return {a.function_id: a for a in plan.assessments}


def test_preparation_issues_reach_plan(load_case, release):
    order = load_case("M42-r2")
    prep = prepare_assessments(order, release, limit=1)
    result = select(order, release, preparation=prep)
    assert "PREPARATION_LIMIT_REACHED" in codes(result)
    assert not result.search.complete and not result.search.budget_exhausted
    assert not result.preference_optimal
    assert result.preparation_hash == prep.preparation_hash
    assert not {"LIBRARY_GAP_CONFIRMED", "INFEASIBLE"} & codes(result)


def test_local_tie_resolved_globally(load_case, release):
    order = load_case("M41-r1")
    pre = prepare_assessments(order, release)
    assert {a.config_revision_id for a in pre.packets["F-CALL"].assessments if a.eligible} == {
        "STORE.1",
        "SEND.1",
    }
    plan = select(order, release, preparation=pre)
    assert dict(plan.selections) == {"F-CALL": "STORE.1", "F-LAMP": "DC.1"}
    assert plan.search.complete and plan.preference_optimal and plan.best_plan_count == 1
    assert any("DEPENDENCY_CONFLICT" in b.reasons for b in plan.rejected_branches)
    assert not plan.dependency_edges and not plan.active_derived_requirements
    assert not {"DEPENDENCY_CONFLICT", "AMBIGUOUS_CHOICE"} & codes(plan)


def test_two_global_solutions_require_review(load_case, release):
    plan = select(load_case("M39-r1"), release)
    assert not plan.selections and plan.search.complete and plan.best_plan_count == 2
    assert "AMBIGUOUS_CHOICE" in codes(plan)
    tag = inventory(plan)["F-TAG"]
    assert tag.resolution == "AMBIGUOUS_CHOICE" and tag.unresolved_questions
    assert tag.preferred_config_revision_id is None
    assert set(tag.candidate_revision_ids) >= {"WAX.1", "INK.2"}
    assert "F-TAG" in plan.search.unresolved_function_ids


def test_parent_replacement_removes_dependency(load_case, release):
    plan = select(load_case("M42-r2"), release)
    assert dict(plan.selections) == {"F-CALL": "STORE.1"}
    assert not plan.active_derived_requirements and not plan.dependency_edges
    assert inventory(plan)["F-LAMP"].demand_state == "UNDETERMINED"


@pytest.mark.parametrize("case", ["M35-r1", "M36-r1", "M37-r1"])
def test_complementary_alternatives_never_combined(case, load_case, release):
    plan = select(load_case(case), release)
    assert not plan.selections and plan.search.complete
    assert inventory(plan)["F-BEACON"].resolution == "CONFLICT"
    assert "UNCOVERED_REQUIREMENT" in codes(plan)
    if case != "M37-r1":
        assert "SAME_FUNCTION_COMPOSITION_FORBIDDEN" in codes(plan)
    assert "LIBRARY_GAP_CONFIRMED" not in codes(plan)


def test_released_composition_activates_derived_owner_and_covers_shared_request(load_case, release):
    order = load_case("M40-r1")
    plan = select(order, release)
    assert dict(plan.selections) == {"F-CALL": "SEND.1", "F-LAMP": "PULSE.1"}
    assert inventory(plan)["F-LAMP"].demand_state == "REQUIRED"
    assert "FOLLOW.1" in {e.rule_revision_id for e in plan.dependency_edges}
    assert plan.active_derived_requirements
    assert {
        c.config_revision_id
        for c in plan.coverage_claims
        if c.requirement_id == order.requirements[0].requirement_id and c.result.outcome == "PASS"
    } == {"SEND.1", "PULSE.1"}


def test_exclusion_and_unknown_never_create_a_slot(load_case, release):
    excluded = select(load_case("M33-r1"), release)
    unknown = select(load_case("M34-r1"), release)
    assert not excluded.selections and not unknown.selections
    assert inventory(excluded)["F-TAG"].resolution == "EXCLUDED"
    assert inventory(unknown)["F-TAG"].demand_state == "UNDETERMINED"
    assert inventory(unknown)["F-TAG"].unresolved_questions
    duplicate = select(load_case("M38-r1"), release)
    assert not duplicate.selections and "MULTIPLE_CONFIGS_FOR_FUNCTION" in codes(duplicate)


def test_budget_keeps_a_feasible_draft_without_claiming_optimality(load_case, release):
    plan = select(load_case("M39-r1"), release, max_nodes=2)
    assert len(plan.selections) == 1
    assert plan.search.nodes_visited == 2 and plan.search.budget_exhausted
    assert not plan.preference_optimal and not plan.search.complete
    assert "SEARCH_LIMIT_REACHED" in codes(plan)
    assert not {"LIBRARY_GAP_CONFIRMED", "NO_MATCH_FOUND"} & codes(plan)
    no_time = select(load_case("E01"), release, timeout_seconds=0)
    assert not no_time.selections and no_time.search.nodes_visited == 0
    assert no_time.search.budget_exhausted and "SEARCH_LIMIT_REACHED" in codes(no_time)


def resources_example(tmp_path, *, shared=False, arbitration=None, extra=False):
    from busconfig.domain.contracts import ResourceClaim

    owners = ("F-CALL", "F-LAMP")
    order = link(
        interpret(
            source(
                tmp_path,
                "drivers",
                [
                    {
                        "Item": owner,
                        "Text": f"FUNCTION {owner} REQUIRED\nSET duty = service\nSET lens = blue",
                    }
                    for owner in owners
                ],
            ),
            catalog=owners,
        )
    )
    revisions = []
    for ref, owner, output, lens in (
        ("C1", "F-CALL", "LOAM/P.1", "blue"),
        ("C2", "F-CALL", "LOAM/P.2", "red"),
        ("L1", "F-LAMP", "LOAM/P.1", "blue"),
    ):
        claim = ResourceClaim(
            resource_id=output,
            direction="INPUT" if shared else "OUTPUT",
            sharing="SHARED_INPUT" if shared else "ARBITRATED" if arbitration else "EXCLUSIVE",
            arbitration=arbitration,
            evidence_ids=("K-1",),
            material_action="FLASH" if extra and owner == "F-LAMP" else None,
        )
        revisions.append(
            config(ref, owner).model_copy(
                update={
                    "applicability": "always",
                    "source_block_ids": ("K-1",),
                    "resources": (claim,),
                    "conditions": (
                        AttributeSpec(attribute_code="duty"),
                        AttributeSpec(attribute_code="lens", decision_role="PREFERENCE"),
                    ),
                    "attributes": {
                        "configuration/duty": reviewed("service"),
                        "configuration/lens": reviewed(lens),
                    },
                }
            )
        )
    return order, catalog(revisions, *owners)


def test_hard_resource_conflict_beats_local_preference(tmp_path):
    order, knowledge = resources_example(tmp_path)
    plan = select(order, knowledge)
    assert dict(plan.selections) == {"F-CALL": "C2", "F-LAMP": "L1"}
    assert any("RESOURCE_CONFLICT" in b.reasons for b in plan.rejected_branches)
    assert plan.search.complete and plan.best_plan_count == 1
    assert plan.rejected_branches[0].choices[0].function_id == "F-LAMP"


@pytest.mark.parametrize("options", [{"shared": True}, {"arbitration": "COORDINATED.1"}])
def test_reviewed_sharing_permits_compatible_owners(tmp_path, options):
    order, knowledge = resources_example(tmp_path, **options)
    plan = select(order, knowledge)
    assert dict(plan.selections) == {"F-CALL": "C1", "F-LAMP": "L1"}
    assert plan.best_plan_count == 1 and plan.preference_optimal


def test_tied_branches_keep_only_the_justified_consensus(tmp_path):
    order, knowledge = resources_example(tmp_path, shared=True)
    a, b, c = knowledge.config_revisions
    revised = b.model_copy(update={"attributes": a.attributes})
    knowledge = knowledge.model_copy(update={"config_revisions": (a, revised, c)})
    plan = select(order, knowledge)
    assert dict(plan.selections) == {"F-LAMP": "L1"}
    assert inventory(plan)["F-CALL"].resolution == "AMBIGUOUS_CHOICE"
    assert plan.best_plan_count == 2


def test_preparation_cannot_be_reused_after_sources_or_catalog_change(load_case, release):
    result = prepare_assessments(load_case("E01"), release)
    with pytest.raises(ValueError, match="pinned"):
        select(load_case("M32-r1"), release, preparation=result)
    order = load_case("M41-r1")
    base = prepare_assessments(order, release)
    forged = base.model_copy(update={"packets": {}, "assessments": {}, "preparation_hash": None})
    plan = select(order, release, preparation=forged)
    assert not plan.selections and "MISSING_ASSESSMENT_CONTEXT" in codes(plan)
    assert not plan.search.complete


def test_repeated_planning_is_deterministic(load_case, release):
    order = load_case("M41-r1")
    preparation = prepare_assessments(order, release)
    first = select(order, release, preparation=preparation)
    assert canonical_json(first) == canonical_json(select(order, release, preparation=preparation))
    assert not {"LIBRARY_GAP_CONFIRMED", "INFEASIBLE"} & codes(first)


def test_native_conflicting_sources_are_not_reduced_to_missing_data(load_case, release):
    conflict = select(load_case("E19"), release)
    assert not conflict.selections
    assert inventory(conflict)["F-LEVEL"].resolution == "CONFLICT"
    assert "SOURCE_CONFLICT" in codes(conflict)
    unknown = select(load_case("M34-r1"), release)
    [finding] = [i for i in unknown.issues if i.code == "UNKNOWN_REQUIRED_FIELD"]
    assert finding.evidence_ids


def test_mismatched_arbitration_cannot_authorize_output_sharing(tmp_path):
    order, knowledge = resources_example(tmp_path, arbitration="TIME-SHARE.1")
    a, b, c = knowledge.config_revisions
    claim = c.resources[0].model_copy(update={"arbitration": "VOTE.1"})
    c = c.model_copy(update={"resources": (claim,)})
    result = select(order, knowledge.model_copy(update={"config_revisions": (a, b, c)}))
    assert dict(result.selections) == {"F-CALL": "C2", "F-LAMP": "L1"}


def test_incomplete_ownership_and_material_extra_action_are_blockers(tmp_path):
    order, knowledge = resources_example(tmp_path, extra=True)
    extra = select(order, knowledge)
    assert not extra.selections and "UNWANTED_SHARED_OUTPUT" in codes(extra)
    a, b, c = knowledge.config_revisions
    claim = c.resources[0].model_copy(update={"material_action": None, "evidence_ids": ("WRONG",)})
    c = c.model_copy(update={"resources": (claim,)})
    result = select(order, knowledge.model_copy(update={"config_revisions": (a, b, c)}))
    assert not result.selections and "UNVERIFIED_RESOURCE" in codes(result)


def test_no_approval_hint_when_search_stops_before_root(load_case, release):
    result = select(load_case("complete"), release, max_nodes=0)
    assert not result.selections and not result.search.complete
    assert result.search.budget_exhausted and result.search.nodes_visited == 0
    assert not result.preference_optimal and "SEARCH_LIMIT_REACHED" in codes(result)


@pytest.mark.parametrize("tamper", ["checks", "policy", "raw-hash"])
def test_rehashing_a_changed_preparation_cannot_certify_a_draft(load_case, release, tamper):
    order = load_case("complete")
    prep = prepare_assessments(order, release)
    packet = prep.packets["F-LEVEL"]
    key = packet.context.context_hash

    def change(a):
        if a.config_revision_id == "LEVEL-A.1":
            return a.model_copy(update={"evidence_sufficient": False})
        if a.config_revision_id == "LEVEL-D.1":
            checks = tuple(
                c.model_copy(update={"outcome": "PASS", "counterexample": None}) for c in a.checks
            )
            return a.model_copy(update={"evidence_sufficient": True, "checks": checks})
        return a

    altered = packet.model_copy(update={"assessments": tuple(map(change, packet.assessments))})
    edit = {
        "checks": {
            "packets": {"F-LEVEL": altered},
            "assessments": {key: tuple(map(change, prep.assessments[key]))},
        },
        "policy": {"policy": "row"},
        "raw-hash": {"discovery_hash": "sha256:" + "0" * 64},
    }[tamper]
    altered = prep.model_copy(update={**edit, "preparation_hash": None})
    result = select(order, release, preparation=altered)
    assert not result.selections and not result.search.complete and not result.preference_optimal
    assert "MISSING_ASSESSMENT_CONTEXT" in codes(result)


def test_exhausted_tie_retains_a_witness_without_final_ambiguity(tmp_path):
    from busconfig.validation.order import validate_order

    order, k = resources_example(tmp_path, shared=True)
    a, b, c = k.config_revisions
    best = a.model_copy(update={"config_revision_id": "C3", "configuration_id": "C3"})
    a = a.model_copy(update={"attributes": b.attributes})
    k = k.model_copy(update={"config_revisions": (a, b, c, best)})
    partial = select(order, k, max_nodes=4)
    assert partial.best_plan_count == 2 and partial.search.budget_exhausted
    assert dict(partial.selections) == {"F-CALL": "C1", "F-LAMP": "L1"}
    assert "AMBIGUOUS_CHOICE" not in codes(partial)
    assert not validate_order(order, partial, k).approval_eligible
    full = select(order, k, max_nodes=5)
    assert dict(full.selections) == {"F-CALL": "C3", "F-LAMP": "L1"}
    assert full.best_plan_count == 1 and validate_order(order, full, k).approval_eligible


def test_named_arbitration_does_not_verify_opposed_drive_behavior(tmp_path):
    from test_behavior import eq, rule

    from busconfig.domain.contracts import BehaviorSpec
    from busconfig.validation.order import validate_order

    order, k = resources_example(tmp_path, arbitration="SCHEDULED")
    a, b, c = k.config_revisions

    def driven(candidate, value):
        spec = BehaviorSpec(evidence_ids=("K-1",), rules=(rule(eq("A"), "LOAM/P.1", value=value),))
        return candidate.model_copy(update={"formal_behavior": spec})

    k = k.model_copy(update={"config_revisions": (driven(a, True), b, driven(c, False))})
    plan = select(order, k)
    assert dict(plan.selections) == {"F-CALL": "C2", "F-LAMP": "L1"}
    forced = plan.model_copy(update={"selections": {"F-CALL": "C1", "F-LAMP": "L1"}})
    report = validate_order(order, forced, k)
    assert not report.approval_eligible and "RESOURCE_CONFLICT" in {i.code for i in report.issues}
