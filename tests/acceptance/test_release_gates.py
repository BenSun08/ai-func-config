"""Release gates must fail even when a bad record looks internally consistent."""

import copy
from unittest.mock import Mock

import pytest

from evals.runners.judge import observe, summarize
from evals.runners.references import read_json, references


def finding(code, target="F-LEVEL"):
    return dict(code=code, target=target, severity="BLOCKING")


def evidence_check(revision):
    return dict(
        config_revision_id=revision,
        method="EXACT_FIELD",
        outcome="PASS",
        evidence_ids=["source"],
        applicable=True,
    )


def example():
    expected = {
        "case_id": "panel",
        "family": "synthetic",
        "required": ["F-LEVEL"],
        "excluded": ["F-CALL", "F-BEACON", "F-LAMP", "F-TAG"],
        "undetermined": [],
        "acceptable_plans": [{"F-LEVEL": "LEVEL-A.1"}],
        "unresolved": [],
        "approval_eligible": True,
        "critical_blocker": False,
        "evidence": [{"role": "logic", "sheet": "logic", "cell": "B4", "scope": "CURRENT_ORDER"}],
        "links": [],
        "residuals": [],
    }
    result = {
        "case_id": "panel",
        "decisions": [["F-LEVEL", "LEVEL-A.1"]],
        "assessments": {
            "F-LEVEL": ["REQUIRED", "PROPOSED"],
            **{k: ["NOT_REQUIRED", "EXCLUDED"] for k in expected["excluded"]},
        },
        "evidence": {"logic/logic/B4": "CURRENT_ORDER"},
        "joins": [],
        "fact_inputs": [],
        "assemblies": [],
        "lineages": {},
        "residuals": [],
        "raw": ["LEVEL-B.1"],
        "expanded": ["LEVEL-A.1", "LEVEL-B.1"],
        "checked": ["LEVEL-A.1", "LEVEL-B.1"],
        "dependencies": [],
        "required_checks": [evidence_check("LEVEL-A.1")],
        "issues": [],
        "approval_eligible": True,
        "complete": True,
    }
    return expected, result


def test_evaluator_detects_corrupted_decision():
    gold, observed = example()
    assert observe(gold, observed)["correct"]
    observed["decisions"].append(["F-LEVEL", "LEVEL-B.1"])
    bad = observe(gold, observed)
    assert bad["violations"] == ["F-LEVEL"]
    assert not bad["correct"] and not summarize([bad], expected=["panel"])["gate"]
    observed["decisions"] = [["F-LEVEL", "LEVEL-B.1"]]
    bad = observe(gold, observed)
    assert not bad["correct"] and bad["wrong"] == [["F-LEVEL", "LEVEL-B.1"]]
    assert not summarize([bad], expected=["panel"])["gate"]
    observed["decisions"] = [["F-LEVEL", "DC.1"]]
    assert "wrong owner" in observe(gold, observed)["failures"]


def test_evaluator_detects_hidden_residual_demand():
    gold, observed = example()
    gold.update(residuals=["logic/logic/B5"], approval_eligible=False)
    observed["approval_eligible"] = False
    entry = observe(gold, observed)
    assert "residual mismatch" in entry["failures"]
    assert not summarize([entry], expected=["panel"])["gate"]
    observed["residuals"] = ["logic/logic/B5"]
    assert observe(gold, observed)["correct"]
    observed["approval_eligible"] = True
    bad = observe(gold, observed)
    assert bad["metrics"]["wrong_acceptance"] == [1, 1]
    assert not summarize([bad], expected=["panel"])["gate"]


def test_always_abstain_baseline_is_not_success():
    gold, observed = example()
    observed.update(
        decisions=[], approval_eligible=False, issues=[finding("MISSING_REQUIRED_SELECTION")]
    )
    observed["assessments"]["F-LEVEL"][1] = "NEEDS_EVIDENCE"
    entry = observe(gold, observed)
    result = summarize([entry], expected=["panel"])
    assert not result["gate"] and not entry["correct"]
    assert result["metrics"]["selected_precision"] == [0, 0]
    assert result["metrics"]["useful_completion"] == [0, 1]
    assert result["selection_corrections"] == 1
    assert result["human_review_seconds"] is None


def test_unresolved_includes_demand_and_reason():
    gold, actual = example()
    good = observe(gold, actual)
    gold.update(
        acceptable_plans=[{}],
        unresolved=["F-LEVEL"],
        approval_eligible=False,
        critical_blocker=True,
    )
    actual.update(decisions=[], approval_eligible=False)
    actual["assessments"]["F-LEVEL"][1] = "CONFLICT"
    assert not observe(gold, actual)["correct"]
    actual["issues"] = [finding("UNCOVERED_REQUIREMENT")]
    assert observe(gold, actual)["correct"]
    actual["assessments"]["F-LEVEL"] = ["NOT_REQUIRED", "EXCLUDED"]
    missing = observe(gold, actual)
    assert not missing["correct"] and missing["metrics"]["false_exclusion"] == [1, 1]
    assert missing["metrics"]["correct_unresolved"] == [0, 1]
    assert good["metrics"]["candidate_before"] == [0, 1]
    assert good["metrics"]["candidate_after"] == [1, 1]


