"""A new obligation cannot erase a conflicting current claim."""

from shutil import copytree

import pytest

from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
from busconfig.orders.mica import INTERFACE
from busconfig.pipeline import run_pipeline
from busconfig.retrieval.candidates import discover_candidates
from busconfig.retrieval.evidence import prepare_assessments
from busconfig.selection.planner import plan_selection
from busconfig.validation.composition import released_templates, verify_composition
from busconfig.validation.constraints import OrderConstraints
from busconfig.validation.order import validate_order
from synthetic.renderers.review import TAG, render_indicator_rules, render_lamp_demand
from tests.integration.test_native_profiles import LOGIC, read, workbook
from tests.integration.test_native_profiles_http import deny_signature, run_sources
from tests.integration.test_scoped_claims import _rows

REQUEST = (
    "Powered and initially idle, count on the press edge and light the lamp within 12 ms. "
    "Hold until ACK, then clear within 12 ms. Input edges are at least 30 ms apart."
)
JOINT = {"F-CALL": "SEND.1", "F-LAMP": "PULSE.1"}
ABSENT = "FUNCTION F-LAMP ABSENT"


def _trim(folder, *names):
    return workbook(
        folder,
        "trim",
        *(
            {"Component": name, "Fitted": False, "Socket": "/", "Signed by": "trim desk"}
            for name in ("Aisle and desk beacons", "Shelf light", *names)
        ),
        version="v1",
    )


def _logic(folder, rows, version="v1"):
    if version == "v1":
        fields = [
            {"Item": name, "Control description": text, "Reset on CLEAR": None}
            for name, _, _, text in rows
        ]
    else:
        fields = [
            LOGIC
            | {
                "Item": name,
                "Function ID": owner,
                "Component ID": device,
                "Control description": text,
            }
            for name, owner, device, text in rows
        ]
    return workbook(folder, "logic", *fields, version=version)


def _relay(folder, text, version, other=False):
    trim = _trim(folder, "Route tag", *(["Call lamp"] if other else []))
    pins = workbook(
        folder,
        "pins",
        {
            "Device": "Call button and lamp",
            "Current connection": INTERFACE,
            "Loom note": None,
            "Prior order connection": None,
            "Planned use": None,
        },
        version="v1",
    )
    rows = [("Stop request", "F-CALL", "MICA-BUTTON", REQUEST)]
    if text:
        label, device = (
            (("Other lamp" if version == "v2" else "F-LAMP"), "OTHER")
            if other
            else ("Call lamp", "MICA-LIGHT")
        )
        rows.append((label, "F-LAMP", device, text))
    return [trim, pins, _logic(folder, rows, version)]


def _pending(order):
    [lamp] = [a for a in order.root_demands if a.function_id == "F-LAMP"]
    assert (lamp.demand_state, lamp.resolution) == ("UNDETERMINED", "NEEDS_EVIDENCE")
    [claims] = [e for e in order.demand_evidence if e.function_id == "F-LAMP"]
    return set(claims.evidence_ids)


def _blocked(issues, expected):
    [conflict] = [
        i
        for i in issues
        if i.code == "DEPENDENCY_CONFLICT"
        and i.resolution_target == "F-LAMP"
        and expected <= set(i.evidence_ids)
    ]
    assert conflict.severity == "BLOCKING"


@pytest.mark.parametrize(
    "version,text,other",
    [
        ("v1", ABSENT, False),
        ("v2", "功能 F-LAMP 缺席", False),
        ("v2", "SET steady_supply = FALSE", True),
        ("v2", "SET input = CALL-EDGE", True),
        ("v1", "SET steady_supply = FALSE", True),
        ("v1", "SET Item = LAMP", True),
        ("v1", "SET Component = LAMP", True),
        ("v1", "SET Device = LAMP", True),
        ("v1", "SET Component = LAMP\nSET steady_supply = FALSE", True),
        ("v1", "SET component = LAMP", True),
    ],
)
def test_required_participant_retains_prose_or_incomplete_schedule(
    tmp_path, release, version, text, other
):
    order = read(release, *_relay(tmp_path, text, version, other))
    refs = _pending(order)
    [req] = [r for r in order.requirements if r.composition]
    [template] = [
        t for t in released_templates(release) if t.requirement_pattern == req.composition.pattern
    ]
    refs.update((template.template_revision_id, *req.source_assertion_ids))
    run = run_pipeline(order, release)
    assert not run.validation.approval_eligible
    _blocked(run.validation.issues, refs)
    forced = run.plan.model_copy(update={"issues": (), "selections": JOINT})
    report = validate_order(order, forced, release)
    assert not report.approval_eligible
    _blocked(report.issues, refs)
    proof = verify_composition(template, JOINT, order, release)
    assert proof.behavior.outcome == "UNKNOWN" and refs <= set(proof.behavior.evidence_ids)


