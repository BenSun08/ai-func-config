"""Expose both sides of a conflict without changing a failed check or inventing a branch."""

import pytest

from busconfig.pipeline import markdown, run_pipeline
from busconfig.retrieval.candidates import discover_candidates
from busconfig.retrieval.evidence import prepare_assessments
from busconfig.selection.planner import plan_selection
from busconfig.validation.order import validate_order
from tests.integration.test_native_profiles import read
from tests.integration.test_native_profiles_http import deny_signature, run_sources
from tests.integration.test_negative_activation import JOINT, _relay
from tests.integration.test_workbook_export import produce

BOTH = "SET input = supply\nSET steady_supply = TRUE"
MATCH = "SET input = CALL-EDGE\nSET steady_supply = FALSE"
CODE = "ALLOCATION_FIELD_CONFLICT"


def disputes(items):
    return [i for i in items if i.code == CODE]


@pytest.mark.parametrize(
    "text,fields,visits",
    [
        (BOTH, {"input", "steady_supply"}, 0),
        ("SET input = supply", {"input"}, 0),
        ("SET steady_supply = TRUE", {"steady_supply"}, 1),
    ],
)
def test_joint_field_questions_reach_both_functions_and_replay(
    tmp_path, release, text, fields, visits
):
    order = read(release, *_relay(tmp_path, text, "v1"))
    draft = run_pipeline(order, release)
    pre, plan = draft.preparation, draft.plan
    assert not plan.selections and not draft.validation.approval_eligible
    assert not plan.dependency_edges and not plan.active_derived_requirements
    assert plan.search.nodes_visited == visits and not plan.search.budget_exhausted
    assert pre.completeness.complete == bool(visits)
    if not visits:
        [stop] = [i for i in pre.issues if i.code == "MISSING_ASSESSMENT_CONTEXT"]
        assert stop.evidence_ids == ("F-LAMP",)
        assert "exclusion" in stop.message and "Restore" not in stop.message
    problems = disputes(pre.issues)
    assert len(problems) == len(fields)
    packet = pre.packets["F-LAMP"]
    [request] = [req for req in order.requirements if req.composition]
    joint = {request.requirement_id, "RELAY.1", *packet.obligations[0].source_assertion_ids}
    assert set(request.source_assertion_ids) < joint - {request.requirement_id, "RELAY.1"}
    for field in fields:
        [problem] = [i for i in problems if "F-LAMP." + field in i.message]
        assert problem.severity == "BLOCKING" and problem.resolution_target == "F-LAMP"
        assert "F-CALL" in problem.message and "RELAY.1" in problem.message
        assert "?" in problem.message
        for value in ('"supply"', '"CALL-EDGE"') if field == "input" else ("true", "false"):
            assert value in problem.message
        [fact] = [f for f in packet.context.facts if f.property == field]
        checked = [
            c
            for a in pre.assessments[packet.context.context_hash]
            for c in a.checks
            if c.operands and c.operands.target == field
        ]
        assert {c.config_revision_id for c in checked} == {"PULSE.1", "DC.1"}
        assert all(c.outcome == "UNKNOWN" and c.reason == "ORDER_CONFLICT" for c in checked)
        assertions = set(fact.assertion_ids) | set(packet.obligations[0].source_assertion_ids)
        spans = {
            c.clause_id
            for c in order.clauses
            if c.statement_scope == "CURRENT_ORDER" and assertions.intersection(c.assertion_ids)
        }
        assert len(spans) == 3
        assert set(problem.evidence_ids) == {
            *spans,
            *joint,
            fact.fact_id,
            *fact.assertion_ids,
            *(c.check_id for c in checked),
        }
        for item in plan.assessments:
            if item.function_id in JOINT:
                assert item.resolution == "NEEDS_EVIDENCE"
                assert problem.message in item.unresolved_questions
            else:
                assert problem.message not in item.unresolved_questions
        assert problem in plan.issues and problem in draft.validation.issues
    rendered = markdown(draft)
    assert CODE in rendered and "RELAY.1" in rendered
    # Remove the planner's explanation. The validator still rebuilds it from native inputs.
    report = validate_order(order, plan.model_copy(update={"issues": ()}), release)
    assert not report.approval_eligible and set(problems) == set(disputes(report.issues))


@pytest.mark.parametrize("text", [MATCH, "", "SET input = supply\nSET input = CALL-EDGE"])
def test_absence_or_native_dispute_is_not_a_joint_field_conflict(tmp_path, release, text):
    order = read(release, *_relay(tmp_path, text, "v1"))
    draft = run_pipeline(order, release)
    assert not disputes(draft.validation.issues)
    if text in {MATCH, ""}:
        assert draft.validation.approval_eligible and dict(draft.plan.selections) == JOINT
    else:
        assert any(i.code == "SOURCE_CONFLICT" for i in draft.validation.issues)
        assert not draft.validation.approval_eligible


def test_missing_current_interface_does_not_authorize_joint_values(tmp_path, release):
    trim, _, logic = _relay(tmp_path, BOTH, "v1")
    order = read(release, trim, logic)
    draft = run_pipeline(order, release)
    assert not draft.preparation.allocations and not disputes(draft.validation.issues)
    assert any(i.code == "UNSUPPORTED_COMPOSITION" for i in draft.validation.issues)
    assert not draft.validation.approval_eligible


