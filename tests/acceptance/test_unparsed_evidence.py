"""Only an original clause can justify an interpretation question or a residual."""

from copy import deepcopy

import pytest

from evals.runners import acquire
from evals.runners.comparison import measure
from evals.runners.observations import verify_observations
from tests.acceptance import test_observation_scope as scope
from tests.acceptance.test_native_clauses import _inject
from tests.acceptance.test_observation_scope import _capture

development = scope.development


@pytest.mark.parametrize(
    "code",
    [
        "UNPARSED_REQUIREMENT",
        "UNKNOWN_REQUIRED_FIELD",
        "EXTRA_QUESTION",
    ],
)
def test_a_parsed_clause_cannot_gain_a_foreign_question(development, tmp_path, monkeypatch, code):
    fault = f"""
from busconfig.domain import order_linking
join = order_linking._link_rows
def altered(order, observations, disputed):
    canonical, links, issues = join(order, observations, disputed)
    claim = next(c for c in order.clauses if c.requirement_id)
    issues.append(order_linking.issue({code!r}, order.order_snapshot_id, claim.clause_id,
        [claim.clause_id, claim.source_span.block_id], "Confirm the unparsed requirement."))
    return canonical, links, issues
order_linking._link_rows = altered
"""
    pins, record, ref = _capture("E19", development, tmp_path, monkeypatch, fault)
    order = record["source"]["order"]
    [item] = [i for i in order["issues"] if i["code"] == code]
    assert not order.get("source_issue_ids") and not order.get("residual_demands")
    assert any(
        c["clause_id"] == item["resolution_target"] and c["disposition"] == "PARSED"
        for c in order["clauses"]
    )
    with pytest.raises(ValueError, match="native source issue"):
        measure(pins, record, "function", ref)


def test_a_real_dispute_cannot_ask_an_unrelated_question(development, tmp_path, monkeypatch):
    fault = """
from busconfig.domain import order_linking
original = order_linking.issue
def altered(code, scope, target, refs, message):
    if code == "SOURCE_CONFLICT":
        message = "Is this disputed current value a signal?"
    return original(code, scope, target, refs, message)
order_linking.issue = altered
"""
    pins, record, ref = _capture("E19", development, tmp_path, monkeypatch, fault)
    assert any("a signal?" in i["message"] for i in record["source"]["order"]["issues"])
    with pytest.raises(ValueError, match="native source issue"):
        measure(pins, record, "function", ref)


@pytest.fixture(scope="module")
def missing_template(development):
    folder, _, _ = development
    record = acquire.capture(folder, "fields", "function", limit=20, audit=False)
    return record


def test_actual_baseline_and_residual_clauses_survive(missing_template):
    record = missing_template
    order = record["source"]["order"]
    assert {"BASELINE_MISSING", "CATALOG_UNKNOWN_REQUIREMENT", "UNPARSED_REQUIREMENT"} <= {
        i["code"] for i in order["issues"]
    }
    verify_observations(record)


@pytest.mark.parametrize("change", ["missing", "target", "source", "reason", "released"])
def test_absent_composition_is_bound_to_request_and_library(missing_template, change):
    from evals.runners.disposition import verify_disposition
    from evals.runners.records import _identifier

    record = deepcopy(missing_template)
    source = record["source"]
    [request] = [r for r in source["order"]["requirements"] if r.get("composition")]
    assert request["composition"]["pattern"] == "PAIR"
    verify_disposition(record)
    if change == "released":
        [template] = source["knowledge"]["contents"]["compositions"]
        template["requirement_pattern"] = "PAIR"
    else:
        for stage in ("preparation", "plan", "report"):
            issues = source[stage]["issues"]
            [issue] = [i for i in issues if i["code"] == "UNSUPPORTED_COMPOSITION"]
            assert issue["resolution_target"] == request["requirement_id"]
            assert issue["evidence_ids"] == request["source_assertion_ids"]
            if change == "missing":
                issues.remove(issue)
                continue
            if change == "target":
                issue["resolution_target"] = request["scope"]
            elif change == "source":
                issue["evidence_ids"] = []
            else:
                issue["message"] = "Excluded composition participant"
            issue["issue_id"] = _identifier(
                issue["code"], issue["scope"], issue["resolution_target"], issue["evidence_ids"]
            )
    with pytest.raises(ValueError, match="composition disposition"):
        verify_disposition(record)


def test_residual_owner_is_bound_to_its_own_clause(development, tmp_path, monkeypatch):
    folder, _, _ = development
    _inject(
        tmp_path,
        monkeypatch,
        """
from busconfig.domain import order_linking
original = order_linking.build_demands
def altered(*args):
    result = original(*args)
    head, *others = result["residual_demands"]
    result["residual_demands"] = (head.model_copy(update={"function_id": "F-CALL"}), *others)
    return result
order_linking.build_demands = altered
""",
    )
    record = acquire.capture(folder, "fields", "function", limit=20, audit=False)
    assert record["source"]["order"]["residual_demands"][0]["function_id"] == "F-CALL"
    with pytest.raises(ValueError, match="residual"):
        verify_observations(record)


@pytest.mark.parametrize("issue", ["BASELINE_MISSING", "CATALOG_UNKNOWN_REQUIREMENT"])
def test_actual_requirement_question_needs_its_own_source(
    development, tmp_path, monkeypatch, issue
):
    folder, _, _ = development
    _inject(
        tmp_path,
        monkeypatch,
        f"""
from busconfig.domain import order_demands
make = order_demands.issue
def altered(code,scope,target,refs,message):
    evidence = [target] if code == {issue!r} else refs
    return make(code,scope,target,evidence,message)
order_demands.issue = altered
""",
    )
    record = acquire.capture(folder, "fields", "function", limit=20, audit=False)
    assert any(
        i["code"] == issue and i["evidence_ids"] == [i["resolution_target"]]
        for i in record["source"]["order"]["issues"]
    )
    with pytest.raises(ValueError, match="native source issue"):
        verify_observations(record)