@pytest.mark.parametrize("version,text", [("v1", ABSENT), ("v2", "功能 F-LAMP 缺席")])
def test_fixed_pool_requires_resolved_composition_before_search(tmp_path, release, version, text):
    # Unrelated trim exclusions would stop replay for a separate missing context.
    _, pins, logic = _relay(tmp_path, text, version)
    order = read(release, pins, logic)
    refs = _pending(order)
    trace = discover_candidates(order, release, policy="row", row_limit=2)
    preparation = prepare_assessments(order, release, discovery=trace, freeze_row_pool=True)
    assert trace.raw_revision_ids and preparation.candidate_pool == trace.raw_revision_ids
    assert not preparation.completeness.complete
    assert {i.code for i in preparation.issues} == {"DEPENDENCY_CONFLICT", "REPLAY_ONLY"}
    _blocked(preparation.issues, refs)
    plan = plan_selection(order, preparation, release)
    assert plan.search.nodes_visited == 0
    assert not plan.search.complete and not plan.selections
    assert plan.candidate_pool == trace.raw_revision_ids
    report = validate_order(order, plan, release)
    _blocked(report.issues, refs)
    assert not report.approval_eligible and any(i.code == "REPLAY_ONLY" for i in report.issues)


@pytest.mark.parametrize("text", ["", "FUNCTION F-LAMP REQUIRED"])
def test_participant_with_no_negative_is_still_allowed(tmp_path, release, text):
    order = read(release, *_relay(tmp_path, text, "v2"))
    run = run_pipeline(order, release)
    assert run.validation.approval_eligible and dict(run.plan.selections) == JOINT


def _rule(folder, native_bundle, render):
    directory = copytree(native_bundle / "knowledge", folder / "trial")
    inputs = KnowledgeInputs.model_validate_json(render(directory).read_bytes())
    return compile_knowledge(inputs, directory=directory).validated_snapshot()


def _indicator(folder, socket, claim):
    rows = [
        ("Route tag", "F-TAG", "MICA-TAG", TAG + "\nSET socket = " + socket),
        ("Call lamp", "F-LAMP", "MICA-LIGHT", "SET steady_supply = TRUE\n" + claim),
    ]
    return [_trim(folder, "Stop request"), _logic(folder, rows)]


@pytest.mark.parametrize("socket", ["slate", "chalk"])
def test_negative_blocks_only_active_hard_demand(tmp_path, native_bundle, socket):
    release = _rule(tmp_path, native_bundle, render_lamp_demand)
    order = read(release, *_indicator(tmp_path, socket, ABSENT))
    refs = _pending(order)
    state = OrderConstraints(order, release).branch({})
    run = run_pipeline(order, release)
    assert not run.validation.approval_eligible
    if socket == "slate":
        [effect] = [e for e in state.rules.effects if e.rule_revision_id == "LIGHT.1"]
        refs.update(("LIGHT.1", *effect.evidence_ids))
        _blocked(state.issues, refs)
        _blocked(run.validation.issues, refs)
    else:
        assert "F-LAMP" not in state.required
        assert not any(
            i.code == "DEPENDENCY_CONFLICT" for i in (*state.issues, *run.validation.issues)
        )


