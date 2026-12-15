"""Grouped Mica endpoints must survive the reviewed library and native order boundary."""

import json
from hashlib import sha256

import pytest

from busconfig.domain.contracts import Function
from busconfig.knowledge.command import compile_command
from busconfig.pipeline import load_release, run_pipeline
from busconfig.retrieval.evidence import build_order_evidence
from busconfig.validation.candidate import check_candidate
from synthetic.inputs import iter_order_inputs
from synthetic.renderers import demo, fixtures
from tests.integration.test_native_profiles import PINS, read, workbook

PINE = dict(controller="PINE", connector="J", pin="9", hardware_revision="R1")
ASPEN = dict(controller="ASPEN", connector="M", pin="8", hardware_revision="R4")
PAIR = "PINE/J.9@R1|ASPEN/M.8@R4"


def _library(path):
    _, _, world = next(iter_order_inputs(fixtures.WORLDS))
    revisions = world["functions"]["F-LEVEL"]["revisions"]
    for revision, first in {
        "LEVEL-A.1": PINE,
        "LEVEL-B.1": dict(controller="PINE", connector="J", pin="9"),
        "LEVEL-C.1": PINE | {"pin": 9},
        "LEVEL-D.1": PINE | {"hardware_revision": "UNKNOWN"},
    }.items():
        revisions[revision].update(bindings=[first, ASPEN], direction="IN", port_role="STEP")
    tags = world["functions"]["F-TAG"]["revisions"]
    third = dict(controller="ELM", connector="C", pin="1", hardware_revision="R2")
    tags["INK.1"].update(harness=[PINE, ASPEN], bindings=[PINE, ASPEN, third])
    tags["INK.2"].update(bindings=[PINE, ASPEN, third | {"extra": "unsupported"}])
    fixtures.save_native(fixtures.library(world), path)
    return world


def _publish(folder, kind="BINDING_LIST", operator="SET_EQUALS"):
    source = folder / "knowledge"
    source.mkdir()
    fixtures.stage_reviewed_knowledge(folder)
    manifest = source / "knowledge-inputs.json"
    inputs = json.loads(manifest.read_bytes())
    library = source / inputs["library"]["original_path"]
    world = _library(library)
    inputs["library"]["byte_hash"] = "sha256:" + sha256(library.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(inputs), encoding="utf-8")
    # This test library has its own reviewed document and definitions.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            demo,
            "REVIEWED_DOCX",
            "sha256:31f3dbf64e2ca0e497a8119e1dcbd7fc2fa770daab7b26e9b6287f1f8b7b2d2c",
        )
        patch.setitem(demo.FIELDS, "bindings", (kind, operator, "Controller endpoint"))
        patch.setitem(demo.FIELDS, "harness", ("BINDING_LIST", "SET_EQUALS", "Harness"))
        patch.setitem(demo.FIELDS, "direction", ("STRING_ID", "EQ", "Direction"))
        patch.setitem(demo.FIELDS, "port_role", ("STRING_ID", "EQ", "Port role"))
        demo._author(source, world)
    assert compile_command(source, folder / "released", publish=True) == 0
    return load_release(folder / "released")


@pytest.fixture(scope="module")
def grouped(tmp_path_factory):
    return _publish(tmp_path_factory.mktemp("grouped"))


def _order(tmp_path, knowledge, endpoints):
    row = PINS | {
        "Controller endpoint": endpoints,
        "Logic description": (
            "Use DIAL-A with a momentary contact. "
            "While awake step 0/2/5/0, otherwise ignore presses."
        ),
    }
    trim = [
        {"Component": label, "Fitted": False, "Socket": "/", "Signed by": "trim desk"}
        for label in ("Aisle and desk beacons", "Route tag", "Stop request", "Call lamp")
    ]
    return read(
        knowledge,
        workbook(tmp_path, "pins", row),
        workbook(tmp_path, "trim", *trim, version="v1"),
    )


def _check(knowledge, context, revision="LEVEL-A.1", target="bindings"):
    candidate = next(c for c in knowledge.config_revisions if c.config_revision_id == revision)
    assessment = check_candidate(context, candidate)
    return next(c for c in assessment.checks if c.operands.target == target)


@pytest.mark.parametrize(
    "endpoints,outcome",
    [
        (PAIR, "PASS"),
        ("ASPEN/M.8@R4|PINE/J.9@R1", "PASS"),
        ("PINE/J.8@R1|ASPEN/M.9@R4", "FAIL"),
        ("PINE/J.9@R1|ASPEN/M.8", "UNKNOWN"),
    ],
)
def test_published_bindings_require_complete_associated_endpoints(
    tmp_path, grouped, endpoints, outcome
):
    order = _order(tmp_path, grouped, endpoints)
    context = build_order_evidence(order, Function(function_id="F-LEVEL"), grouped)
    check = _check(grouped, context)
    assert check.outcome == outcome, check.reason
    fact = next(f for f in order.facts if f.property == "bindings")
    assert {fact.fact_id, *fact.assertion_ids} <= set(check.evidence_ids)
    assert check.operands.order_value == fact.value
    assert (check.counterexample is not None) == (outcome == "FAIL")
    draft = run_pipeline(order, grouped)
    draft.check_binding()
    assert draft.validation.approval_eligible == (outcome == "PASS")
    if outcome == "PASS":
        assert draft.plan.selections == {"F-LEVEL": "LEVEL-A.1"}