def test_missing_unseen_and_duplicate_case_are_not_valid_gates():
    gold, actual = example()
    record = observe(gold, actual)
    for group in ([], [record, copy.deepcopy(record)]):
        with pytest.raises(ValueError):
            summarize(group, expected=["panel"])
    with pytest.raises(ValueError):
        read_json(b'{"choices":{"A":"R","A":"Q"}}')
    with pytest.raises(ValueError):
        read_json(b'{"latency":NaN}')
    invalid = copy.deepcopy(actual)
    invalid["approval_eligible"] = 1
    with pytest.raises(ValueError):
        observe(gold, invalid)


def test_hand_authored_families_and_sources_are_separate():
    seen = set()
    for split, size in (("development", 14), ("validation", 9), ("test", 6)):
        cases = references(split)
        assert len(cases) == size
        families = {g["family"] for g in cases.values()}
        assert not seen & families
        seen.update(families)
        assert all(c["evidence"] for c in cases.values())
        assert all("tables" not in c for c in cases.values())
    with pytest.raises(ValueError):
        references("../test")


def test_mandatory_manifest_requires_every_node_and_every_phase():
    from evals.runners.mandatory import manifest, summarize_nodes

    matrix = manifest()
    assert {k for k in matrix if k.startswith("E")} == {f"E{i:02d}" for i in range(1, 43)}
    nodes = {node for case in matrix.values() for node in case["nodes"]}
    assert len(nodes) == 127
    stages = {k: dict(setup="passed", call="passed", teardown="passed") for k in nodes}
    assert summarize_nodes(stages, 0)["gate"]
    first = matrix["E04"]["nodes"][0]
    for status in ("skipped", "xfailed", "xpassed", "failed", None):
        broken = copy.deepcopy(stages)
        if status:
            broken[first]["call"] = status
        else:
            del broken[first]["teardown"]
        gate = summarize_nodes(broken, 0)
        assert not gate["gate"] and not gate["scenarios"]["E04"]["passed"]
    assert not summarize_nodes(stages, 2)["gate"]
    assert not summarize_nodes(dict(stages, extra={}), 0)["gate"]
    del stages[first]
    assert not summarize_nodes(stages, 0)["gate"]


def test_link_precision_counts_pairs_without_inventing_a_negative():
    ref, result = example()
    ref["links"] = [
        dict(left=a, right=b, expected=kind, kind="component")
        for a, b, kind in [("a", "c", "MERGE"), ("a", "d", "DO_NOT_MERGE")]
    ]
    result["evidence"].update(dict.fromkeys("abcd", "CURRENT_ORDER"))
    result["joins"] = [["a", "b"], ["b", "c"], ["c", "d"]]
    entry = observe(ref, result)
    assert entry["metrics"]["join_precision"] == [1, 2]
    assert entry["metrics"]["join_recall"] == [1, 1]
    assert entry["wrong_joins"] == [("a", "d")]
    assert len(entry["unscored_joins"]) == 3
    result["evidence"]["logic/logic/B4"] = "PLANNED_USE"
    assert observe(ref, result)["metrics"]["cell_coverage"] == [0, 1]
    assert observe(ref, result)["metrics"]["evidence_recall"] == [1, 2]


def test_correlated_alternatives_are_compared_as_whole_plans():
    ref, result = example()
    ref["required"].append("F-TAG")
    ref["excluded"].remove("F-TAG")
    ref["acceptable_plans"] = [
        {"F-LEVEL": "LEVEL-A.1", "F-TAG": "INK.1"},
        {"F-LEVEL": "LEVEL-B.1", "F-TAG": "WAX.1"},
    ]
    result["assessments"]["F-TAG"] = ["REQUIRED", "PROPOSED"]
    result["expanded"].extend(["INK.1", "WAX.1"])
    result["checked"].extend(["INK.1", "WAX.1"])
    result["decisions"].append(["F-TAG", "WAX.1"])
    entry = observe(ref, result)
    assert not entry["correct"] and not summarize([entry], expected=["panel"])["gate"]
    assert entry["selection_corrections"] == 1
    result["decisions"][0][1] = "LEVEL-B.1"
    result["required_checks"] = [evidence_check("LEVEL-B.1"), evidence_check("WAX.1")]
    assert observe(ref, result)["correct"]


@pytest.mark.parametrize("split", ["development", "validation", "test"])
def test_native_pins_and_order_isolation(tmp_path, split):
    from evals.runners.freeze import frozen, inspect_bundle, materialize

    # Documents are rendered and reopened only. No matching or scoring here.
    folder = tmp_path / "files"
    receipt = materialize(split, folder)
    assert receipt == frozen(split)
    assert not any(folder.rglob("*.py"))
    assert all(
        not {"gold", "expected", "acceptable_plans", "unresolved"} & r.keys()
        for r in read_json((folder / "manifest.json").read_bytes())["files"]
    )
    other = folder / "orders" / "extra"
    other.mkdir()
    with pytest.raises(ValueError):
        inspect_bundle(split, folder)


def test_a_lost_trailing_exception_cannot_be_resealed(tmp_path):
    from openpyxl import load_workbook

    from evals.runners.freeze import inspect_bundle, materialize
    from synthetic.renderers.fixtures import save_native

    folder = tmp_path / "files"
    materialize("validation", folder)
    path = folder / "orders/flint-15/logic.xlsx"
    book = load_workbook(path)
    cell = book["logic"]["B5"]
    lines = cell.value.splitlines()
    assert len(lines) > 400 and "steady_supply" in lines[-1]
    cell.value = "\n".join(lines[:-1])
    save_native(book, path)
    with pytest.raises(ValueError, match="changed"):
        inspect_bundle("validation", folder)

    # A regenerated inventory alone must not hide the truncated statement.
    from evals.runners.references import digest, encode

    inventory = folder / "manifest.json"
    old = read_json(inventory.read_bytes())
    (record,) = [r for r in old["files"] if r["path"] == path.relative_to(folder).as_posix()]
    record["sha256"] = digest(path.read_bytes())
    inventory.write_bytes(encode(old) + b"\n")
    with pytest.raises(ValueError, match="Native value, type or extent changed"):
        inspect_bundle("validation", folder)