@pytest.mark.parametrize("socket", ["slate", "chalk"])
def test_derived_component_cannot_extend_coverage_for_a_hard_demand(
    tmp_path, native_bundle, socket
):
    release = _rule(tmp_path, native_bundle, render_lamp_demand)
    trim = _trim(tmp_path, "Stop request", "Call lamp")
    rows = [
        ("Route tag", "F-TAG", "MICA-TAG", TAG + "\nSET socket = " + socket),
        ("F-LAMP", "F-LAMP", "OTHER", "SET Component = LAMP"),
    ]
    order = read(release, trim, _logic(tmp_path, rows))
    refs = _pending(order)
    state = OrderConstraints(order, release).branch({})
    run = run_pipeline(order, release)
    assert not run.validation.approval_eligible
    if socket == "slate":
        [effect] = [e for e in state.rules.effects if e.rule_revision_id == "LIGHT.1"]
        refs.update(("LIGHT.1", *effect.evidence_ids))
        _blocked(state.issues, refs)
        _blocked(run.validation.issues, refs)
    else:
        assert "F-LAMP" not in state.required
        assert not any(
            i.code == "DEPENDENCY_CONFLICT" for i in (*state.issues, *run.validation.issues)
        )


@pytest.mark.parametrize("socket", ["slate", "chalk"])
def test_rule_demand_cites_a_signed_exclusion_only_when_active(tmp_path, native_bundle, socket):
    release = _rule(tmp_path, native_bundle, render_lamp_demand)
    docs = _indicator(tmp_path, socket, ABSENT)
    docs[0] = _trim(tmp_path, "Stop request", "Call lamp")
    order = read(release, *docs)
    [lamp] = [a for a in order.root_demands if a.function_id == "F-LAMP"]
    assert lamp.demand_state == "NOT_REQUIRED"
    problem = OrderConstraints(order, release)
    state = problem.branch({})
    run = run_pipeline(order, release)
    if socket == "chalk":
        assert "F-LAMP" not in state.required
        assert not any(
            i.code == "DEPENDENCY_CONFLICT" for i in (*state.issues, *run.validation.issues)
        )
        return
    [effect] = [e for e in state.rules.effects if e.rule_revision_id == "LIGHT.1"]
    [exclusion] = [c for c in order.demand_evidence if c.function_id == "F-LAMP"]
    expected = {"F-LAMP", "LIGHT.1", *effect.evidence_ids, *exclusion.evidence_ids}
    _blocked(state.issues, expected)
    _blocked(run.validation.issues, expected)
    assert not run.validation.approval_eligible


def test_signed_exclusion_against_a_guarded_dependency_remains_branch_local(
    tmp_path, native_bundle
):
    release = _rule(tmp_path, native_bundle, render_indicator_rules)
    docs = _indicator(tmp_path, "chalk", ABSENT)
    docs[0] = _trim(tmp_path, "Stop request", "Call lamp")
    order = read(release, *docs)
    problem = OrderConstraints(order, release)
    assert "F-LAMP" in problem.excluded
    [negative] = [c for c in order.demand_evidence if c.function_id == "F-LAMP"]
    for choices in ({}, {"F-TAG": "WAX.1"}):
        assert not problem.branch(choices).issues
    forced = {"F-TAG": "INK.2"}
    branch = problem.branch(forced)
    [effect] = [e for e in branch.rules.effects if e.rule_revision_id == "INDICATOR.1"]
    expected = {"F-LAMP", "INDICATOR.1", *effect.evidence_ids, *negative.evidence_ids}
    _blocked(branch.issues, expected)
    plan = run_pipeline(order, release).plan.model_copy(update={"issues": (), "selections": forced})
    report = validate_order(order, plan, release)
    assert not report.approval_eligible
    _blocked(report.issues, expected)
    assert not problem.branch({"F-TAG": "WAX.1"}).issues


@pytest.mark.parametrize("version,text", [("v1", ABSENT), ("v2", "功能 F-LAMP 缺席")])
def test_signed_exclusion_is_cited_in_standalone_composition_checks(
    tmp_path, release, version, text
):
    docs = _relay(tmp_path, text, version)
    docs[0] = _trim(tmp_path, "Route tag", "Call lamp")
    order = read(release, *docs)
    [request] = [r for r in order.requirements if r.composition]
    [template] = [
        t
        for t in released_templates(release)
        if t.requirement_pattern == request.composition.pattern
    ]
    [negative] = [c for c in order.demand_evidence if c.function_id == "F-LAMP"]
    assert negative.evidence_ids
    expected = {
        *request.source_assertion_ids,
        template.template_revision_id,
        *negative.evidence_ids,
    }
    verified = verify_composition(template, JOINT, order, release)
    assert verified.behavior.unknowns == ("Excluded composition participant",)
    assert verified.obligation_results
    for result in [verified.behavior, *(o.result for o in verified.obligation_results)]:
        assert result.outcome == "UNKNOWN"
        assert expected <= set(result.evidence_ids)


