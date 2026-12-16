"""A description cannot assign the row's other evidence to a different function."""

import pytest

from busconfig.domain.contracts import Function
from busconfig.pipeline import run_pipeline
from busconfig.retrieval.candidates import discover_candidates
from busconfig.retrieval.evidence import build_order_evidence
from tests.integration.test_native_profiles import LOGIC, PINS, SWITCH, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources


def extended(folder, role, statement):
    template, label, field = {
        "logic": (LOGIC, "Item", "Control description"),
        "pins": (PINS, "Device", "Logic description"),
        "switches": (SWITCH, "Component", "Functional logic"),
    }[role]
    values = {
        label: "Route tag",
        "Function ID": "F-TAG",
        "Component ID": "MICA-TAG",
        field: statement,
    }
    return workbook(folder, role, template | values)


@pytest.mark.parametrize("role", ["logic", "switches", "pins"])
@pytest.mark.parametrize("statement", ["FUNCTION F-LEVEL REQUIRED", "功能 F-LEVEL 缺席"])
def test_explicit_function_dispute_cites_both_sources_for_each_owner(
    release, tmp_path, role, statement
):
    order = read(release, extended(tmp_path, role, statement))
    [claim] = [c for c in order.clauses if c.raw_text == statement]
    [native] = [a for a in order.assertions if a.property == "Function ID"]
    assert native.value == "F-TAG" and claim.function_id == "F-LEVEL"
    source = {
        claim.clause_id,
        claim.source_span.block_id,
        *claim.assertion_ids,
        *native.source_block_ids,
    }
    for owner in ("F-LEVEL", "F-TAG"):
        [root] = [r for r in order.root_demands if r.function_id == owner]
        assert (root.demand_state, root.resolution) == ("UNDETERMINED", "CONFLICT")
        [issue] = [
            i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == owner
        ]
        assert source <= set(issue.evidence_ids)
        [basis] = [b for b in order.demand_evidence if b.function_id == owner]
        assert source <= set(basis.evidence_ids)
    result = run_pipeline(order, release)
    assert not result.validation.approval_eligible
    assert not result.plan.selections
    assert not any(i.code == "MISSING_ASSESSMENT_CONTEXT" for i in result.validation.issues)


def mixed(folder, version, native, declared, status):
    annotation = f"FUNCTION {declared} {status}"
    if version == "v2":
        row = LOGIC | {"Function ID": native, "Control description": annotation}
    else:
        row = {"Item": native, "Control description": annotation, "Reset on CLEAR": None}
    return workbook(folder, "logic", row, version=version)


@pytest.mark.parametrize("version", ["v1", "v2"])
@pytest.mark.parametrize("status", ["REQUIRED", "ABSENT"])
@pytest.mark.parametrize(
    "native,declared", [("F-TAG", "F-WATER"), ("F-WATER", "F-LEVEL"), ("F-TAG", "F-LEVEL")]
)
def test_both_original_owners_count_before_catalog_lookup(
    release, tmp_path, version, status, native, declared
):
    order = read(release, mixed(tmp_path, version, native, declared, status))
    for policy in ("function", "row", "hybrid"):
        trace = discover_candidates(order, release, policy=policy)
        assert set(trace.confirmed_function_ids) <= {native}
        if policy == "function":
            assert not trace.queries
            continue
        [row] = trace.queries
        assert row.resolved_owner is None
        assert all(m.candidate_field != "exact_owner" for hit in row.hits for m in hit.matches)


@pytest.mark.parametrize("version", ["v1", "v2"])
@pytest.mark.parametrize("status", ["REQUIRED", "ABSENT"])
def test_both_owners_can_read_the_other_claim_without_reassigning_it(
    release, tmp_path, version, status
):
    order = read(release, mixed(tmp_path, version, "F-TAG", "F-LEVEL", status))
    [claim] = [c for c in order.clauses if c.function_id == "F-LEVEL" and c.kind == "DEMAND"]
    for owner in ("F-TAG", "F-LEVEL"):
        context = build_order_evidence(order, Function(function_id=owner), release)
        blocks = {b.block_id: b for b in context.source_blocks}
        assert claim.source_span.block_id in blocks
        assert any(b.raw_text == "F-TAG" for b in blocks.values())
        if claim.requirement_id:
            assert (claim.requirement_id in {r.requirement_id for r in context.requirements}) == (
                owner == "F-LEVEL"
            )


@pytest.mark.parametrize("version", ["v1", "v2"])
@pytest.mark.parametrize("status", ["REQUIRED", "ABSENT"])
def test_disputed_explicit_function_cannot_be_dismissed(site, release, tmp_path, version, status):
    source = mixed(tmp_path, version, "F-TAG", "F-LEVEL", status)
    _, _, decision = run_sources(site, release, [source])
    revision = decision["decision_revision_id"]
    deny_signature(site, decision)
    command = dict(
        kind="demand",
        function_id="F-TAG",
        expected_generation=1,
        expected_decision_revision_id=revision,
        required=False,
        basis="Synthetic fitment schedule",
        reason="Attempt to dismiss a disputed declaration",
    )
    assert (
        site.post("/orders/TRIAL/clarifications", "dismiss", command, 409)["code"]
        == "DEMAND_CONFLICT"
    )
    assert site.get("/orders/TRIAL")["input_generation"] == 1
    for owner in ("F-LEVEL", "F-TAG"):
        detail = site.get(f"/decisions/{revision}/functions/{owner}")
        raw = {b["raw_text"] for b in detail["evidence"]}
        assert {"F-TAG", f"FUNCTION F-LEVEL {status}"} <= raw
