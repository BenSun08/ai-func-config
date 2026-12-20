"""The same current evidence must not acquire two different scopes across Mica layouts."""

import pytest

from busconfig.pipeline import run_pipeline
from tests.integration.test_native_profiles import SWITCH, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources
from tests.integration.test_source_behavior_http import BASE
from tests.level_cases import switch_release

_TAG = ("Route tag", "Aisle and desk beacons", "Stop request", "Call lamp")


def _rows(folder, text, label="Route tag", *, signed=True):
    exclude = [
        {"Component": name, "Fitted": False, "Socket": "/", "Signed by": "trim desk"}
        for name in _TAG
        if signed or name != "Route tag"
    ]
    primary = {"Item": "Shelf light", "Control description": BASE, "Reset on CLEAR": None}
    other = dict(primary, Item=label)
    other["Control description"] = text
    return [
        workbook(folder, "trim", *exclude, version="v1"),
        workbook(folder, "logic", primary, other, version="v1"),
    ]


@pytest.mark.parametrize(
    "field,value",
    [
        ("frame_format", "STANDARD"),
        ("network", "SAND"),
        ("signal", "SILL"),
        ("decoding", "STRIPE"),
        ("communication_id", "FRAME_3"),
        ("connection_mode", "CAN"),
        ("binding", "SAND"),
        ("call_interface", "LIGHT_CALL"),
    ],
)
@pytest.mark.parametrize("space", ["", "  "])
def test_signal_conflicts_with_signed_exclusion_even_without_message_id(
    tmp_path, release, field, value, space
):
    current = f"SET {field} = {value}"
    docs = _rows(tmp_path, "SET lens = RED\n" + space + current)
    order = read(release, *docs)
    [tag] = [r for r in order.root_demands if r.function_id == "F-TAG"]
    [assertion] = [a for a in order.assertions if a.property == field and a.raw_text == current]
    assert (tag.demand_state, tag.resolution) == ("UNDETERMINED", "CONFLICT")
    [finding] = [
        i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == "F-TAG"
    ]
    assert assertion.assertion_id in finding.evidence_ids
    assert not run_pipeline(order, release).validation.approval_eligible


@pytest.mark.parametrize("label", ["Route tag", "F-TAG", "F-WATER"])
@pytest.mark.parametrize("declaration", ["FUNCTION F-LEVEL REQUIRED", "功能 F-LEVEL 必需"])
def test_explicit_demand_must_agree_with_its_native_owner(tmp_path, release, label, declaration):
    order = read(release, *_rows(tmp_path, declaration + "\nSET mechanism = latching", label))
    run = run_pipeline(order, release)
    assert not run.validation.approval_eligible
    assert any(i.code == "SOURCE_CONFLICT" for i in order.issues)


@pytest.mark.parametrize("statement", ["FUNCTION F-LEVEL REQUIRED", "功能 F-LEVEL 缺席"])
def test_both_disputed_owners_keep_the_label_and_clause(tmp_path, release, statement):
    order = read(release, *_rows(tmp_path, statement))
    [demand] = [c for c in order.clauses if c.raw_text == statement]
    [label] = [a for a in order.assertions if a.property == "Item" and a.value == "Route tag"]
    expected = {
        demand.clause_id,
        demand.source_span.block_id,
        *demand.assertion_ids,
        *label.source_block_ids,
        "MICA-ALIAS-TAG-logic.1",
    }
    for owner in ("F-LEVEL", "F-TAG"):
        [root] = [r for r in order.root_demands if r.function_id == owner]
        assert (root.demand_state, root.resolution) == ("UNDETERMINED", "CONFLICT")
        [issue] = [
            i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == owner
        ]
        assert expected <= set(issue.evidence_ids)
        [basis] = [item for item in order.demand_evidence if item.function_id == owner]
        assert expected <= set(basis.evidence_ids)


def test_supported_negative_keeps_its_matching_native_scope(tmp_path, release):
    order = read(release, *_rows(tmp_path, "FUNCTION F-TAG ABSENT"))
    assert not order.issues
    assert run_pipeline(order, release).validation.approval_eligible