def test_guarded_dependency_conflict_is_branch_local(tmp_path, native_bundle):
    release = _rule(tmp_path, native_bundle, render_indicator_rules)
    order = read(release, *_indicator(tmp_path, "chalk", ABSENT))
    problem = OrderConstraints(order, release)
    for choices in ({}, {"F-TAG": "WAX.1"}):
        assert "F-LAMP" not in problem.branch(choices).required
        assert not problem.branch(choices).issues
    state = problem.branch({"F-TAG": "INK.2", "F-LAMP": "DC.1"})
    expected = _pending(order) | {"INDICATOR.1"}
    _blocked(state.issues, expected)
    forced = run_pipeline(order, release).plan.model_copy(
        update={"issues": (), "selections": {"F-TAG": "INK.2", "F-LAMP": "DC.1"}}
    )
    report = validate_order(order, forced, release)
    assert not report.approval_eligible
    _blocked(report.issues, expected)


@pytest.mark.parametrize("negative", ["FUNCTION F-TAG ABSENT", "功能 F-TAG 缺席"])
@pytest.mark.parametrize("field", ["connector", "binding", "signal"])
def test_explicit_absence_and_current_wiring_need_source_repair(tmp_path, release, negative, field):
    text = f"SET {field} = J7"
    order = read(release, *_rows(tmp_path, negative + "\n" + text, signed=False))
    [root] = [a for a in order.root_demands if a.function_id == "F-TAG"]
    [clause] = [c for c in order.clauses if c.raw_text == negative]
    [wire] = [a for a in order.assertions if a.raw_text == text and a.property == field]
    assert (root.demand_state, root.resolution) == ("UNDETERMINED", "CONFLICT")
    [conflict] = [
        i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == "F-TAG"
    ]
    assert {clause.clause_id, wire.assertion_id} <= set(conflict.evidence_ids)


def test_service_blocks_contradictory_participant(site, release, tmp_path):
    _, _, decision = run_sources(site, release, _relay(tmp_path, "功能 F-LAMP 缺席", "v2"))
    deny_signature(site, decision)
    assert any(
        i["code"] == "DEPENDENCY_CONFLICT" and i["resolution_target"] == "F-LAMP"
        for i in decision["report"]["issues"]
    )


@pytest.mark.parametrize("value", ["CALL-EDGE", "supply"])
def test_signed_lamp_exclusion_cannot_hide_its_current_source(tmp_path, release, value):
    order = read(release, *_rows(tmp_path, "SET input = " + value, label="Call lamp"))
    [claim] = [a for a in order.assertions if a.property == "input"]
    [lamp] = [r for r in order.root_demands if r.function_id == "F-LAMP"]
    result = run_pipeline(order, release)
    assert not result.validation.approval_eligible
    assert (lamp.demand_state, lamp.resolution) == ("UNDETERMINED", "CONFLICT")
    [conflict] = [
        i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == "F-LAMP"
    ]
    assert claim.assertion_id in conflict.evidence_ids


@pytest.mark.parametrize(
    "label,text",
    [
        ("Route tag", "SET input = CALL-EDGE"),
        ("Call lamp", "SET output = CALL-LIGHT"),
        ("Call lamp", "SET steady_supply = FALSE"),
    ],
)
def test_other_metadata_does_not_imply_a_lamp_connection(tmp_path, release, label, text):
    order = read(release, *_rows(tmp_path, text, label=label))
    for owner in ("F-LAMP", "F-TAG"):
        [root] = [r for r in order.root_demands if r.function_id == owner]
        assert root.demand_state == "NOT_REQUIRED"


