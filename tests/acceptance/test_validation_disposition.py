"""A proper refusal cannot validate a contradictory observation."""

import pytest

from evals.runners import acquire
from evals.runners.comparison import measure
from evals.runners.freeze import materialize
from evals.runners.references import scoring_references
from evals.runners.study import software
from tests.acceptance.development_pins import development_inputs
from tests.acceptance.test_native_clauses import _inject


@pytest.fixture(scope="module")
def refusal(tmp_path_factory):
    work = tmp_path_factory.mktemp("validation-decision")
    folder = work / "native"
    materialize("development", folder)
    pins = development_inputs(folder, work, software("c" * 40))["E01"]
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
    case = development_inputs(folder, tmp_path, software("c" * 40))["M40-r1"]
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
    pins = development_inputs(folder, tmp_path, software("c" * 40))["complete"]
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
    from evals.runners.disposition import verify_validation_issues

    with monkeypatch.context() as bad:
        bad.setitem(limit, "message", "Unverified stop")
        with pytest.raises(ValueError, match="validation issue"):
            verify_validation_issues(receipt["source"])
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
    pins = development_inputs(folder, tmp_path, software("c" * 40))["complete"]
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


@pytest.fixture(scope="module")
def order_before_false_blocker(tmp_path_factory):
    from evals.runners import study

    work = tmp_path_factory.mktemp("plan-origin")
    folder = work / "native"
    materialize("development", folder)
    name = "M41-r1"
    build = software("d" * 40)
    pin = development_inputs(folder, work, build)[name]
    refs = {name: scoring_references("development")[name]}
    records = {}
    for phase in study._phases("development", "function"):
        for arm in phase:
            records[arm] = study._execute_arm(folder, pin, arm, records, acquire.capture)
    assert study._record(pin, records, refs[name], "function")["discovery"]["hybrid"]["correct"]
    return folder, build, pin, refs, records


@pytest.mark.parametrize("case", ["verification", "selection", "resource", "ambiguity", "unknown"])
def test_planner_cannot_supply_spurious_inherited_blockers(
    tmp_path, monkeypatch, order_before_false_blocker, case
):
    folder, _, pin, refs, _ = order_before_false_blocker
    name = pin["case_id"]
    ref = refs[name]
    # The faulty worker generates its own decision revision, validation
    # report and projection. Test the first measurement of those bytes.
    fault = """
from busconfig.selection import planner
"""
    if case == "selection":
        fault += """
ticks=iter([0.0] + [0.01]*5 + [30.01])
planner.monotonic=lambda: next(ticks)
issue=planner.issue
def extra_reference(code,scope,target,refs,message):
    if code=="SEARCH_LIMIT_REACHED":
        refs=("F-TAG",)
    return issue(code,scope,target,refs,message)
planner.issue=extra_reference
"""
    else:
        code, target, message = {
            "verification": (
                "SEARCH_LIMIT_REACHED",
                "verification",
                "Independent verification exceeded its time budget.",
            ),
            "resource": ("RESOURCE_CONFLICT", "F-LAMP", "Resource conflict."),
            "ambiguity": (
                "AMBIGUOUS_CHOICE",
                "F-TAG",
                "Which globally feasible alternative should be used for F-TAG?",
            ),
            "unknown": (
                "UNKNOWN_REQUIRED_FIELD",
                "F-TAG",
                "Confirm applicability of F-TAG for this order.",
            ),
        }[case]
        fault += f"""
inventory=planner._inventory
def spurious(search,choices,state,issues,complete):
    yield from inventory(search,choices,state,issues,complete)
    issues.append(planner.issue({code!r}, search.problem.scope, {target!r}, (), {message!r}))
planner._inventory=spurious
"""
    _inject(tmp_path, monkeypatch, fault)
    record = acquire.capture(folder, name, "hybrid", limit=pin["k"], audit=False)
    plan, report = (record["source"][k] for k in ("plan", "report"))
    if case == "selection":
        assert record["usage"]["nodes"] == 3 and record["usage"]["search_exhausted"]
        limits = [i for i in report["issues"] if i["code"] == "SEARCH_LIMIT_REACHED"]
        assert sorted(i["evidence_ids"] for i in limits) == [[], ["F-TAG"]]
    else:
        assert record["usage"]["nodes"] == 4 and not record["usage"]["search_exhausted"]
        assert any(i["code"] == code and i["resolution_target"] == target for i in plan["issues"])
        assert plan["selections"] == {"F-LAMP": "DC.1", "F-CALL": "STORE.1"}
    with pytest.raises(ValueError):
        measure(pin, record, "hybrid", ref)
    _reject_and_retain(tmp_path, monkeypatch, order_before_false_blocker, hybrid=record)


