"""Release gates must fail even when a bad record looks internally consistent."""

import copy

import pytest

from evals.runners.judge import observe, summarize
from evals.runners.references import read_json, references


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
        "residuals": [],
        "raw": ["LEVEL-B.1"],
        "expanded": ["LEVEL-A.1", "LEVEL-B.1"],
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
    assert not bad["correct"] and not summarize([bad])["gate"]
    observed["decisions"] = [["F-LEVEL", "LEVEL-B.1"]]
    bad = observe(gold, observed)
    assert not bad["correct"] and bad["wrong"] == [["F-LEVEL", "LEVEL-B.1"]]
    assert not summarize([bad])["gate"]
    observed["decisions"] = [["F-LEVEL", "DC.1"]]
    assert "wrong owner" in observe(gold, observed)["failures"]


def test_evaluator_detects_hidden_residual_demand():
    gold, observed = example()
    gold.update(residuals=["logic/logic/B5"], approval_eligible=False)
    observed["approval_eligible"] = False
    entry = observe(gold, observed)
    assert "residual mismatch" in entry["failures"]
    assert not summarize([entry])["gate"]
    observed["residuals"] = ["logic/logic/B5"]
    assert observe(gold, observed)["correct"]
    observed["approval_eligible"] = True
    bad = observe(gold, observed)
    assert bad["metrics"]["wrong_acceptance"] == [1, 1]
    assert not summarize([bad])["gate"]


def test_always_abstain_baseline_is_not_success():
    gold, observed = example()
    observed.update(decisions=[], approval_eligible=False, issues=["MISSING_REQUIRED_SELECTION"])
    observed["assessments"]["F-LEVEL"][1] = "NEEDS_EVIDENCE"
    entry = observe(gold, observed)
    result = summarize([entry])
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
    actual["issues"] = ["UNCOVERED_REQUIREMENT"]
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
            summarize(group)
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
    result["joins"] = [["a", "b"], ["b", "c"], ["c", "d"]]
    entry = observe(ref, result)
    assert entry["metrics"]["join_precision"] == [1, 2]
    assert entry["metrics"]["join_recall"] == [1, 1]
    assert entry["wrong_joins"] == [("a", "d")]
    assert len(entry["unscored_joins"]) == 3
    result["evidence"]["logic/logic/B4"] = "PLANNED_USE"
    assert observe(ref, result)["metrics"]["evidence_recall"] == [0, 1]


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
    result["decisions"].append(["F-TAG", "WAX.1"])
    entry = observe(ref, result)
    assert not entry["correct"] and not summarize([entry])["gate"]
    assert entry["selection_corrections"] == 1
    result["decisions"][0][1] = "LEVEL-B.1"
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