def test_service_distinguishes_conflicting_sources_from_missing_confirmation(
    site, release, tmp_path
):
    docs = _rows(tmp_path, "FUNCTION F-TAG ABSENT\nSET connector = J7", signed=False)
    preview, _, decision = run_sources(site, release, docs)
    for issues in (preview["issues"], decision["report"]["issues"]):
        assert any(
            i["code"] == "SOURCE_CONFLICT" and i["resolution_target"] == "F-TAG" for i in issues
        )
    deny_signature(site, decision)


def test_service_does_not_sign_a_conflicting_lamp_selection(site, tmp_path, native_bundle):
    release = _rule(tmp_path, native_bundle, render_indicator_rules)
    _, _, parent = run_sources(site, release, _indicator(tmp_path, "chalk", ABSENT))
    params = dict(
        expected_decision_revision_id=parent["decision_revision_id"],
        config_revision_id="INK.2",
        reason="Activate the indicator dependency",
    )
    url = "/orders/TRIAL/functions/F-TAG/selection"
    state = site.get("/orders/TRIAL")
    history = site.runner.repo.events("TRIAL")
    assert site.post(url + "/preview", "preview", params, 409)["code"] == "SELECTION_CONFLICT"
    assert site.request("PUT", url, 409, key="ink", json=params)["code"] == "SELECTION_CONFLICT"
    assert site.get("/orders/TRIAL") == state and site.runner.repo.events("TRIAL") == history
    assert parent["selections"] == {"F-TAG": "WAX.1"}
    deny_signature(site, parent)
    assert site.get("/decisions/" + parent["decision_revision_id"]) == parent


@pytest.mark.parametrize(
    ("header", "scope"),
    [("Prior order connection", "HISTORICAL_REFERENCE"), ("Planned use", "PLANNED_USE")],
)
def test_inactive_negative_does_not_restrict_a_live_participant(tmp_path, release, header, scope):
    docs = _relay(tmp_path, "", "v2")
    docs[1] = workbook(
        tmp_path,
        "pins",
        {
            "Device": "Call button and lamp",
            "Current connection": INTERFACE,
            "Loom note": None,
            "Prior order connection": None,
            "Planned use": None,
        }
        | {header: ABSENT},
        version="v1",
    )
    order = read(release, *docs)
    [clause] = [c for c in order.clauses if c.raw_text == ABSENT]
    assert clause.statement_scope == scope
    assert not any(clause.clause_id in item.evidence_ids for item in order.demand_evidence)
    draft = run_pipeline(order, release)
    assert draft.validation.approval_eligible and dict(draft.plan.selections) == JOINT


def test_two_trim_rows_with_one_matching_policy_are_not_full_coverage(tmp_path, release):
    docs = _relay(tmp_path, "", "v1")
    docs[0] = _trim(tmp_path, "Route tag", "Call lamp", "F-LAMP")
    order = read(release, *docs)
    refs = _pending(order)
    run = run_pipeline(order, release)
    assert not run.validation.approval_eligible
    assert any(
        i.code == "DEPENDENCY_CONFLICT" and refs <= set(i.evidence_ids)
        for i in run.validation.issues
    )


def test_legacy_participant_with_conflicting_demand_is_historical_only(
    tmp_path, release, monkeypatch
):
    from busconfig.domain import order_sources
    from busconfig.domain.serialization import canonical_json
    from busconfig.orders import linker
    from busconfig.orders.mica import reviewed_aliases
    from busconfig.validation import order as validator

    docs = _relay(tmp_path, ABSENT, "v2")
    with monkeypatch.context() as legacy:
        for module in (linker, order_sources, validator):
            legacy.setattr(module, "link_policy", lambda order, registry=None: "order-link-v6")
        receipt = read(release, *docs)
        run = run_pipeline(receipt, release)
        assert run.validation.approval_eligible and dict(run.plan.selections) == JOINT
    assert order_sources.outdated_links(receipt)
    restored = linker.replay_linked_order(canonical_json(receipt), reviewed_aliases())
    assert restored == receipt
    current = validate_order(restored, run.plan, release)
    assert not current.approval_eligible
    assert any(i.code == "SOURCE_REPLAY_MISMATCH" for i in current.issues)
    fresh = read(release, *docs)
    assert not run_pipeline(fresh, release).validation.approval_eligible
