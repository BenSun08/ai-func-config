"""Whole-order verification must survive deliberately dishonest proposal contents."""

import ast
from pathlib import Path

import pytest
from test_order_interpretation import interpret, link, source
from test_planner import resources_example, select
from test_retrieval import catalog

from busconfig.domain.contracts import SelectionPlan, ValidationReport
from busconfig.domain.serialization import canonical_json


def validate(order, plan, knowledge, **kwargs):
    from busconfig.validation.order import validate_order

    report = validate_order(order, plan, knowledge, **kwargs)
    assert ValidationReport.model_validate_json(canonical_json(report)) == report
    assert report.report_hash and report.payload_hash != report.report_hash
    return report


def issues(report):
    return {i.code for i in report.issues}


@pytest.fixture(scope="module")
def complete(load_case, release):
    order = load_case("complete")
    return order, select(order, release)


def test_complete_current_schedule_can_pass_independent_validation(complete, release):
    from busconfig.domain.decisions import decision_from_plan
    from busconfig.domain.invariants import validate_report_binding

    order, plan = complete
    draft = decision_from_plan(order, plan, release)
    before = canonical_json(draft)
    report = validate(order, plan, release)
    validate_report_binding(draft, report)
    assert before == canonical_json(draft)
    assert report.approval_eligible and not report.issues
    assert len(report.checks) >= 5 and all(c.independently_supported for c in report.checks)
    assert {c.config_revision_id for c in report.checks} == {"LEVEL-A.1"}
    assert order.requirements[0].requirement_id in report.evidence_ids
    assert validate(order, plan, release) == report
    child = decision_from_plan(
        order, plan, release, input_generation=3, parent_revision_id=draft.decision_revision_id
    )
    assert child.payload_hash != draft.payload_hash
    validate_report_binding(child, validate(order, plan, release, decision=child))


def test_validator_detects_injected_duplicate(complete, release):
    order, plan = complete
    rows = [{"function_id": "F-LEVEL", "config_revision_id": c} for c in ("LEVEL-A.1", "LEVEL-B.1")]
    with pytest.raises(ValueError, match="MULTIPLE_CONFIGS_FOR_FUNCTION"):
        plan.model_copy(update={"selections": rows})
    values = {name: getattr(plan, name) for name in SelectionPlan.model_fields}
    injected = SelectionPlan.model_construct(**(values | {"selections": rows}))
    result = validate(order, injected, release)
    assert not result.approval_eligible and "MULTIPLE_CONFIGS_FOR_FUNCTION" in issues(result)


@pytest.mark.parametrize(
    "choices,code",
    [
        ({"F-LEVEL": "LEVEL-D.1"}, "INELIGIBLE_SELECTION"),
        ({"F-LEVEL": "ABSENT.1"}, "UNKNOWN_CONFIG_REVISION"),
        ({"F-LEVEL": "DC.1"}, "CONFIG_FUNCTION_MISMATCH"),
        ({"F-LEVEL": "LEVEL-A.1", "F-CALL": "SEND.1"}, "EXCLUDED_FUNCTION_SELECTED"),
        ({}, "MISSING_REQUIRED_SELECTION"),
    ],
)
def test_false_positive_claims_cannot_bypass_order_checks(complete, release, choices, code):
    order, plan = complete
    proposed = plan.model_copy(update={"selections": choices, "issues": ()})
    result = validate(order, proposed, release)
    assert not result.approval_eligible and code in issues(result)
    if "INELIGIBLE_SELECTION" == code:
        assert any(c.proven_failure and c.operands.target == "sequence" for c in result.checks)


def test_unmapped_demand_blocks_ready(tmp_path):
    order = link(
        interpret(
            source(tmp_path, "outside", [{"Item": "F-LAMP", "Text": "FUNCTION F-OTHER REQUIRED"}])
        )
    )
    k = catalog([], "F-LAMP")
    plan = select(order, k).model_copy(update={"issues": ()})
    result = validate(order, plan, k)
    assert not result.approval_eligible
    assert {"RESIDUAL_DEMAND", "CATALOG_UNKNOWN_REQUIREMENT"} <= issues(result)


def test_unwanted_shared_output_blocks_ready(tmp_path):
    order, k = resources_example(tmp_path, extra=True)
    plan = select(order, k).model_copy(
        update={
            "selections": {"F-LAMP": "L1", "F-CALL": "C1"},
            "issues": (),
        }
    )
    result = validate(order, plan, k)
    assert {"UNWANTED_SHARED_OUTPUT", "RESOURCE_CONFLICT"} <= issues(result)
    assert not result.approval_eligible


def test_tampered_dependency_and_unjustified_choice_are_reconstructed(load_case, release):
    call = load_case("M41-r1")
    plan = select(call, release)
    forced = plan.model_copy(
        update={
            "selections": {"F-CALL": "SEND.1", "F-LAMP": "DC.1"},
            "active_derived_requirements": (),
            "dependency_edges": (),
        }
    )
    result = validate(call, forced, release)
    assert not result.approval_eligible
    assert {"DEPENDENCY_CONFLICT", "DEPENDENCY_REPLAY_MISMATCH"} <= issues(result)
    local = load_case("M42-r2")
    orphan = select(local, release).model_copy(
        update={
            "selections": {"F-CALL": "STORE.1", "F-LAMP": "PULSE.1"},
        }
    )
    assert "UNJUSTIFIED_SELECTION" in issues(validate(local, orphan, release))