def test_replay_cites_only_assessed_revisions(tmp_path, release):
    order = read(release, *_relay(tmp_path, BOTH, "v1"))
    trace = discover_candidates(order, release, policy="row", row_limit=1)
    prep = prepare_assessments(order, release, discovery=trace, freeze_row_pool=True)
    packet = prep.packets["F-LAMP"]
    checked = prep.assessments[packet.context.context_hash]
    assert len(checked) == 1
    assert checked[0].config_revision_id in trace.raw_revision_ids
    assert len(disputes(prep.issues)) == 2
    used = {
        ref for i in disputes(prep.issues) for ref in i.evidence_ids if ref.startswith("CHECK-")
    }
    assert used == {c.check_id for c in checked[0].checks if c.reason == "ORDER_CONFLICT"}
    assert not validate_order(
        order, plan_selection(order, prep, release), release
    ).approval_eligible


def two_lamps(folder):
    from tests.integration.test_negative_activation import REQUEST, _logic

    trim, pins, _ = _relay(folder, "", "v2")
    logic = _logic(
        folder,
        [
            ("Stop request", "F-CALL", "MICA-BUTTON", REQUEST),
            ("Call lamp", "F-LAMP", "MICA-LIGHT", BOTH),
            ("Other lamp", "F-LAMP", "OTHER", BOTH),
        ],
        "v2",
    )
    return [trim, pins, logic]


def test_issued_draft_explains_the_allocation_and_blocks_signature(site, tmp_path, release):
    _, run, decision = run_sources(site, release, _relay(tmp_path, BOTH, "v1"))
    assert run["status"] == "WAITING_REVIEW"
    deny_signature(site, decision)
    rid = decision["decision_revision_id"]
    repo = site.runner.repo
    issues = disputes(repo.revision(rid).payload.issues)
    assert len(issues) == 2 and all(i in repo.report(rid).issues for i in issues)
    results, evidence, problems, _, _ = produce(repo, repo.revision(rid), tmp_path / "joint.xlsx")
    [pulse] = [r for r in results if r["config_revision_id"] == "PULSE.1"]
    assert pulse["candidate_status"] == "FAILED_CHECK"
    assert pulse["decision_summary"] == "预筛排除，联合条件待核对"
    assert "input · UNKNOWN" in pulse["critical_differences"]
    proof = [r for r in evidence if r["config_revision_id"] == "PULSE.1"]
    assert any(r["scope"] == "HARD_PREFILTER" and r["outcome"] == "FAIL" for r in proof)
    assert any(r["method"] == "EXACT_FIELD" and r["outcome"] == "UNKNOWN" for r in proof)
    for problem in issues:
        [saved] = [i for i in problems if i["issue_id"] == problem.issue_id]
        assert saved["function_id"] == "F-LAMP" and saved["message"] == problem.message
        assert saved["link_count"] == len(problem.evidence_ids)
        assert saved["requirement_id"] in problem.evidence_ids
        for item in results:
            if item["function_id"] == "F-LAMP":
                assert problem.message in item["missing_conflicts"]
        refs = set(saved["evidence_keys"].split())
        spans = [
            r["source_locator"]
            for r in evidence
            if r["entry_kind"] == "CLAUSE" and r["evidence_key"] in refs
        ]
        assert len(spans) == 3
        interval = "[0,18)" if "F-LAMP.input" in problem.message else "[19,43)"
        assert "logic!B5 " + interval in spans
        assert {r["record_id"] for r in evidence if r["evidence_key"] in refs} == set(
            problem.evidence_ids
        )


def test_new_reviewed_disagreement_invalidates_approval_and_cites_the_edit(site, tmp_path, release):
    from tests.integration.test_export_api import approve_request

    _, _, accepted = run_sources(site, release, _relay(tmp_path, MATCH, "v1"))
    assert accepted["can_approve"] and accepted["selections"] == JOINT
    previous = accepted["decision_revision_id"]
    approval = approve_request(site, accepted)
    [fact] = [f for f in accepted["facts"] if f["property"] == "steady_supply"]
    assert fact["value"] is False
    changed = site.post(
        "/orders/TRIAL/clarifications",
        "changed-supply",
        dict(
            expected_decision_revision_id=previous,
            expected_generation=1,
            kind="fact",
            fact_id=fact["fact_id"],
            value=True,
            basis="Synthetic inspection",
            reason="Revise an earlier observation",
        ),
    )
    rid = changed["decision_revision_id"]
    current = site.get("/decisions/" + rid)
    assert rid != previous and current["input_generation"] == 2
    assert not current["selections"] and not site.get("/orders/TRIAL")["current_approval"]
    deny_signature(site, current)
    [problem] = [i for i in current["issues"] if i["code"] == CODE]
    [answer] = current["review"]["facts"]
    assert answer["value"] is True and "true" in problem["message"]
    assert {answer["request_hash"], fact["fact_id"], *fact["assertion_ids"]} <= set(
        problem["evidence_ids"]
    )
    old = site.get("/decisions/" + previous)
    assert old["approval"]["validation_hash"] == approval["validation_hash"]
    assert not any(i["code"] == CODE for i in old["issues"])
    repo = site.runner.repo
    _, evidence, issues, _, _ = produce(repo, repo.revision(rid), tmp_path / "changed.xlsx")
    [conflict] = [row for row in issues if row["code"] == CODE]
    [review] = [row for row in evidence if row["record_id"] == answer["request_hash"]]
    assert review["evidence_key"] in conflict["evidence_keys"].split()
