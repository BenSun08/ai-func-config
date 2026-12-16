"""An incomplete native identity cannot make a conflicting declaration authoritative."""

import pytest

from busconfig.pipeline import run_pipeline
from busconfig.retrieval.candidates import discover_candidates
from tests.integration.test_native_profiles import LOGIC, PINS, SWITCH, read, workbook


@pytest.mark.parametrize(
    "role,owner,missing,statement",
    [
        ("logic", "F-TAG", "UNKNOWN", "FUNCTION F-LEVEL REQUIRED"),
        ("logic", "F-WATER", None, "FUNCTION F-LEVEL ABSENT"),
        ("logic", "F-TAG", "/", "FUNCTION F-WATER REQUIRED"),
        ("pins", "F-TAG", "未知", "功能 F-LEVEL 缺席"),
        ("switches", "F-TAG", None, "FUNCTION F-LEVEL REQUIRED"),
    ],
)
def test_disputed_label_survives_an_incomplete_identity(
    tmp_path, release, role, owner, missing, statement
):
    template, label, field = {
        "logic": (LOGIC, "Item", "Control description"),
        "pins": (PINS, "Device", "Logic description"),
        "switches": (SWITCH, "Component", "Functional logic"),
    }[role]
    row = template | {label: owner, "Function ID": missing, field: statement}
    order = read(release, workbook(tmp_path, role, row))
    [instance] = order.instances
    assert instance.function_id is None
    [claim] = [c for c in order.clauses if c.kind == "DEMAND"]
    expected = {owner, claim.function_id} & set(release.function_ids)
    assert {i.resolution_target for i in order.issues if i.code == "SOURCE_CONFLICT"} == expected
    assert any(i.code == "IDENTITY_INCOMPLETE" for i in order.issues)
    for policy in ("row", "hybrid"):
        trace = discover_candidates(order, release, policy=policy)
        [query] = trace.queries
        assert query.resolved_owner is None
        assert query.hits and all(
            match.candidate_field != "exact_owner" for hit in query.hits for match in hit.matches
        )
        assert set(trace.confirmed_function_ids) == expected
        if role == "switches":
            signs = {c.sign for hit in query.hits for c in hit.contributions}
            assert signs == {0}
        if policy == "hybrid":
            trigger = "UNRESOLVED_MAPPING" if claim.function_id in expected else "RESIDUAL_DEMAND"
            assert query.trigger == trigger


@pytest.mark.parametrize("status", ["REQUIRED", "ABSENT"])
def test_disputed_label_keeps_the_family_and_both_sources(tmp_path, release, status):
    row = LOGIC | {
        "Item": "F-TAG",
        "Function ID": "UNKNOWN",
        "Control description": f"FUNCTION F-LEVEL {status}",
    }
    order = read(release, workbook(tmp_path, "logic", row))
    draft = run_pipeline(order, release)
    assert not draft.validation.approval_eligible and not draft.plan.selections
    assert set(draft.discovery.confirmed_function_ids) == {"F-LEVEL", "F-TAG"}
    for owner in ("F-LEVEL", "F-TAG"):
        packet = draft.preparation.packets[owner]
        assert {c.config_revision_id for c in packet.candidates.candidates} == {
            c.config_revision_id for c in release.config_revisions if c.function_id == owner
        }
        assert {"A4", "C4", "E4"} <= {b.locator.cells[0] for b in packet.context.source_blocks}
        assert packet.context.requirements == (order.requirements if owner == "F-LEVEL" else ())


@pytest.mark.parametrize("label", ["顶灯", "F-LEVEL"])
def test_another_dispute_on_the_same_function_does_not_taint_a_matching_row(
    tmp_path, release, label
):
    row = LOGIC | {"Function ID": "UNKNOWN", "Control description": "FUNCTION F-LEVEL REQUIRED"}
    disputed = row | {"Item": "F-TAG"}
    other = row | {"Item": label, "Component ID": "OTHER"}
    order = read(release, workbook(tmp_path, "logic", disputed, other))
    trace = discover_candidates(order, release, policy="row")
    [plain] = [q for q in trace.queries if any(b.raw_text == "OTHER" for b in q.blocks)]
    assert plain.resolved_owner == "F-LEVEL"
    assert any(m.candidate_field == "exact_owner" for hit in plain.hits for m in hit.matches)
    [query] = discover_candidates(order, release, policy="hybrid").queries
    assert query.trigger == "UNRESOLVED_MAPPING"
    assert any(b.raw_text == "F-TAG" for b in query.blocks)