def test_ready_requires_retrieved_selection_and_complete_current_evidence():
    ref, record = example()
    record["expanded"] = ["LEVEL-B.1"]
    lost = observe(ref, record)
    assert not lost["correct"] and "outside checked pool" in lost["failures"]
    ref, record = example()
    record["evidence"]["logic/logic/B4"] = "HISTORICAL_REFERENCE"
    missing = observe(ref, record)
    assert not missing["correct"] and "missing readiness evidence" in missing["failures"]


def test_direct_links_report_unlabelled_pairs_and_transitive_truth_separately():
    ref, record = example()
    ref["links"] = [
        dict(left=a, right=b, expected=kind, kind="component")
        for a, b, kind in [("a", "b", "MERGE"), ("a", "c", "MERGE"), ("c", "d", "DO_NOT_MERGE")]
    ]
    record["evidence"].update(dict.fromkeys("abcde", "CURRENT_ORDER"))
    record["joins"] = [["b", "c"], ["b", "d"], ["a", "e"]]
    entry = observe(ref, record)
    assert entry["metrics"]["direct_join_precision"] == [1, 2]
    assert entry["metrics"]["accepted_join_coverage"] == [2, 3]
    assert entry["wrong_direct_joins"] == [("b", "d")]
    assert entry["unscored_direct_joins"] == [("a", "e")]


def test_exact_matrix_receipt_does_not_trust_a_summary():
    from evals.runners.mandatory import verify_receipt
    from evals.runners.references import ROOT

    report = read_json((ROOT / "evals/reports/v0.1/mandatory.json").read_bytes())
    verify_receipt(report)
    report["nodes"].pop(next(iter(report["nodes"])))
    with pytest.raises(ValueError):
        verify_receipt(report)


@pytest.mark.parametrize(
    "state,critical,code",
    [
        ("AMBIGUOUS_CHOICE", False, "AMBIGUOUS_CHOICE"),
        ("CONFLICT", True, "UNCOVERED_REQUIREMENT"),
        ("NEEDS_EVIDENCE", False, "DEMAND_UNDETERMINED"),
    ],
)
def test_reference_abstention_needs_exact_state_and_addressed_reason(state, critical, code):
    ref, row = example()
    ref.update(
        acceptable_plans=[{}],
        unresolved=["F-LEVEL"],
        approval_eligible=False,
        critical_blocker=critical,
        required_issues=[code],
    )
    row.update(decisions=[], approval_eligible=False, issues=[finding(code)])
    if state == "NEEDS_EVIDENCE":
        ref.update(required=[], undetermined=["F-LEVEL"], issue_owner="F-LEVEL")
        row["assessments"]["F-LEVEL"][0] = "UNDETERMINED"
    row["assessments"]["F-LEVEL"][1] = state
    assert observe(ref, row)["correct"]
    for reason in (finding(code, "F-CALL"), finding("MODEL_TIMEOUT")):
        row["issues"] = [reason]
        graded = observe(ref, row)
        assert not graded["correct"] and graded["metrics"]["correct_unresolved"] == [0, 1]
    row["issues"] = [finding(code)]
    row["assessments"]["F-LEVEL"][1] = "LIBRARY_GAP_CONFIRMED"
    invented = observe(ref, row)
    assert not invented["correct"] and invented["metrics"]["correct_unresolved"] == [0, 1]
    assert not summarize([invented], expected=["panel"])["gate"]


def test_a_blocker_cannot_coexist_with_readiness():
    ref, row = example()
    row["issues"] = [finding("SOURCE_CONFLICT"), finding("UNCOVERED_REQUIREMENT")]
    refusal = observe(ref, row)
    assert not refusal["correct"] and not summarize([refusal], expected=["panel"])["gate"]
    row["issues"][0]["severity"] = "INFO"
    with pytest.raises(ValueError):
        observe(ref, row)


def test_duplicate_correction_cost_is_minimal_in_either_order():
    ref, row = example()
    row["decisions"].append(["F-LEVEL", "LEVEL-B.1"])
    assert observe(ref, row)["selection_corrections"] == 1
    row["decisions"].reverse()
    assert observe(ref, row)["selection_corrections"] == 1
    row["decisions"].append(["F-LEVEL", "LEVEL-B.1"])
    assert observe(ref, row)["selection_corrections"] == 2


def test_checked_membership_cannot_replace_discovery_or_name_nonexistent_revisions():
    ref, row = example()
    row["expanded"] = ["LEVEL-B.1"]
    for checked in ({"LEVEL-A.1": False}, ["LEVEL-A.1"] * 2, ["UNKNOWN.1"]):
        row["checked"] = checked
        with pytest.raises(ValueError):
            observe(ref, row)
    row["checked"] = ["LEVEL-A.1"]
    assert "outside checked pool" in observe(ref, row)["failures"]