@pytest.mark.parametrize("text", ["SET lens = RED", "SET lens = RED\n  SET socket = SAND"])
def test_ordinary_properties_remain_distinct_from_current_wiring(tmp_path, release, text):
    order = read(release, *_rows(tmp_path, text))
    assert run_pipeline(order, release).validation.approval_eligible


@pytest.mark.parametrize(
    "text", ["SET signal = SILL", "FUNCTION F-LEVEL REQUIRED\nSET mechanism = latching"]
)
def test_inconsistent_row_prevents_an_approval(site, tmp_path, release, text):
    _, _, decision = run_sources(site, release, _rows(tmp_path, text))
    deny_signature(site, decision)


def test_adding_a_native_switch_does_not_authorize_a_conflicting_owner(site, tmp_path):
    docs = _rows(tmp_path, "FUNCTION F-LEVEL REQUIRED\nSET mechanism = latching")
    switch = SWITCH | {
        "Component ID": "MICA-SHELF",
        "Controlled state sequence": "0/2/5/0",
        "Functional logic": BASE,
    }
    docs.append(workbook(tmp_path, "switches", switch))
    preview, _, decision = run_sources(site, switch_release(tmp_path), docs)
    for owner in ("F-TAG", "F-LEVEL"):
        assert any(
            issue["code"] == "SOURCE_CONFLICT" and issue["resolution_target"] == owner
            for issue in decision["report"]["issues"]
        )
    deny_signature(site, decision)
    assert site.get("/orders/TRIAL/imports/IN-1") == preview


def test_current_signal_cannot_be_dismissed_by_review(site, tmp_path, release):
    docs = _rows(tmp_path, "SET network = SAND\nSET signal = SILL", signed=False)
    _, _, decision = run_sources(site, release, docs)
    command = dict(
        kind="demand",
        function_id="F-TAG",
        expected_generation=1,
        expected_decision_revision_id=decision["decision_revision_id"],
        required=False,
        basis="Synthetic fitment list",
        reason="Contradict current signal details",
    )
    response = site.post("/orders/TRIAL/clarifications", "dismiss", command, 409)
    assert response["code"] == "DEMAND_CONFLICT"
    assert site.get("/orders/TRIAL")["input_generation"] == 1
    deny_signature(site, decision)


_GROUP = (
    'SET bindings = JSON [{"controller":"PINE","connector":"K","pin":"9","hardware_revision":"R3"},'
    '{"controller":"PINE","connector":"K","pin":"5","hardware_revision":"R3"}]'
)
_ENDPOINT = {
    "controller": "PINE",
    "connector": "K",
    "pin": "STEP",
    "hardware_revision": "R1",
    "port_role": "SILL",
    "direction": "OUT",
}


def _wired(folder, mixed, *, signed=True):
    from tests.integration.test_native_profiles import LOGIC

    if not mixed:
        return _rows(folder, _GROUP, signed=signed)
    text = "\n".join(f"设置 {key} = {value}" for key, value in _ENDPOINT.items())
    extra = LOGIC | {
        "Item": "Route tag",
        "Function ID": "F-TAG",
        "Component ID": "MICA-TAG",
        "Control description": text,
    }
    trim = _rows(folder, text, signed=signed)[0]
    return [trim, workbook(folder, "logic", LOGIC | {"Control description": BASE}, extra)]


@pytest.mark.parametrize("field,value", _ENDPOINT.items())
def test_endpoint_detail_is_current_connection_evidence(tmp_path, release, field, value):
    order = read(release, *_rows(tmp_path, f"SET {field} = {value}"))
    [assertion] = [a for a in order.assertions if a.property == field]
    [conflict] = [
        i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == "F-TAG"
    ]
    assert assertion.assertion_id in conflict.evidence_ids


