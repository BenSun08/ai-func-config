"""Two different native identifiers cannot cancel each other, even in a complete order."""

import pytest

from busconfig.domain.contracts import Function
from busconfig.pipeline import run_pipeline
from busconfig.retrieval.candidates import discover_candidates
from busconfig.retrieval.evidence import build_order_evidence
from tests.integration.test_native_profiles import LOGIC, PINS, SWITCH, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial
from tests.integration.test_source_behavior_http import BASE


def _logic(folder, label, extra=""):
    trim = scoped_trial(folder)[0]
    text = BASE + ("\n" + extra if extra else "")
    row = LOGIC | {"Item": label, "Control description": text}
    return [trim, workbook(folder, "logic", row)]


@pytest.mark.parametrize("label", ["F-TAG", "F-WATER", "F-LEVEL", "Cabin lights", "F-level"])
@pytest.mark.parametrize("extra", ["", "FUNCTION F-LEVEL REQUIRED"])
def test_function_label_cannot_disappear_behind_an_explicit_column(tmp_path, release, label, extra):
    order = read(release, *_logic(tmp_path, label, extra))
    draft = run_pipeline(order, release)
    if label in {"F-LEVEL", "Cabin lights", "F-level"}:
        assert not order.issues
        assert draft.validation.approval_eligible
        assert dict(draft.plan.selections) == {"F-LEVEL": "LEVEL-A.1"}
        return
    assert not draft.validation.approval_eligible
    assert not draft.plan.selections
    assert any(i.code == "SOURCE_CONFLICT" for i in draft.validation.issues)
    assert "F-LEVEL" in draft.preparation.packets


@pytest.mark.parametrize(
    "role,label,source",
    [("logic", "Item", LOGIC), ("pins", "Device", PINS), ("switches", "Component", SWITCH)],
)
@pytest.mark.parametrize(
    "left,right", [("F-TAG", "F-LEVEL"), ("F-WATER", "F-LEVEL"), ("F-LEVEL", "F-WATER")]
)
def test_keep_all_disputed_sources_without_resolving_the_row(
    tmp_path, release, role, label, source, left, right
):
    order = read(release, workbook(tmp_path, role, source | {label: left, "Function ID": right}))
    [instance] = order.instances
    assert instance.function_id is None
    refs = {a.source_block_ids[0] for a in order.assertions if a.property in {label, "Function ID"}}
    assert len(refs) == 2
    for owner in {left, right, "F-LEVEL"} & set(release.function_ids):
        [root] = [r for r in order.root_demands if r.function_id == owner]
        assert (root.demand_state, root.resolution) == ("UNDETERMINED", "CONFLICT")
        [basis] = [b for b in order.demand_evidence if b.function_id == owner]
        assert refs <= set(basis.evidence_ids)
        packet = build_order_evidence(order, Function(function_id=owner), release)
        assert refs <= {b.block_id for b in packet.source_blocks}
        if owner != "F-LEVEL":
            assert not packet.requirements
    for policy in ("row", "hybrid"):
        [query] = discover_candidates(order, release, policy=policy).queries
        assert query.resolved_owner is None
        assert all(m.candidate_field != "exact_owner" for hit in query.hits for m in hit.matches)


def test_signed_negative_cannot_hide_a_contradictory_function_label(site, tmp_path, release):
    _, _, decision = run_sources(
        site, release, _logic(tmp_path, "F-TAG", "FUNCTION F-LEVEL REQUIRED")
    )
    deny_signature(site, decision)
    revision = decision["decision_revision_id"]
    for owner in ("F-LEVEL", "F-TAG"):
        detail = site.get(f"/decisions/{revision}/functions/{owner}")
        assert {"F-TAG", "F-LEVEL"} <= {b["raw_text"] for b in detail["evidence"]}
        command = dict(
            kind="demand",
            function_id=owner,
            expected_generation=1,
            expected_decision_revision_id=revision,
            required=owner == "F-LEVEL",
            basis="Description",
            reason="Try to choose a source",
        )
        assert (
            site.post("/orders/TRIAL/clarifications", "dismiss-" + owner, command, 409)["code"]
            == "DEMAND_CONFLICT"
        )
    assert site.get("/orders/TRIAL")["input_generation"] == 1