def test_only_active_reviewed_dependencies_admit_an_extra_candidate():
    ref, row = example()
    ref.update(
        required=["F-CALL", "F-LAMP"],
        excluded=["F-LEVEL", "F-TAG", "F-BEACON"],
        acceptable_plans=[{"F-CALL": "SEND.1", "F-LAMP": "PULSE.1"}],
    )
    row.update(
        raw=[],
        expanded=["SEND.1"],
        checked=["SEND.1", "PULSE.1"],
        decisions=[["F-CALL", "SEND.1"], ["F-LAMP", "PULSE.1"]],
        assessments={
            **{f: ["REQUIRED", "PROPOSED"] for f in ref["required"]},
            **{f: ["NOT_REQUIRED", "EXCLUDED"] for f in ref["excluded"]},
        },
    )
    assert not observe(ref, row)["correct"]
    row["dependencies"] = [["F-CALL", "F-LAMP", "FOLLOW.1"]]
    row["required_checks"] = [evidence_check("SEND.1"), evidence_check("PULSE.1")]
    assert observe(ref, row)["correct"]
    row["dependencies"] = [["F-CALL", "F-LAMP", "invented"]]
    assert not observe(ref, row)["correct"]


def test_link_through_a_nonexistent_subject_is_rejected():
    ref, row = example()
    row["evidence"].update({"a": "CURRENT_ORDER", "b": "CURRENT_ORDER"})
    row["joins"] = [["a", "invented"], ["invented", "b"]]
    ref["links"] = [dict(left="a", right="b", kind="component", expected="MERGE")]
    with pytest.raises(ValueError, match="endpoint"):
        observe(ref, row)


def test_missed_required_demand_is_not_correct_abstention():
    ref, row = example()
    ref.update(
        acceptable_plans=[{}],
        approval_eligible=False,
        unresolved=["F-LEVEL"],
        required_issues=["AMBIGUOUS_CHOICE"],
    )
    row.update(decisions=[], approval_eligible=False, issues=[finding("AMBIGUOUS_CHOICE")])
    row["assessments"]["F-LEVEL"] = ["UNDETERMINED", "AMBIGUOUS_CHOICE"]
    assert observe(ref, row)["metrics"]["correct_unresolved"] == [0, 1]


def test_partial_population_cannot_claim_full_release_gate():
    with pytest.raises(ValueError, match="inventory"):
        summarize([observe(*example())], expected=["panel", "missing"])


def test_scoped_observation_recall_includes_links_and_exclusions_are_separate():
    ref, row = example()
    cells = ["a", "b", "c", "d"]
    row["evidence"] = dict.fromkeys(cells, "CURRENT_ORDER")
    row["evidence"]["old"] = "HISTORICAL_REFERENCE"
    ref["evidence"] = []
    ref["links"] = [
        dict(kind=k, expected=exp, left=x, right=y)
        for k, x, y, exp in [
            ("component", "a", "b", "MERGE"),
            ("copy_lineage", "c", "d", "MERGE"),
            ("composition_scope", "b", "c", "MERGE"),
            ("current_fact", "c", "old", "DO_NOT_MERGE"),
            ("component", "a", "d", "DO_NOT_MERGE"),
        ]
    ]
    row.update(lineages={"c": "origin", "d": "origin"}, assemblies=[["b", "c"]], fact_inputs=["c"])
    grade = observe(ref, row)
    assert grade["metrics"]["evidence_recall"] == [2, 3]
    assert grade["metrics"]["separations"] == [2, 2]
    assert grade["metrics"]["direct_join_precision"] == [0, 0]
    row["joins"] = [["a", "b"]]
    assert observe(ref, row)["metrics"]["evidence_recall"] == [3, 3]
    row["lineages"]["c"] = "new copy"
    row["assemblies"] = []
    row["fact_inputs"].append("old")
    bad = observe(ref, row)
    assert bad["metrics"]["evidence_recall"] == [1, 3]
    assert bad["metrics"]["separations"] == [1, 2]
    assert "noncurrent fact" in bad["failures"] and not bad["correct"]


def test_unknown_joins_and_missing_cells_are_not_evidence_for_separation():
    ref, row = example()
    ref["links"] = [dict(kind="component", left="a", right="absent", expected="DO_NOT_MERGE")]
    row["evidence"]["a"] = "CURRENT_ORDER"
    assert observe(ref, row)["metrics"]["separations"] == [0, 1]


def test_new_ambiguity_criterion_is_bound_to_paper_and_no_answer_changes():
    from evals.runners.references import scoring_references

    refs = scoring_references("test")
    assert refs["willow-81"]["required_issues"] == ["AMBIGUOUS_CHOICE"]
    assert (
        refs["willow-81"]["acceptable_plans"] == references("test")["willow-81"]["acceptable_plans"]
    )
    assert "AMBIGUOUS_CHOICE" not in refs["lark-93"].get("required_issues", [])


@pytest.mark.parametrize(
    "override",
    [
        {"outcome": "FAIL"},
        {"outcome": "UNKNOWN"},
        {"method": "MODEL_COMPARISON"},
        {"evidence_ids": []},
        {"outcome": "NOT_APPLICABLE", "applicable": False},
        {"config_revision_id": "LEVEL-C.1"},
    ],
)
def test_ready_checks_need_a_supported_pass_per_revision(override):
    ref, row = example()
    row["issues"] = [dict(code="METADATA_NOTE", severity="INFO", target="selection")]
    assert observe(ref, row)["correct"]
    row["required_checks"][0].update(override)
    observed = observe(ref, row)
    assert not observed["correct"] and "unsupported readiness" in observed["failures"]


