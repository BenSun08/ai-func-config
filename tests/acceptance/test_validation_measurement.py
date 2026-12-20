"""Reconcile paper diagnostics and competing workbook and allocated operands."""

from copy import deepcopy
from pathlib import Path

import pytest

from evals.runners import measurement, study
from evals.runners.acquire import capture
from evals.runners.comparison import _choice
from evals.runners.composition_evidence import representatives
from evals.runners.disposition import blocker, verify_disposition
from evals.runners.freeze import materialize
from evals.runners.local_evidence import assignments
from evals.runners.observations import verify_observations
from evals.runners.records import key
from evals.runners.references import digest, encode, read_json, scoring_references
from synthetic.renderers.review import append_order
from tests.acceptance.test_composition_disposition import _REQUEST, _WIRE
from tests.acceptance.test_observed_integrity import _refresh

FIRST = Path(__file__).resolve().parents[2] / "evals/reports/v0.1-first/validation"
FAILURE = "e6b7714ee0923487241a1338376278a56bb8b3a1c18d2c036c6a355a0e8c14b9"


def test_diagnostic_uses_optional_paper_codes_without_changing_the_reference():
    paper = {"acceptable_plans": [{}], "unresolved": ["F-TAG"]}
    assert _choice({}, paper)["required_issues"] == []
    assert "required_issues" not in paper
    paper["required_issues"] = ["AMBIGUOUS_CHOICE"]
    assert _choice({}, paper)["required_issues"] == ["AMBIGUOUS_CHOICE"]


@pytest.fixture(scope="module")
def conflict():
    return study._observation(FIRST / "alder-32.json.gz")["function"]


def _lamp(receipt):
    source = receipt["source"]
    packet = source["preparation"]["packets"]["F-LAMP"]
    measurement.packet(
        receipt, "F-LAMP", packet, assignments(source), representatives(source["order"])
    )


def test_a_legacy_capture_cannot_explain_the_new_build(conflict):
    from evals.runners.acquire import runtime_hash

    current = deepcopy(conflict)
    current["runtime_sha256"] = runtime_hash()
    with pytest.raises(ValueError, match="Unsubstantiated joint clarification"):
        verify_observations(current)


def test_a_legacy_build_cannot_replace_a_current_receipt(conflict):
    from evals.runners.acquire import runtime_hash
    from evals.runners.comparison import measure

    ledger = read_json(study._artifact(FIRST / "manifest.json"))
    pins = ledger["orders"][conflict["observed"]["case_id"]]["pins"]
    pins["software"]["runtime"] = runtime_hash()
    with pytest.raises(ValueError, match="Uncontrolled factor on function"):
        measure(pins, conflict, "function", {})


def test_a_direct_exclusion_can_have_conflicting_allocated_evidence(conflict):
    _lamp(conflict)


def test_unproven_excluded_revision_stops_the_preparation(conflict):
    verify_disposition(conflict)
    prep = conflict["source"]["preparation"]
    [stop] = [i for i in prep["issues"] if i["code"] == "MISSING_ASSESSMENT_CONTEXT"]
    assert stop["evidence_ids"] == ["F-LAMP"]
    assert not prep["completeness"]["complete"]
    assert conflict["source"]["plan"]["search"]["nodes_visited"] == 0
    assert not conflict["observed"]["approval_eligible"]


@pytest.mark.parametrize("name", sorted(scoring_references("validation")))
def test_first_failed_measurements_can_be_diagnosed_from_saved_records(name):
    # No application call. The first attempt remains a failure, even when
    # a corrected reader can now explain all eight observations.
    raw = study._artifact(FIRST / "manifest.json")
    assert digest(raw) == FAILURE
    ledger = read_json(raw)
    original = ledger["orders"][name]
    assert ledger["gate"] is False and "measurement" in original["errors"]
    row = name + ".json.gz"
    assert digest(study._artifact(FIRST / row)) == ledger["files"][row]
    observations = study._observation(FIRST / row)
    paper = scoring_references("validation")[name]
    result = study._record(original["pins"], observations, paper, ledger["policy"])
    assert set(result["artifacts"]) == set(observations)
    for replay in ("checked", "score"):
        assert result["diagnostic"][replay]["required_issues"] == paper.get("required_issues", [])
    if name == "alder-32":
        for arm, grade in result["discovery"].items():
            assert not grade["correct"]
            assert grade["metrics"]["correct_unresolved"] == [0, 1]
            assert not result["observations"][arm]["eligible"]


