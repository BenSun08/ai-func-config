"""A proper refusal cannot validate a contradictory observation."""

import pytest

from evals.runners import acquire
from evals.runners.comparison import measure
from evals.runners.freeze import materialize
from evals.runners.references import scoring_references
from evals.runners.study import inputs, software
from tests.acceptance.test_native_clauses import _inject


@pytest.fixture(scope="module")
def refusal(tmp_path_factory):
    work = tmp_path_factory.mktemp("validation-decision")
    folder = work / "native"
    materialize("development", folder)
    pins = inputs("development", folder, work, software("c" * 40))["E01"]
    ref = scoring_references("development")["E01"]
    baseline = acquire.capture(folder, "E01", "row", limit=pins["k"], audit=False)
    grade = measure(pins, baseline, "row", ref)
    assert not baseline["observed"]["approval_eligible"]
    assert grade["correct"] and grade["metrics"]["correct_unresolved"] == [1, 1]
    return folder, pins, ref, baseline


@pytest.mark.parametrize(
    "stage,change,code",
    [
        (
            "coverage",
            'self.plan=self.plan.model_copy(update={"coverage_claims":()})',
            "COVERAGE_REPLAY_MISMATCH",
        ),
        (
            "demand",
            'self.plan=self.plan.model_copy(update={"assessments":()})',
            "ASSESSMENT_MISMATCH",
        ),
        ("candidates", "self.preparation=SimpleNamespace(packets={})", "INELIGIBLE_SELECTION"),
        (
            "ownership",
            'self.plan=self.plan.model_copy(update={"order_content_hash":self.plan.knowledge_hash})',
            "SNAPSHOT_MISMATCH",
        ),
        (
            "constraints",
            'self.plan=self.plan.model_copy(update={"active_derived_requirements":self.order.requirements})',
            "DEPENDENCY_REPLAY_MISMATCH",
        ),
    ],
)
def test_contradiction_in_independent_validation_cannot_earn_correct_refusal(
    refusal, tmp_path, monkeypatch, stage, change, code
):
    folder, pins, ref, baseline = refusal
    _inject(
        tmp_path,
        monkeypatch,
        f"""
from types import SimpleNamespace
from busconfig.validation import order
validate_stage = order._Validation.{stage}
def read_wrong_input(self):
    {change}
    return validate_stage(self)
order._Validation.{stage} = read_wrong_input
""",
    )
    result = acquire.capture(folder, "E01", "row", limit=pins["k"], audit=False)
    for field in (
        "files",
        "plan_hash",
        "decision_hash",
        "order_hash",
        "knowledge_hash",
        "trace_hash",
        "preparation_hash",
    ):
        assert result[field] == baseline[field]
    assert not result["observed"]["approval_eligible"]
    before = baseline["source"]["report"]["issues"]
    issues = result["source"]["report"]["issues"]
    assert {i["code"] for i in issues if i not in before} == {code}
    with pytest.raises(ValueError, match="validation issue"):
        measure(pins, result, "row", ref)


def test_unfilled_assembly_keeps_only_original_request_refs(tmp_path):
    from evals.runners import study
    from evals.runners.disposition import verify_validation_issues

    folder = tmp_path / "native"
    materialize("development", folder)
    case = inputs("development", folder, tmp_path, software("c" * 40))["M40-r1"]
    sample = study._execute_arm(folder, case, "attributes", {}, acquire.capture)
    source = sample["source"]
    assert not source["plan"]["selections"]
    [missing] = [i for i in source["report"]["issues"] if i["code"] == "UNSUPPORTED_COMPOSITION"]
    [req] = source["order"]["requirements"]
    assert set(missing["evidence_ids"]) == {"RELAY.1", *req["source_assertion_ids"]}
    verify_validation_issues(source)