def test_incomplete_search_and_preparation_block_approval_even_after_issue_removal(
    complete, release
):
    from busconfig.retrieval.evidence import prepare_assessments

    order, plan = complete
    limited = select(order, release, max_nodes=1).model_copy(update={"issues": ()})
    assert "SEARCH_LIMIT_REACHED" in issues(validate(order, limited, release))
    pre = prepare_assessments(order, release, limit=0)
    limited = select(order, release, preparation=pre).model_copy(update={"issues": ()})
    assert "PREPARATION_LIMIT_REACHED" in issues(validate(order, limited, release))
    false_flag = plan.model_copy(
        update={"search": plan.search.model_copy(update={"nodes_visited": 0})}
    )
    assert not validate(order, false_flag, release).approval_eligible
    for field in ("preparation_hash", "knowledge_hash", "order_content_hash"):
        forged = plan.model_copy(update={field: "sha256:" + "f" * 64})
        assert not validate(order, forged, release).approval_eligible


def test_validator_replays_obligations_despite_copied_joint_pass(load_case, release):
    order = load_case("M40-r1")
    plan = select(order, release)
    result = validate(order, plan, release)
    assert not {"UNSUPPORTED_COMPOSITION", "COMPOSITION_FAILED", "UNCOVERED_REQUIREMENT"} & issues(
        result
    )
    assert all(
        c.independently_supported for c in result.checks if c.decision_role == "REQUIRED_CONDITION"
    )
    assert "DEMAND_UNDETERMINED" in issues(result) and not result.approval_eligible
    for choices in ({"F-CALL": "SEND.1"}, {"F-CALL": "SEND.1", "F-LAMP": "DC.1"}):
        other = validate(order, plan.model_copy(update={"selections": choices}), release)
        assert "UNCOVERED_REQUIREMENT" in issues(other)
        assert not other.approval_eligible


def test_ambiguous_global_selection_cannot_be_chosen_by_a_forged_claim(tmp_path):
    order, k = resources_example(tmp_path, shared=True)
    a, b, c = k.config_revisions
    k = k.model_copy(
        update={"config_revisions": (a, b.model_copy(update={"attributes": a.attributes}), c)}
    )
    honest = select(order, k)
    single = k.model_copy(update={"config_revisions": (a, c)})
    misleading = select(order, single)
    forged = misleading.model_copy(
        update={
            "knowledge_hash": honest.knowledge_hash,
            "preparation_hash": honest.preparation_hash,
            "search": honest.search.model_copy(update={"unresolved_function_ids": ()}),
            "assessments": tuple(
                x.model_copy(update={"candidate_revision_ids": ("C1", "C2")})
                if x.function_id == "F-CALL"
                else x
                for x in misleading.assessments
            ),
        }
    )
    result = validate(order, forged, k)
    assert not result.approval_eligible and "AMBIGUOUS_CHOICE" in issues(result)


def test_order_validator_has_no_planner_or_model_imports(complete, release, monkeypatch):
    import busconfig.selection.planner as planner
    import busconfig.validation.order as module

    for path in Path(module.__file__).parent.glob("*.py"):
        tree = ast.parse(path.read_text())
        assert not any(
            isinstance(n, ast.ImportFrom)
            and (n.module or "").startswith(("busconfig.selection", "busconfig.model"))
            for n in ast.walk(tree)
        )
    monkeypatch.setattr(planner, "plan_selection", lambda *a, **k: pytest.fail("planner called"))
    assert validate(*complete, release).approval_eligible


def test_complete_draft_requires_real_coverage_and_correct_revision(complete, release):
    from busconfig.domain.decisions import decision_from_plan

    order, plan = complete
    missing = plan.model_copy(update={"coverage_claims": ()})
    result = validate(order, missing, release)
    assert "COVERAGE_REPLAY_MISMATCH" in issues(result) and not result.approval_eligible
    unrelated = decision_from_plan(order, plan.model_copy(update={"selections": {}}), release)
    with pytest.raises(ValueError, match="does not match"):
        validate(order, plan, release, decision=unrelated)


def test_reviewed_resources_can_pass_and_unpreferred_automatic_choice_is_challenged(tmp_path):
    order, k = resources_example(tmp_path, shared=True)
    preferred = select(order, k)
    assert validate(order, preferred, k).approval_eligible
    _, b, c = k.config_revisions
    other = select(order, k.model_copy(update={"config_revisions": (b, c)}))
    proposed = other.model_copy(
        update={
            "knowledge_hash": preferred.knowledge_hash,
            "preparation_hash": preferred.preparation_hash,
            "search": preferred.search,
            "assessments": tuple(
                a.model_copy(update={"candidate_revision_ids": ("C1", "C2")})
                if a.function_id == "F-CALL"
                else a
                for a in other.assessments
            ),
        }
    )
    report = validate(order, proposed, k)
    assert not report.approval_eligible and "PREFERENCE_MISMATCH" in issues(report)