@pytest.mark.parametrize(
    "change,reason",
    [
        ("failure_ref", "Unverified workbook exclusion"),
        ("native_value", "Unverified workbook exclusion"),
        ("subject", "Wrong requirement assignment"),
        ("claim", "Different field references"),
        ("allocation", "Different field references"),
        ("candidate", "Different source or definition operand"),
        ("operand", "Different source or definition operand"),
        ("reason", "Unsupported field result"),
        ("outcome", "Unsupported field result"),
    ],
)
def test_conflict_needs_both_sides_and_the_exact_allocation(conflict, change, reason):
    record = deepcopy(conflict)
    prep = record["source"]["preparation"]
    lamp = prep["packets"]["F-LAMP"]
    options = lamp["candidates"]
    [failure] = options["exclusions"][0]["comparisons"]
    group = prep["assessments"][key(lamp["context"])]
    [candidate] = [a for a in group if a["config_revision_id"] == "PULSE.1"]
    [check] = [c for c in candidate["checks"] if c.get("operands", {}).get("target") == "input"]
    assert check["outcome"] == "UNKNOWN" and check["reason"] == "ORDER_CONFLICT"
    if change == "failure_ref":
        failure["evidence_ids"].pop()
    elif change == "native_value":
        failure["order_value"] = "CALL-EDGE"
    elif change == "subject":
        check["instance_id"] = "different"
    elif change == "claim":
        check["evidence_ids"].remove(failure["evidence_ids"][0])
    elif change == "allocation":
        check["evidence_ids"].remove("RELAY.1")
    elif change == "candidate":
        check["operands"]["candidate_value"] = "supply"
    elif change == "operand":
        check["operands"]["order_value"] = "supply"
    elif change == "reason":
        check["reason"] = "ORDER_MISSING"
    else:
        check["outcome"] = "FAIL"
    options["material_hash"] = key({k: v for k, v in options.items() if k != "material_hash"})
    _refresh(record)
    with pytest.raises(ValueError, match=reason):
        verify_observations(record)


@pytest.mark.parametrize("change", ["owner", "omission", "message", "visited"])
def test_a_preparation_stop_needs_the_excluded_family(conflict, change):
    source = deepcopy(conflict)
    prep = source["source"]["preparation"]
    stop = next(i for i in prep["issues"] if i["code"] == "MISSING_ASSESSMENT_CONTEXT")
    if change == "owner":
        stop.update(
            blocker(stop["scope"], stop["code"], "preparation", ["F-CALL"], stop["message"])
        )
    elif change == "omission":
        prep["issues"].remove(stop)
    elif change == "message":
        stop["message"] = "Unrelated reason"
    else:
        source["source"]["plan"]["search"]["nodes_visited"] = 1
    _refresh(source)
    expected = "Searched despite" if change == "visited" else "Unsubstantiated retrieval"
    with pytest.raises(ValueError, match=expected):
        verify_disposition(source)


@pytest.mark.parametrize(
    "value,joint,short,missing",
    [
        ("supply", False, False, []),
        ("CALL-EDGE", True, False, []),
        ("supply", True, False, ["F-LAMP"]),
        ("LOCAL", True, True, ["F-LAMP", "unresolved-retrieval"]),
    ],
)
def test_direct_and_joint_lamp_inputs_on_native_development_cases(
    tmp_path, value, joint, short, missing
):
    folder = tmp_path / "inputs"
    materialize("development", folder)
    path = folder / "manifest.json"
    manifest = read_json(path.read_bytes())
    command = "SET input = " + value
    if not joint:
        command = "FUNCTION F-LAMP REQUIRED\n" + command
    rows = [{"A": "Call lamp", "B": command}]
    if joint:
        rows.append({"A": "Stop request", "B": _REQUEST})
    if short:
        rows.append({"A": "Unrecognized", "B": "SET output = CALL-LIGHT"})
    tables = {"logic": rows}
    if joint:
        tables["pins"] = _WIRE
    name = "lamp-direct"
    append_order(folder, name, tables, manifest["files"])
    path.write_bytes(encode(manifest))
    row = capture(
        folder, name, "row" if short else "function", limit=1 if short else 20, audit=False
    )

    def verify(receipt, refs):
        verify_observations(receipt)
        issues = receipt["source"]["preparation"]["issues"]
        assert [i["evidence_ids"] for i in issues if i["code"] == "MISSING_ASSESSMENT_CONTEXT"] == (
            [refs] if refs else []
        )

    verify(row, missing)
    if short:
        fixed = capture(folder, name, "fixed", limit=1, audit=False, trace=encode(row["trace"]))
        assert "PULSE.1" in fixed["missing"]
        # DC.1 has the same input conflict but a separate mandatory supply failure.
        dc = fixed["observed"]["checks"]["DC.1"]["checks"]
        assert any(c["field"] == "steady_supply" and c["proven_failure"] for c in dc)
        verify(fixed, ["unresolved-retrieval"])


def test_second_protocol_pins_the_failure_without_replacing_any_original():
    protocol = study.protocol()
    assert protocol["measurement_version"] == 2
    assert protocol["first_attempt"]["validation/manifest.json"] == FAILURE
    assert protocol["first_attempt"]["protocol.json"] == (
        "c4bda282f9063f6098d692fd17074b21ced3a3a1fdcc73481865a601ba3268a0"
    )


@pytest.mark.parametrize(
    "changed",
    [
        "protocol.json",
        "development/summary.md",
        "validation/alder-32.json.gz",
        "validation/manifest.json",
        "validation/summary.json",
        "validation/attempt.jsonl",
    ],
)
def test_first_measurement_cannot_be_rewritten_as_a_success(tmp_path, changed):
    from shutil import copytree

    folder = copytree(FIRST.parent, tmp_path / "attempt")
    old = study.first_attempt(folder)
    assert old["validation/manifest.json"] == FAILURE
    (folder / changed).write_bytes(b'{"gate":true}')
    with pytest.raises(ValueError, match="First measurement|Raw artifact|extra artifact"):
        study.first_attempt(folder)
