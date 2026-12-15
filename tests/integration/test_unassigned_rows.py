"""Every current Mica projection needs an owner, including ordinary v1 workbooks."""

import pytest

from busconfig.domain.order_sources import LINK_POLICY
from busconfig.pipeline import run_pipeline
from tests.integration.test_export_api import approve_request
from tests.integration.test_native_profiles import LOGIC, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources, scoped_trial
from tests.integration.test_source_behavior_http import BASE


def _sources(folder, label, *, mixed=False, current="OTHER", duplicate=False):
    trim = scoped_trial(folder)[0]
    row = {"Item": "Shelf light", "Control description": BASE, "Reset on CLEAR": None}
    if mixed:
        logic = workbook(folder, "logic", LOGIC | {"Control description": BASE})
    else:
        logic = workbook(folder, "logic", row, version="v1")
    pin = {
        "Device": label,
        "Current connection": current,
        "Loom note": "Reed collar",
        "Prior order connection": "BEFORE",
        "Planned use": "LATER",
    }
    rows = [pin, dict(pin)] if duplicate else [pin]
    return [trim, logic, workbook(folder, "pins", *rows, version="v1")]


@pytest.mark.parametrize("label", ["F-WATER", "Pond light", None])
@pytest.mark.parametrize("mixed", [False, True])
def test_all_current_rows_need_catalog_ownership(tmp_path, release, label, mixed):
    docs = _sources(tmp_path, label, mixed=mixed, duplicate=True)
    order = read(release, *docs)
    expected = "F-WATER" if label == "F-WATER" else None
    code = "CATALOG_UNKNOWN_REQUIREMENT" if expected else "UNMAPPED_REQUIREMENT"
    assert len(order.residual_demands) == 2
    assert order.context.link_policy == LINK_POLICY
    assert all(d.function_id in release.function_ids for d in order.root_demands)
    rows = set()
    for item in order.residual_demands:
        assert item.function_id == expected and item.code == code and item.requirement_id is None
        [gap] = [i for i in order.issues if i.resolution_target == item.clause_id]
        assert gap.code == code and gap.issue_id in order.unresolved_items
        assert item.clause_id in gap.evidence_ids
        cells = {b.locator.cells[0] for b in order.source_blocks if b.block_id in gap.evidence_ids}
        [number] = {cell[1:] for cell in cells}
        assert cells == {"A" + number, "B" + number}
        rows.add(number)
    assert rows == {"4", "5"}
    assert not run_pipeline(order, release).validation.approval_eligible


@pytest.mark.parametrize("prefix", ["", "FUNCTION F-WATER REQUIRED\n"])
@pytest.mark.parametrize("statement", ["SET binding = DIAL-A", "SET connection_mode = HARDWIRED"])
def test_one_residual_per_unlisted_row_through_replay(tmp_path, release, prefix, statement):
    row = {
        "Item": "F-WATER",
        "Control description": prefix + statement + "\nSET count = 0",
        "Reset on CLEAR": False,
    }
    order = read(release, workbook(tmp_path, "logic", row, version="v1"))
    [item] = order.residual_demands
    assert item.function_id == "F-WATER"
    assert item.code == "CATALOG_UNKNOWN_REQUIREMENT"
    assert bool(item.requirement_id) == bool(prefix)
    if not prefix:
        [gap] = [i for i in order.issues if i.code == item.code]
        assert {
            b.locator.cells[0] for b in order.source_blocks if b.block_id in gap.evidence_ids
        } == {"A4", "B4", "C4"}
    assert any(f.property == "count" and f.value == 0 and type(f.value) is int for f in order.facts)
    assert any(f.property == "resets_on_clear" and f.value is False for f in order.facts)


@pytest.mark.parametrize(
    "label,mixed,current",
    [
        ("F-WATER", False, "OTHER"),
        ("Pond light", True, "OTHER"),
        ("F-WATER", True, "/"),
        ("Shelf dial", False, "DIAL-A"),
    ],
)
def test_signature_needs_a_mapping_for_current_evidence_only(
    site, tmp_path, release, label, mixed, current
):
    docs = _sources(tmp_path, label, mixed=mixed, current=current)
    preview, run, decision = run_sources(site, release, docs)
    if current == "OTHER":
        code = "CATALOG_UNKNOWN_REQUIREMENT" if label == "F-WATER" else "UNMAPPED_REQUIREMENT"
        assert code in {i["code"] for i in preview["issues"]}
        assert run["status"] == "WAITING_REVIEW"
        deny_signature(site, decision)
    else:
        assert decision["selections"] == {"F-LEVEL": "LEVEL-A.1"}
        assert approve_request(site, decision)["validation_hash"] == decision["validation_hash"]


@pytest.mark.parametrize("field", ["Item", "Device", "Component"])
def test_assignment_named_like_a_label_cannot_supply_the_row_owner(tmp_path, release, field):
    row = {
        "Item": "Pond light",
        "Control description": f"SET {field} = F-LEVEL\nSET count = 0",
        "Reset on CLEAR": None,
    }
    order = read(release, workbook(tmp_path, "logic", row, version="v1"))
    [item] = order.residual_demands
    assert item.code == "UNMAPPED_REQUIREMENT" and item.function_id is None
    assert all(instance.function_id is None for instance in order.instances)
