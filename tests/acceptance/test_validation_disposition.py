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