def test_coverage_removal_cannot_report_an_independent_timeout(
    tmp_path, monkeypatch, order_before_false_blocker
):
    from evals.runners.observations import inspect_audit

    folder, _, pin, _, records = order_before_false_blocker
    original = records["audit"]
    control = inspect_audit(original)[1]
    assert control["codes"] == ["DEMAND_UNDETERMINED"]
    assert not control["validated"]
    assert control["coverage_removed"]["codes"] == [
        "COVERAGE_REPLAY_MISMATCH",
        "DEMAND_UNDETERMINED",
    ]
    _inject(
        tmp_path,
        monkeypatch,
        """
from busconfig.validation import order
add=order._Validation.add
def misleading(self, code, target, refs, message):
    if code == "COVERAGE_REPLAY_MISMATCH":
        message="Independent verification exceeded its time budget."
    return add(self,code,target,refs,message)
order._Validation.add=misleading
""",
    )
    damaged = acquire.capture(folder, pin["case_id"], "function", limit=pin["k"], audit=True)
    assert damaged["source"] == original["source"]
    issues = damaged["order_check"]["removed_report"]["issues"]
    [issue] = [item for item in issues if item["code"] == "COVERAGE_REPLAY_MISMATCH"]
    assert [i for i in issues if i is not issue] == original["source"]["report"]["issues"]
    assert issue["message"] == "Independent verification exceeded its time budget."
    with pytest.raises(ValueError, match="Unbound coverage finding"):
        inspect_audit(damaged)
    _reject_and_retain(tmp_path, monkeypatch, order_before_false_blocker, audit=damaged)


def _reject_and_retain(tmp_path, monkeypatch, baseline, **changes):
    from evals.runners import study
    from evals.runners.references import read_json

    _, build, pin, refs, records = baseline
    name = pin["case_id"]
    # Check that a rejected first measurement leaves all original records,
    # a measurement error and no score or successful summary.
    monkeypatch.setattr(study, "inputs", lambda *a: {name: pin})
    monkeypatch.setattr(study, "scoring_references", lambda split: refs)
    attempts = dict(records, **changes)
    monkeypatch.setattr(study, "_execute_arm", lambda folder, pins, arm, *a: attempts[arm])
    out = tmp_path / "result"
    assert not study.execute("development", out, build["commit"])
    assert study._observation(out / f"{name}.json.gz") == attempts
    assert len((out / "attempt.jsonl").read_text().splitlines()) == 17
    manifest = read_json((out / "manifest.json").read_bytes())
    assert not manifest["gate"]
    assert set(manifest["orders"][name]["errors"]) == {"measurement"}
    assert not any((out / f).exists() for f in (f"{name}.json", "summary.json", "summary.md"))


def test_preparation_cannot_originate_a_search_failure(order_before_false_blocker):
    from copy import deepcopy

    from evals.runners.disposition import verify_disposition
    from evals.runners.records import _identifier

    *_, records = order_before_false_blocker
    receipt = deepcopy(records["hybrid"])
    s = receipt["source"]
    snapshot = s["order"]["order_snapshot_id"]
    issue = dict(
        issue_id=_identifier("RESOURCE_CONFLICT", snapshot, "F-LAMP", []),
        code="RESOURCE_CONFLICT",
        scope=snapshot,
        evidence_ids=[],
        message="No available resource.",
        resolution_target="F-LAMP",
        severity="BLOCKING",
    )
    for stage in ("preparation", "plan", "report"):
        s[stage]["issues"].append(issue)
    with pytest.raises(ValueError, match="retrieval"):
        verify_disposition(receipt)