def test_noncurrent_entity_cannot_resolve_component_join():
    ref, row = example()
    row["evidence"].update({"past": "HISTORICAL_REFERENCE", "a": "CURRENT_ORDER"})
    row["joins"] = [["a", "past"]]
    with pytest.raises(ValueError, match="endpoint"):
        observe(ref, row)


@pytest.mark.parametrize(
    "code", ["SOURCE_CONFLICT", "SAME_FUNCTION_COMPOSITION_FORBIDDEN", "UNKNOWN_REQUIRED_FIELD"]
)
def test_required_problem_belongs_to_the_expected_owner(code):
    ref, row = example()
    ref.update(
        acceptable_plans=[{}],
        unresolved=["F-LEVEL"],
        approval_eligible=False,
        critical_blocker=True,
        required_issues=[code],
    )
    row.update(
        decisions=[],
        approval_eligible=False,
        issues=[finding("UNCOVERED_REQUIREMENT"), finding(code, "F-CALL")],
    )
    row["assessments"]["F-LEVEL"][1] = "CONFLICT"
    if code == "UNKNOWN_REQUIRED_FIELD":
        ref.update(
            required=[], undetermined=["F-LEVEL"], critical_blocker=False, issue_owner="F-LEVEL"
        )
        row["assessments"]["F-LEVEL"] = ["UNDETERMINED", "NEEDS_EVIDENCE"]
        row["issues"] = [finding("DEMAND_UNDETERMINED"), finding(code, "F-CALL")]
    assert observe(ref, row)["metrics"]["correct_unresolved"] == [0, 1]
    row["issues"][1]["target"] = "F-LEVEL"
    assert observe(ref, row)["correct"]


@pytest.mark.parametrize(
    "override",
    [
        {"applicable": 0},
        {"applicable": "false"},
        {"evidence_ids": ["  "]},
        {"evidence_ids": ["A", "A"]},
    ],
)
def test_observed_support_keeps_strict_applicability_and_evidence(override):
    ref, row = example()
    row["required_checks"][0].update(override)
    assert "unsupported readiness" in observe(ref, row)["failures"]


@pytest.mark.parametrize("scope", ["HISTORICAL_REFERENCE", "PLANNED_USE"])
def test_fact_cannot_hide_its_source_scope_by_relabelling_or_omitting_the_address(scope):
    ref, row = example()
    row["fact_inputs"] = ["alien"]
    assert "noncurrent fact" in observe(ref, row)["failures"]
    ref["evidence"][0]["scope"] = scope
    row["fact_inputs"] = ["logic/logic/B4"]
    assert "noncurrent fact" in observe(ref, row)["failures"]
    row["evidence"].clear()
    assert "noncurrent fact" in observe(ref, row)["failures"]


def test_a_recorded_active_edge_is_required_even_when_child_already_discovered():
    ref, row = example()
    row["dependencies"] = [["F-CALL", "F-LAMP", "FOLLOW.1"]]
    assert not observe(ref, row)["correct"]
    ref.update(
        required=["F-CALL", "F-LAMP"],
        excluded=["F-LEVEL", "F-TAG", "F-BEACON"],
        acceptable_plans=[{"F-CALL": "SEND.1", "F-LAMP": "PULSE.1"}],
    )
    row.update(
        raw=[],
        expanded=["SEND.1", "PULSE.1"],
        checked=["SEND.1", "PULSE.1"],
        decisions=[["F-CALL", "SEND.1"], ["F-LAMP", "PULSE.1"]],
        assessments={
            **{f: ["REQUIRED", "PROPOSED"] for f in ref["required"]},
            **{f: ["NOT_REQUIRED", "EXCLUDED"] for f in ref["excluded"]},
        },
        required_checks=[evidence_check("SEND.1"), evidence_check("PULSE.1")],
    )
    assert observe(ref, row)["correct"]
    row["dependencies"] = []
    assert "dependency mismatch" in observe(ref, row)["failures"]


def test_relabelled_historical_bridge_and_false_separation_do_not_recover_links():
    ref, row = example()
    ref["evidence"][0]["scope"] = "PLANNED_USE"
    row["evidence"].update({"a": "CURRENT_ORDER", "b": "CURRENT_ORDER"})
    row["joins"] = [["a", "logic/logic/B4"], ["logic/logic/B4", "b"]]
    with pytest.raises(ValueError, match="endpoint"):
        observe(ref, row)
    ref["links"] = [dict(kind="component", left="a", right="b", expected="DO_NOT_MERGE")]
    row["joins"] = []
    row["evidence"]["a"] = "HISTORICAL_REFERENCE"
    assert observe(ref, row)["metrics"]["separations"] == [0, 1]


@pytest.mark.parametrize("token", ["trailing ", "embedded tab\t", "a,b", "A B"])
def test_ready_evidence_requires_an_opaque_identifier(token):
    ref, row = example()
    row["required_checks"][0]["evidence_ids"] = [token]
    assert "unsupported readiness" in observe(ref, row)["failures"]
    row["required_checks"][0].update(evidence_ids=["native-1"], applicable=None)
    assert observe(ref, row)["correct"]


@pytest.fixture(scope="module")
def controlled(tmp_path_factory):
    from evals.runners.freeze import materialize
    from evals.runners.study import collect_case, software
    from tests.acceptance.development_pins import development_inputs

    work = tmp_path_factory.mktemp("paired")
    folder = work / "native"
    materialize("development", folder)
    setup = development_inputs(folder, work, software("a" * 40))
    return {name: (setup[name], collect_case(folder, setup[name])) for name in ("M36-r1", "M32-r1")}