def test_independent_verification_timeout_survives_coverage_control(tmp_path, monkeypatch):
    from evals.runners.comparison import FACTORS, controls
    from evals.runners.observations import inspect_audit
    from tests.acceptance.test_observed_integrity import _seal_report

    folder = tmp_path / "native"
    materialize("development", folder)
    pins = inputs("development", folder, tmp_path, software("c" * 40))["complete"]
    ref = scoring_references("development")["complete"]
    baseline = acquire.capture(folder, "complete", "function", limit=pins["k"])
    assert measure(pins, baseline, "audit", ref)["correct"]
    assert inspect_audit(baseline)[1]["validated"]
    other = {
        arm: acquire.capture(
            folder, "complete", "function", limit=pins["k"], audit=False, knowledge=tmp_path / arm
        )
        for arm in FACTORS
    }
    # The challenge has its own clock. Leave the planner and pipeline clocks intact.
    _inject(
        tmp_path,
        monkeypatch,
        """
from busconfig.validation import order
ticks = iter((0.0, 30.01))
order.monotonic = lambda: next(ticks)
""",
    )
    receipt = acquire.capture(folder, "complete", "function", limit=pins["k"])
    for field in ("order_hash", "knowledge_hash", "plan_hash", "decision_hash"):
        assert receipt[field] == baseline[field]
    assert not measure(pins, receipt, "audit", ref)["correct"]
    [limit] = receipt["source"]["report"]["issues"]
    assert limit["code"] == "SEARCH_LIMIT_REACHED" and limit["resolution_target"] == "verification"
    gap = receipt["order_check"]["removed_report"]
    assert [i["code"] for i in gap["issues"]] == ["COVERAGE_REPLAY_MISMATCH"]
    ordinary = acquire.capture(folder, "complete", "function", limit=pins["k"], audit=False)
    assert not measure(pins, ordinary, "function", ref)["correct"]
    assert ordinary["report_hash"] == receipt["report_hash"]
    result = controls(pins, ordinary, dict(audit=receipt, **other), ref)
    marginal = result["order_check"]
    assert marginal["planner_only"] and not marginal["validated"]
    assert marginal["codes"] == ["SEARCH_LIMIT_REACHED"]
    assert marginal["coverage_removed"]["codes"] == ["COVERAGE_REPLAY_MISMATCH"]
    # The damaged report never entered the independent search.
    gap["issues"].append(limit)
    _seal_report(gap)
    with pytest.raises(ValueError, match="Changed original issues"):
        inspect_audit(receipt)


@pytest.mark.parametrize("within,visits", [(0, 0), (1, 1), (2, 1), (3, 2)])
def test_planner_timeout_counts_as_a_failed_order(tmp_path, monkeypatch, within, visits):
    from evals.runners.disposition import verify_disposition
    from evals.runners.experiment_report import _resources
    from evals.runners.observations import inspect_audit

    folder = tmp_path / "native"
    materialize("development", folder)
    pins = inputs("development", folder, tmp_path, software("c" * 40))["complete"]
    ref = scoring_references("development")["complete"]
    # Expire before the first visit, around expansion or after the last leaf.
    _inject(
        tmp_path,
        monkeypatch,
        f"""
from busconfig.selection import planner
ticks = iter([0.0] + [0.01] * {within} + [30.01])
planner.monotonic = lambda: next(ticks)
""",
    )
    receipt = acquire.capture(folder, "complete", "function", limit=pins["k"])
    plan = receipt["source"]["plan"]
    report = receipt["source"]["report"]
    assert receipt["usage"]["nodes"] == visits and receipt["usage"]["search_exhausted"]
    assert not plan["search"]["complete"] and not report["approval_eligible"]
    assert bool(plan["coverage_claims"]) is (visits == 2)
    a, b = (
        next(i for i in layer["issues"] if i["code"] == "SEARCH_LIMIT_REACHED")
        for layer in (plan, report)
    )
    assert a["issue_id"] == b["issue_id"] and a["resolution_target"] == "selection"
    assert a["message"] != b["message"]
    grade = measure(pins, receipt, "audit", ref)
    assert not grade["correct"]
    audit = inspect_audit(receipt)[1]
    assert not audit["validated"] and "SEARCH_LIMIT_REACHED" in audit["codes"]

    cases = {"complete": {"resources": {"audit": receipt["usage"]}}}
    assert "search_exhausted" in _resources(cases, "audit")["breaches"]["complete"]
    if visits == 2:
        assert "SEARCH_LIMIT_REACHED" in audit["coverage_removed"]["codes"]
    # Check these mutations inside the issue comparison, after hash checks.
    for issue in (a, b):
        with monkeypatch.context() as bad:
            bad.setitem(issue, "message", "Different limit")
            with pytest.raises(ValueError, match="selection timeout|blocker lost"):
                verify_disposition(receipt)
    with monkeypatch.context() as bad:
        bad.setitem(b, "evidence_ids", ["Unrelated"])
        with pytest.raises(ValueError, match="blocker lost"):
            verify_disposition(receipt)
    if visits == 0:
        plan["issues"].remove(a)
        with pytest.raises(ValueError, match="search limit|observed node"):
            verify_disposition(receipt)
