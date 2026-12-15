"""Unchanged workbook bytes cannot authorize a change in packet or demand scope."""

import pytest

from evals.runners.comparison import measure
from tests.acceptance import test_observation_scope as scope
from tests.acceptance.test_observation_scope import _capture

development = scope.development


@pytest.mark.parametrize(
    "name,change", [("M41-r1", "swap"), ("E01", "short"), ("complete", "extra")]
)
def test_each_demand_cites_exactly_its_own_native_support(
    development, tmp_path, monkeypatch, name, change
):
    fault = f"""
from dataclasses import replace
from busconfig.domain import order_demands
collect = order_demands._policy_claims
def misplaced(*args):
    collect(*args)
    claims = args[-1]
    if {change!r} == "swap":
        a, b = claims["F-CALL"][0], claims["F-LAMP"][0]
        claims["F-CALL"][0] = replace(a, evidence=b.evidence)
        claims["F-LAMP"][0] = replace(b, evidence=a.evidence)
    else:
        item = claims["F-LEVEL"][0]
        keep = (item.evidence[0],) if {change!r} == "short" else (*item.evidence, "extra")
        claims["F-LEVEL"][0] = replace(item, evidence=keep)
order_demands._policy_claims = misplaced
"""
    pins, record, ref = _capture(name, development, tmp_path, monkeypatch, fault)
    bases = record["source"]["order"]["demand_evidence"]
    assert any(d["evidence_ids"] for d in bases)
    with pytest.raises(ValueError, match="demand evidence"):
        measure(pins, record, "function", ref)


@pytest.mark.parametrize(
    "name,change",
    [
        ("E19", "clarifications"),
        ("E19", "unanswered_questions"),
        ("E19", "unresolved_items"),
        ("M36-r1", "invented"),
        ("M35-r1", "invented"),
        ("E01", "signal_ids"),
        ("M36-r1", "bindings"),
    ],
)
def test_candidate_questions_and_issues_come_from_the_parent_order(
    development, tmp_path, monkeypatch, name, change
):
    fault = f"""
from busconfig.retrieval import candidates, evidence, preparation
from busconfig.validation import composition, constraints
from busconfig.domain.order_sources import issue
build = evidence._build_order_evidence
def altered(*args):
    context = build(*args)
    if {change!r} == "invented":
        problem = issue("SOURCE_CONFLICT", context.order_snapshot_id,
                        context.instances[0].instance_id, [context.source_blocks[0].block_id],
                        "Review another value.")
        update = dict(issues=(problem,), unresolved_items=(problem.issue_id,))
    elif {change!r} == "signal_ids":
        update = dict(signal_ids=("INVENTED",))
    elif {change!r} == "bindings":
        from busconfig.domain.contracts import SignalBinding
        update = dict(bindings=(SignalBinding(
            binding_id="OTHER", signal_role="source", source_entity_id="a", target_entity_id="b",
            controller_id=None, network_id=None, interface=None, polarity=None,
            evidence_ids=(context.source_blocks[0].block_id,)
        ),))
    else:
        update = {{{change!r}: ()}}
    result = context.model_copy(update=update)
    return result.model_copy(update={{"projection_hash": result.projection_digest()}})
for module in (candidates, evidence, preparation, composition, constraints):
    module._build_order_evidence = altered
"""
    pins, record, ref = _capture(name, development, tmp_path, monkeypatch, fault)
    packets = record["source"]["preparation"]["packets"]
    assert packets
    if change == "invented":
        assert not record["source"]["order"]["issues"]
        assert packets["F-BEACON"]["context"]["issues"][0]["code"] == "SOURCE_CONFLICT"
    with pytest.raises(
        ValueError,
        match=f"packet {'issues' if change == 'invented' else change}",
    ):
        measure(pins, record, "function", ref)


@pytest.fixture(scope="module")
def real_audit(development):
    from evals.runners.acquire import capture

    folder, pins, refs = development
    pin = pins["E01"]
    audit = capture(folder, "E01", "function", limit=pin["k"], audit=True)
    assert measure(pin, audit, "audit", refs["E01"])["correct"]
    return pin, audit, refs["E01"]


@pytest.mark.parametrize("keep", ["all", "normalization", "native_receipts", "order_check"])
def test_independent_discovery_cannot_reuse_an_audit_capture(real_audit, keep):
    pins, audit, ref = real_audit
    extra = {"normalization", "native_receipts", "order_check"}
    record = {k: v for k, v in audit.items() if k not in extra or keep in (k, "all")}
    with pytest.raises(ValueError, match="audit fields"):
        measure(pins, record, "function", ref)
    if keep != "all":
        with pytest.raises(ValueError, match="audit fields"):
            measure(pins, record, "audit", ref)