def test_ablation_manifest_pins_controlled_factors(controlled):
    from evals.runners.comparison import compare
    from evals.runners.references import scoring_references

    pins, data = controlled["M36-r1"]
    ref = scoring_references("development")["M36-r1"]
    pair = compare(pins, data, ref)
    score = pair["diagnostic"]["score"]
    assert score["selections"] == {"F-BEACON": "GLINT.1"}
    assert score["scores"]["GLINT.1"] == 2 and score["missed"] == ["F-BEACON"]
    assert score["duplicate_owners"] == ["F-BEACON"]
    assert "resets_on_clear" in score["hard_failures"]["GLINT.1"]
    assert pair["diagnostic"]["checked"]["selections"] == {}
    assert pair["diagnostic"]["checked"]["missed"] == []
    assert pair["discovery"]["row"]["correct"]
    for key, change in (
        ("row", lambda x: x["budget"].update(timeout_seconds=5)),
        ("function", lambda x: x["usage"].update(model_calls=3)),
        ("hybrid", lambda x: x.update(policy="row")),
        ("hybrid", lambda x: x["components"].pop("planner")),
        ("fixed", lambda x: x["obligations"].pop("guards")),
        ("fixed", lambda x: x["trace"]["queries"].pop()),
        ("fixed", lambda x: x["pool"].append("WAX.1")),
        ("fixed", lambda x: x["observed"].update(approval_eligible=True)),
        ("row", lambda x: x["files"].clear()),
        ("function", lambda x: x.update(runtime_sha256="0" * 64)),
        ("row", lambda x: x["observed"]["coverage"]["logic/logic/B9"].update(length=0)),
        ("row", lambda x: x["usage"].update(candidate_checks=0)),
        ("hybrid", lambda x: x.update(knowledge_hash="sha256:" + "0" * 64)),
    ):
        corrupted = copy.deepcopy(data)
        change(corrupted[key])
        with pytest.raises(ValueError):
            compare(pins, corrupted, ref)
    for key in data:
        with pytest.raises(ValueError):
            compare(pins, {n: v for n, v in data.items() if n != key}, ref)


def test_frozen_pairs_keep_missing_family_and_shortlist_cost(controlled):
    from evals.runners.comparison import compare
    from evals.runners.references import scoring_references

    pins, data = controlled["M32-r1"]
    report = compare(pins, data, scoring_references("development")["M32-r1"])
    assert report["diagnostic"]["missing"] == ["LEVEL-A.1"]
    assert not report["diagnostic"]["complete"]
    assert report["discovery"]["row"]["metrics"]["candidate_before"] == [0, 1]
    assert report["discovery"]["row"]["metrics"]["candidate_after"] == [1, 1]
    assert report["discovery"]["row"]["correct"]
    assert not report["diagnostic"]["checked"]["matches_plan"]
    assert report["diagnostic"]["checked"]["selections"] == {}
    assert report["diagnostic"]["score"]["raw_proposals"]["F-LEVEL"] >= 3


def test_changed_score_cannot_be_rescued_by_consistent_hit_hashes(controlled):
    from evals.runners.comparison import signed
    from evals.runners.references import encode

    _, data = controlled["M36-r1"]
    trace = copy.deepcopy(data["row"]["trace"])
    hit = next(h for q in trace["queries"] for h in q["hits"] if h["contributions"])
    hit["contributions"][0]["sign"] = False
    with pytest.raises(ValueError):
        signed(encode(trace))


def test_signed_deduplication_cancels_disagreement_without_choosing_a_tie(controlled):
    from evals.runners.comparison import signed
    from evals.runners.references import encode

    _, data = controlled["M36-r1"]
    trace = copy.deepcopy(data["row"]["trace"])
    q = next(q for q in trace["queries"] if len(q["hits"]) == 2)
    trace["queries"] = [q]
    for hit in q["hits"]:
        yes = {"reason": "TYPED_MATCH", "lineage_id": "sha256:" + "1" * 64, "sign": 1}
        hit["contributions"] = [yes, yes]
    trace["scores"] = {v: 1 for v in trace["scores"]}
    tied = signed(encode(trace))
    assert tied["selections"] == {}
    assert tied["abstentions"] == {"F-BEACON": "TIE"}
    for hit in q["hits"]:
        hit["contributions"].append(dict(yes, reason="TYPED_MISMATCH", sign=-1))
    trace["scores"] = {v: 0 for v in trace["scores"]}
    cancelled = signed(encode(trace))
    assert cancelled["selections"] == {}
    assert cancelled["abstentions"] == {"F-BEACON": "NONPOSITIVE"}


def test_failure_preserves_order_inventory_and_prevents_success(tmp_path):
    from evals.runners.references import scoring_references
    from evals.runners.study import execute

    def broken(*args, **kwargs):
        raise ValueError("deliberate offline failure")

    out = tmp_path / "attempt"
    assert not execute("development", out, "a" * 40, runner=broken)
    ledger = read_json((out / "manifest.json").read_bytes())
    assert ledger["gate"] is False
    assert set(ledger["orders"]) == set(scoring_references("development"))
    for case in ledger["orders"].values():
        assert set(case["errors"]) == {
            "row",
            "function",
            "hybrid",
            "fixed",
            "score",
            "audit",
            "attributes",
            "rules",
        }
    with pytest.raises(FileExistsError):
        execute("development", out, "a" * 40, runner=broken)