def test_unresolved_member_of_one_revision_does_not_define_the_family(tmp_path, grouped):
    order = _order(tmp_path, grouped, PAIR)
    context = build_order_evidence(order, Function(function_id="F-LEVEL"), grouped)
    for revision in ("LEVEL-B.1", "LEVEL-C.1", "LEVEL-D.1"):
        check = _check(grouped, context, revision)
        assert (check.outcome, check.reason) == ("UNKNOWN", "MEMBERS_UNRESOLVED")


def test_another_binding_list_does_not_infer_fields_from_matching_values(tmp_path, grouped):
    description = "SET harness = JSON " + json.dumps([PINE, ASPEN])
    row = PINS | {
        "Function ID": "F-TAG",
        "Controller endpoint": PAIR,
        "Logic description": description,
    }
    order = read(grouped, workbook(tmp_path, "pins", row))
    context = build_order_evidence(order, Function(function_id="F-TAG"), grouped)
    check = _check(grouped, context, "INK.1", "harness")
    assert check.operands.order_value and check.operands.candidate_value
    assert (check.outcome, check.reason) == ("UNKNOWN", "MEMBERS_UNRESOLVED")


def test_generic_set_retains_its_existing_typed_comparison(tmp_path):
    knowledge = _publish(tmp_path, kind="SET")
    order = _order(tmp_path, knowledge, PAIR)
    context = build_order_evidence(order, Function(function_id="F-LEVEL"), knowledge)
    assert _check(knowledge, context).outcome == "PASS"
    assert _check(knowledge, context, "LEVEL-C.1").outcome == "FAIL"


def test_contains_compares_whole_endpoints_and_cannot_hide_malformed_members(tmp_path):
    knowledge = _publish(tmp_path, operator="SET_CONTAINS")
    for endpoints, outcome in [(PAIR, "PASS"), ("PINE/J.8@R1|ASPEN/M.9@R4", "FAIL")]:
        row = PINS | {
            "Function ID": "F-TAG",
            "Controller endpoint": endpoints,
            "Logic description": "FUNCTION F-TAG REQUIRED",
        }
        order = read(knowledge, workbook(tmp_path, "pins", row))
        context = build_order_evidence(order, Function(function_id="F-TAG"), knowledge)
        assert _check(knowledge, context, "INK.1").outcome == outcome
        assert _check(knowledge, context, "INK.2").outcome == "UNKNOWN"


def test_legacy_json_cannot_claim_the_v2_endpoint_schema(tmp_path, grouped):
    row = {
        "Item": "Shelf light",
        "Control description": "SET bindings = JSON " + json.dumps([PINE, ASPEN]),
        "Reset on CLEAR": None,
    }
    order = read(grouped, workbook(tmp_path, "logic", row, version="v1"))
    context = build_order_evidence(order, Function(function_id="F-LEVEL"), grouped)
    check = _check(grouped, context)
    assert check.operands.order_value and check.operands.candidate_value
    assert (check.outcome, check.reason) == ("UNKNOWN", "MEMBERS_UNRESOLVED")


def test_endpoint_group_cannot_supply_another_device_or_function(tmp_path, grouped):
    left = PINS | {"Controller endpoint": PAIR}
    right = PINS | {"Component ID": "SECOND", "Location": "rear", "Device": "Backup pad"}
    other = PINS | {
        "Function ID": "F-TAG",
        "Component ID": "TAG",
        "Device": "Tag light",
        "Logic description": "FUNCTION F-TAG REQUIRED",
        "Location": "front",
    }
    order = read(grouped, workbook(tmp_path, "pins", left, right, other))
    level = build_order_evidence(order, Function(function_id="F-LEVEL"), grouped)
    candidate = next(c for c in grouped.config_revisions if c.config_revision_id == "LEVEL-A.1")
    checks = [
        c for c in check_candidate(level, candidate).checks if c.operands.target == "bindings"
    ]
    assert len({c.instance_id for c in checks}) == 2
    assert sorted(c.outcome for c in checks) == ["PASS", "UNKNOWN"]
    tag = build_order_evidence(order, Function(function_id="F-TAG"), grouped)
    spec = next(s for s in tag.conditions if s.target == "bindings")
    assert not spec.binding_fields
    assert _check(grouped, tag, "INK.1").outcome == "UNKNOWN"


def test_an_explicit_non_v2_schema_keeps_its_own_identifier_domain(tmp_path):
    from tests.integration.test_native_profiles import example_knowledge

    records = [PINE | {"controller": "PINE.top"}, ASPEN]
    knowledge = example_knowledge({"bindings": records})
    row = {
        "Item": "Shelf light",
        "Control description": "SET bindings = JSON " + json.dumps(records),
        "Reset on CLEAR": None,
    }
    order = read(knowledge, workbook(tmp_path, "logic", row, version="v1"))
    context = build_order_evidence(order, Function(function_id="F-LEVEL"), knowledge)
    check = _check(knowledge, context, "M.1")
    assert check.outcome == "PASS", check.reason