@pytest.mark.parametrize("mixed", [False, True])
def test_exclusion_of_a_wired_function_retains_every_endpoint(tmp_path, release, mixed):
    order = read(release, *_wired(tmp_path, mixed))
    result = run_pipeline(order, release)
    assert not result.validation.approval_eligible
    [tag] = [d for d in order.root_demands if d.function_id == "F-TAG"]
    assert (tag.demand_state, tag.resolution) == ("UNDETERMINED", "CONFLICT")
    [basis] = [b for b in order.demand_evidence if b.function_id == "F-TAG"]
    properties = set(_ENDPOINT) if mixed else {"bindings"}
    evidence = [a.assertion_id for a in order.assertions if a.property in properties]
    assert len(evidence) == len(properties)
    assert set(evidence) <= set(basis.evidence_ids)


@pytest.mark.parametrize("mixed", [False, True])
@pytest.mark.parametrize("signed", [False, True])
def test_wired_device_cannot_be_excluded_by_signature_or_answer(
    tmp_path, site, release, mixed, signed
):
    docs = _wired(tmp_path, mixed, signed=signed)
    _, _, decision = run_sources(site, release, docs)
    if signed:
        assert any(
            i["code"] == "SOURCE_CONFLICT" and i["resolution_target"] == "F-TAG"
            for i in decision["report"]["issues"]
        )
    else:
        command = dict(
            kind="demand",
            function_id="F-TAG",
            expected_generation=1,
            expected_decision_revision_id=decision["decision_revision_id"],
            required=False,
            basis="Synthetic answer",
            reason="Contradict a current terminal",
        )
        response = site.post("/orders/TRIAL/clarifications", "dismiss", command, 409)
        assert response["code"] == "DEMAND_CONFLICT"
        assert site.get("/orders/TRIAL")["input_generation"] == 1
    deny_signature(site, decision)


@pytest.mark.parametrize("policy,mixed", [(None, False), ("order-link-v5", True)])
def test_old_signature_survives_replay_only(site, release, tmp_path, monkeypatch, policy, mixed):
    from busconfig.domain import order_sources
    from busconfig.orders import linker
    from busconfig.validation import order as validator
    from tests.integration.test_export_api import approve_request
    from tests.integration.test_link_policy_intake import _post

    docs = _wired(tmp_path, mixed)
    with monkeypatch.context() as old:
        for module in (linker, order_sources, validator):
            old.setattr(module, "link_policy", lambda order, registry=None: policy)
        _, _, decision = run_sources(site, release, docs)
        signed = approve_request(site, decision)
    revision = decision["decision_revision_id"]
    assert approve_request(site, decision) == signed
    assert site.get("/decisions/" + revision)["validation_outdated"]
    rejected = _post(site, docs[1:], "partial", status=409, parent=revision)
    assert rejected["code"] == "WORKBOOK_READER_CHANGED"
    assert _post(site, docs, "complete", parent=revision)["input_generation"] == 2
    assert site.runner.repo.snapshot("TRIAL", 2).context["link_policy"] == "order-link-v9"
    assert approve_request(site, decision) == signed


@pytest.mark.parametrize("policy", ["function", "row", "hybrid"])
@pytest.mark.parametrize("declaration", ["FUNCTION F-LEVEL ABSENT", "FUNCTION F-LEVEL REQUIRED"])
def test_disputed_row_keeps_native_family_without_resolving_demand(
    tmp_path, release, policy, declaration
):
    row = {"Item": "Route tag", "Control description": declaration, "Reset on CLEAR": None}
    order = read(release, workbook(tmp_path, "logic", row, version="v1"))
    draft = run_pipeline(order, release, policy=policy)
    assert draft.discovery.confirmed_function_ids == ("F-TAG",)
    assert "F-TAG" in draft.preparation.packets
    if policy == "row":
        [query] = draft.discovery.queries
        assert query.resolved_owner is None
    assert not draft.validation.approval_eligible
    assert not draft.plan.selections
    assert not any(i.code == "MISSING_ASSESSMENT_CONTEXT" for i in draft.validation.issues)
    assert {
        i.resolution_target for i in draft.validation.issues if i.code == "SOURCE_CONFLICT"
    } == {"F-LEVEL", "F-TAG"}