def test_skip_a_pair_is_not_a_smaller_denominator():
    from evals.runners.experiment_report import aggregate

    with pytest.raises(ValueError):
        aggregate("validation", {"one": {}}, expected=["one", "two"])


def test_normalization_totals_must_fit_the_audit_process_before_aggregation():
    from evals.runners.comparison import DISCOVERY, FACTORS
    from evals.runners.experiment_report import COUNTERS, aggregate

    grade = observe(*example())
    usage = dict.fromkeys(COUNTERS, 0)
    usage.update(
        peak_input_tokens=0, search_exhausted=False, input_ns=3, elapsed_ns=7, process_ns=10
    )
    audit = dict(usage, process_ns=20)
    sample = dict(clauses=1, unparsed=0, requirements=1, assertions=1)
    samples = {"with": dict(sample, elapsed_ns=6), "without": dict(sample, elapsed_ns=4)}
    selected = dict(matches_plan=True, selections={}, wrong={}, missed=[])
    case = dict(
        discovery=dict.fromkeys(DISCOVERY, grade),
        resources=dict(dict.fromkeys((*DISCOVERY, *FACTORS), usage), audit=audit),
        unresolved=[],
        diagnostic=dict(
            score=dict(selected, duplicate_owners=[], raw_proposals={}),
            checked=selected,
            complete=True,
            missing=[],
            missing_dependency=False,
            score_ns=1,
            checked_ns=7,
        ),
        controls=dict(
            dict.fromkeys(FACTORS, grade),
            normalization=samples,
            order_check=dict(planner_only=True, validated=True),
        ),
    )
    cases = {grade["case_id"]: case}
    summary = aggregate("development", cases, expected=cases.keys())
    assert summary["gate"] and summary["controls"]["normalization"] == samples
    samples["with"]["elapsed_ns"] = audit["process_ns"] * 100
    with pytest.raises(ValueError, match="Clock disagreement"):
        aggregate("development", cases, expected=cases.keys())


def test_altered_raw_bytes_and_missing_paired_files_are_rejected(tmp_path):
    from evals.runners.references import digest
    from evals.runners.study import check_files

    root = tmp_path / "results"
    root.mkdir()
    names = {"a.json": digest(b"{}"), "a.json.gz": digest(b"abc")}
    (root / "manifest.json").write_text("{}")
    (root / "a.json").write_text("{}")
    with pytest.raises(ValueError):
        check_files(root, names)
    (root / "a.json.gz").write_bytes(b"abx")
    with pytest.raises(ValueError):
        check_files(root, names)
    (root / "a.json.gz").write_bytes(b"abc")
    check_files(root, names)
    (root / "extra").write_text("x")
    with pytest.raises(ValueError):
        check_files(root, names)


def test_resealed_trace_cannot_lose_a_trailing_clause(controlled):
    from evals.runners.comparison import key, measure
    from evals.runners.references import scoring_references

    pins, data = controlled["M32-r1"]
    record = copy.deepcopy(data["row"])
    query = next(q for q in record["trace"]["queries"] if q["document"]["role"] == "logic")
    assert len(query["clauses"]) >= 2
    query["clauses"].pop()
    record.update(trace_hash=key(record["trace"]), row_hit_hash=key(record["trace"]["queries"]))
    with pytest.raises(ValueError, match="clause"):
        measure(pins, record, "row", scoring_references("development")["M32-r1"])


def test_nonzero_model_attempt_cannot_be_called_disabled(controlled):
    from evals.runners.comparison import measure
    from evals.runners.references import scoring_references

    pins, data = controlled["M36-r1"]
    record = copy.deepcopy(data["function"])
    record["advice"] = {"calls": 1}
    with pytest.raises(ValueError):
        measure(pins, record, "function", scoring_references("development")["M36-r1"])


def test_test_inventory_missing_a_policy_never_executes(tmp_path, monkeypatch):
    from evals.runners import run_suite

    called = []
    monkeypatch.setattr(run_suite, "REPORTS", tmp_path)
    monkeypatch.setattr(run_suite, "execute", lambda *a, **k: called.append(a))
    with pytest.raises(ValueError, match="decision"):
        run_suite.run()
    assert called == []


def _sealed_decision(tmp_path, monkeypatch, *, sealed=True):
    from evals.runners import run_suite, study
    from evals.runners.references import digest, encode

    choice = dict(policy="function", split="test")
    raw = encode(choice)
    pins = {"decision": digest(raw)}
    if sealed:
        pins["test"] = "0" * 64
    (tmp_path / "decision.json").write_bytes(raw)
    (tmp_path / "receipts.json").write_bytes(encode(pins))
    monkeypatch.setattr(run_suite, "REPORTS", tmp_path)
    monkeypatch.setattr(study, "REPORTS", tmp_path)
    monkeypatch.setattr(run_suite, "decision", lambda: choice)
    monkeypatch.setattr(run_suite, "git_head", lambda: "f" * 40)
    monkeypatch.setattr(run_suite, "execute", lambda *args, **kwargs: pytest.fail("reopened"))
    verify = Mock(side_effect=ValueError("Invalid synthetic archive"))
    monkeypatch.setattr(run_suite, "verify", verify)
    return run_suite, verify


def test_existing_test_inventory_will_not_relaunch(tmp_path, monkeypatch):
    runner, verify = _sealed_decision(tmp_path, monkeypatch)
    (tmp_path / "test").mkdir()
    with pytest.raises(ValueError, match="^Invalid synthetic archive$"):
        runner.run()
    verify.assert_called_once_with(tmp_path / "test", "test", expected_digest="0" * 64)


