"""Explain conflicting fields from a native workbook and a released assignment."""

from copy import deepcopy
from functools import cache

import pytest

from evals.runners.acquire import capture
from evals.runners.disposition import blocker, verify_disposition
from evals.runners.freeze import materialize
from evals.runners.observations import verify_observations
from evals.runners.references import encode, read_json
from synthetic.renderers.review import append_order
from tests.acceptance.test_composition_disposition import _REQUEST, _WIRE
from tests.acceptance.test_decision_inventory import _change_assessment

FIELD = "ALLOCATION_FIELD_CONFLICT"
BOTH = "SET input = supply\nSET steady_supply = TRUE"


@pytest.fixture(scope="module")
def examples(tmp_path_factory):
    folder = tmp_path_factory.mktemp("operands") / "native"
    materialize("development", folder)
    path = folder / "manifest.json"
    index = read_json(path.read_bytes())
    for case, command in {
        "both": BOTH,
        "one": "SET steady_supply = TRUE",
        "agreed": "SET input = CALL-EDGE\nSET steady_supply = FALSE",
        "disputed": "SET input = supply\nSET input = CALL-EDGE",
    }.items():
        rows = [{"A": "Call lamp", "B": command}, {"A": "Stop request", "B": _REQUEST}]
        append_order(folder, case, {"logic": rows, "pins": _WIRE}, index["files"])
    path.write_bytes(encode(index))

    @cache
    def run(name):
        return capture(folder, name, "function", limit=20, audit=False)

    return lambda name: deepcopy(run(name))


def _findings(receipt):
    return [i for i in receipt["source"]["preparation"]["issues"] if i["code"] == FIELD]


@pytest.mark.parametrize(
    "case,fields,stop",
    [
        ("both", ["input", "steady_supply"], True),
        ("one", ["steady_supply"], False),
        ("agreed", [], False),
        ("disputed", [], False),
    ],
)
def test_joint_evidence_explains_each_checked_conflict(examples, case, fields, stop):
    receipt = examples(case)
    verify_observations(receipt)
    source = receipt["source"]
    findings = _findings(receipt)
    assert len(findings) == len(fields)
    assert (source["plan"]["search"]["nodes_visited"] == 0) is stop
    if fields:
        assert not source["report"]["approval_eligible"]
        assert not source["plan"]["selections"]
    for issue, name in zip(findings, fields, strict=True):
        assert issue["resolution_target"] == "F-LAMP"
        assert f"F-LAMP.{name}" in issue["message"]
        assert "RELAY.1" in issue["evidence_ids"]
        for prefix, count in (("CLAUSE-", 3), ("CHECK-", 2)):
            assert sum(ref.startswith(prefix) for ref in issue["evidence_ids"]) == count
        for owner in ("F-CALL", "F-LAMP"):
            [item] = [a for a in source["plan"]["assessments"] if a["function_id"] == owner]
            assert issue["message"] in item["unresolved_questions"]


@pytest.mark.parametrize(
    "change",
    ["omit", "invent", "order", "answer", "owner", "span", "check", "mix", "request", "extra"],
)
def test_new_references_are_explained_before_the_plan_is_considered(examples, change):
    receipt = examples("both")
    issues = receipt["source"]["preparation"]["issues"]
    first, second = _findings(receipt)
    if change == "omit":
        issues.remove(first)
    elif change == "invent":
        receipt = examples("agreed")
        scope = receipt["source"]["order"]["order_snapshot_id"]
        receipt["source"]["preparation"]["issues"].append(
            blocker(scope, FIELD, "F-LAMP", first["evidence_ids"], first["message"])
        )
    elif change == "order":
        issues.reverse()
    else:
        target = first["resolution_target"]
        refs = set(first["evidence_ids"])
        message = first["message"]
        if change == "owner":
            target = "F-CALL"
        elif change == "answer":
            message = second["message"]
        elif change == "mix":
            refs.remove(next(i for i in refs if i.startswith("CHECK-")))
            refs.add(next(i for i in second["evidence_ids"] if i.startswith("CHECK-")))
        elif change == "extra":
            refs.add("uncited")
        else:
            prefix = {"span": "CLAUSE-", "check": "CHECK-", "request": "REQ-"}[change]
            refs.remove(next(i for i in refs if i.startswith(prefix)))
        first.update(blocker(first["scope"], FIELD, target, refs, message))
    with pytest.raises(ValueError, match="Unsubstantiated joint clarification"):
        verify_disposition(receipt)


@pytest.mark.parametrize("owner", ["F-CALL", "F-LAMP", "F-LEVEL"])
def test_resealed_decision_needs_the_questions_on_both_participants_only(examples, owner):
    receipt = examples("both")
    questions = [i["message"] for i in _findings(receipt)]
    _change_assessment(
        receipt, owner, unresolved_questions=questions if owner == "F-LEVEL" else questions[:1]
    )
    with pytest.raises(ValueError, match="Decision inventory contradicts assessed demand"):
        verify_observations(receipt)


def test_changing_the_missing_context_message_is_not_enough(examples):
    record = examples("both")
    issues = record["source"]["preparation"]["issues"]
    [missing] = [i for i in issues if i["code"] == "MISSING_ASSESSMENT_CONTEXT"]
    missing["message"] = "Restore the missing family, rule or search context."
    with pytest.raises(ValueError, match="Unsubstantiated retrieval disposition"):
        verify_disposition(record)