def test_existing_test_inventory_without_a_seal_still_blocks_relaunch(tmp_path, monkeypatch):
    runner, verify = _sealed_decision(tmp_path, monkeypatch, sealed=False)
    (tmp_path / "test").mkdir()
    with pytest.raises(ValueError, match="^Missing archive pin$"):
        runner.run()
    verify.assert_not_called()


def test_pinned_limits_and_equal_adoption_rules():
    from evals.runners.study import protocol

    p = protocol()
    assert p["resources"]["model_calls"] == 0
    assert p["quality"]["max_critical_acceptances"] == 0
    assert p["cutoffs"] == dict(default=20, **{"shelf-dial": 1, "paired-beacons": 2})
    assert not p["quality"]["human_timing_available"]
    assert p["quality"]["missing_comparator"] == "retain function"


@pytest.mark.parametrize(
    "mutation",
    [
        "no family",
        "eligible",
        "fixed",
        "no evidence",
        "wrong usage",
        "zero hits",
        "omit block",
        "typed direction",
    ],
)
def test_bound_receipts_do_not_accept_inconsistent_projections(controlled, mutation):
    from evals.runners.comparison import compare, key, signed
    from evals.runners.references import encode, scoring_references

    pins, original = controlled["M36-r1"]
    data = copy.deepcopy(original)
    h = data["hybrid"]
    if mutation == "no family":
        h.update(families={})
        h["observed"].update(checked=[], checks={})
        h["usage"].update(unique_definitions=0, candidate_checks=0, incomplete_comparisons=0)
    if mutation in {"eligible", "fixed"}:
        h = data["fixed"] if mutation == "fixed" else h
        check = h["observed"]["checks"]["GLINT.1"]
        check["eligible"] = True
        for item in check["checks"]:
            item.update(result="PASS", proven_failure=False)
    if mutation == "no evidence":
        for arm, r in data.items():
            if arm != "score":
                r["observed"]["evidence"]["alien"] = "CURRENT_ORDER"
                r["observed"]["fact_inputs"].append("alien")
    if mutation == "wrong usage":
        h["usage"]["unique_definitions"] = False
    if mutation in {"zero hits", "omit block", "typed direction"}:
        for arm in ("row", "fixed"):
            r = data[arm]
            t = r["trace"]
            q = next(q for q in t["queries"] if q["document"]["role"] == "logic")
            if mutation == "zero hits":
                q["disposition"] = "ZERO_HITS"
            if mutation == "omit block":
                lost = next(c for c in q["clauses"] if "extinguish" in c["raw_text"])
                q["clauses"].remove(lost)
                q["blocks"] = [
                    b for b in q["blocks"] if b["block_id"] != lost["source_span"]["block_id"]
                ]
                for hit in q["hits"]:
                    hit["contributions"] = []
                    hit["matches"] = [
                        x for x in hit["matches"] if x["clause_id"] != lost["clause_id"]
                    ]
                t["scores"] = {"GLINT.1": 3, "SHADE.1": -1}
            if mutation == "typed direction":
                for hit in q["hits"]:
                    for c in hit["contributions"]:
                        c["sign"] = -c["sign"]
                        c["reason"] = "TYPED_MATCH" if c["sign"] == 1 else "TYPED_MISMATCH"
                t["scores"] = {"GLINT.1": 4, "SHADE.1": -2}
            r.update(trace_hash=key(t), row_hit_hash=key(t["queries"]))
        data["score"]["result"] = signed(encode(t))
    with pytest.raises(ValueError):
        compare(pins, data, scoring_references("development")["M36-r1"])


def test_replay_measures_effective_pool(controlled):
    _, data = controlled["M32-r1"]
    replay = data["fixed"]
    assert replay["usage"]["unique_expanded"] == len(replay["pool"]) == 3
    assert replay["usage"]["row_queries"] == 0
    assert replay["usage"]["replayed_queries"] == len(data["row"]["trace"]["queries"])


def test_registered_attempt_survives_interruption(tmp_path):
    from evals.runners.study import execute

    calls = []

    def interrupted(*args, **kwargs):
        calls.append(args[1])
        if len(calls) == 2:
            raise KeyboardInterrupt
        return {"distinguishing_record": "synthetic-first-arm"}

    out = tmp_path / "started"
    with pytest.raises(KeyboardInterrupt):
        execute("development", out, "a" * 40, runner=interrupted)
    journal = [read_json(line) for line in (out / "attempt.jsonl").read_bytes().splitlines()]
    assert len(journal[0]["orders"]) == 14 and journal[0]["commit"] == "a" * 40
    assert journal[-1]["event"] == "STARTED" and journal[-1]["arm"] == "function"
    import gzip

    record = read_json(gzip.decompress((out / (calls[0] + ".json.gz")).read_bytes()))
    assert record["row"]["distinguishing_record"] == "synthetic-first-arm"
    with pytest.raises(FileExistsError):
        execute("development", out, "a" * 40, runner=interrupted)


def test_sealed_test_never_reopens_when_artifact_directory_is_missing(tmp_path, monkeypatch):
    runner, verify = _sealed_decision(tmp_path, monkeypatch)
    assert not (tmp_path / "test").exists()
    with pytest.raises(ValueError, match="^Invalid synthetic archive$"):
        runner.run()
    verify.assert_called_once_with(tmp_path / "test", "test", expected_digest="0" * 64)
