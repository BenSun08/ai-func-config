"""Reviewed pulse-to-latch composition including allocation and end-to-end trace."""

import pytest
from test_behavior import eq, rule, spec
from test_order_interpretation import interpret, link, source
from test_retrieval import catalog, config

from busconfig.domain.contracts import CompositionTemplate

CHOICES = {"F-CALL": "S1", "F-LAMP": "L1"}
PORT = {
    "signal_identity": "Request",
    "polarity_or_encoding": "rising",
    "timing": "pulse-8ms",
    "reset": "low-after-pulse",
}


def template_data():
    return dict(
        template_id="BENCH",
        revision="1",
        template_revision_id="BENCH.1",
        requirement_pattern="ANNOUNCE",
        required_clauses={"emit": "Publish", "activate": "Latch", "clear": "Reset"},
        participants=("F-CALL", "F-LAMP"),
        obligations=tuple(
            dict(
                clause_id=clause,
                function_id=owner,
                role=role,
                inputs=(inp,),
                outputs=(out,),
                behavior=role,
                source_ref="BENCH-1",
            )
            for clause, owner, role, inp, out in (
                ("emit", "F-CALL", "rising pulse", "press", "event"),
                ("activate", "F-LAMP", "latch", "request", "lamp"),
                ("clear", "F-LAMP", "acknowledge", "ack", "lamp"),
            )
        ),
        connections=(
            dict(
                producer="F-CALL",
                output="event",
                consumer="F-LAMP",
                input="request",
                **PORT,
                source_ref="BENCH-2",
            ),
        ),
        operating_domain="powered",
        interface_assumptions="dedicated",
        dependencies=(),
        verification_method="EVENT_TRACE",
        verification_basis="Synthetic bench trace",
        source_ref="BENCH-3",
        owner="synthetic",
        reviewer="review",
        review_state="CONFIRMED",
    )


def prepare(
    tmp_path,
    *,
    clauses="emit,activate,clear",
    port=None,
    delay=8,
    extra=False,
    change=None,
    missing=False,
    interface="dedicated",
    unreleased=False,
):
    from busconfig.domain.contracts import CompositionStep, SignalPort

    data = template_data()
    data["trace"] = tuple(
        CompositionStep(ms=ms, inputs=inp, changes=out, witnesses=witnesses)
        for ms, inp, out, witnesses in (
            (0, {"press": False, "ack": False}, {"event": False, "lamp": False}, ()),
            (20, {"press": True}, {"event": True}, ("emit",)),
            (28, {}, {"event": False, "lamp": True}, ("activate",)),
            (60, {"ack": True}, {}, ()),
            (72, {}, {"lamp": False}, ("clear",)),
            (100, {"press": False}, {}, ()),
        )
    )
    if change:
        data.update(change)
    template = CompositionTemplate(**data)
    emitter = rule(
        eq("press"), "event", trigger="RISING", delay_ms=0, timeout_ms=8, reset_value=False
    )
    lamp = rule(
        eq("request"),
        "lamp",
        trigger="RISING",
        delay_ms=delay,
        reset=eq("ack"),
        reset_delay_ms=12,
        reset_value=False,
    )
    drivers = (
        (lamp, rule(eq("ack"), "UNWANTED", trigger="RISING", delay_ms=0)) if extra else (lamp,)
    )
    revisions = []
    for key, owner, rules, ports in (
        (
            "S1",
            "F-CALL",
            (emitter,),
            (SignalPort(name="event", direction="OUT", evidence_ids=("RAW",), **PORT),),
        ),
        (
            "L1",
            "F-LAMP",
            drivers,
            (
                SignalPort(
                    name="request", direction="IN", evidence_ids=("RAW",), **(PORT | (port or {}))
                ),
            ),
        ),
    ):
        behavior = spec(*rules, defaults={r.output: False for r in rules})
        revisions.append(
            config(key, owner).model_copy(
                update={
                    "source_block_ids": ("RAW",),
                    "ports": ports,
                    "formal_behavior": None if missing and owner == "F-LAMP" else behavior,
                }
            )
        )
    knowledge = catalog(revisions, *CHOICES)
    if not unreleased:
        knowledge = knowledge.model_copy(
            update={
                "composition_template_revision_ids": ("BENCH.1",),
                "composition_templates": (template,),
            }
        )
    row = {
        "Item": "F-CALL",
        "Control description": (
            f"COMPOSE ANNOUNCE CLAUSES {clauses} DOMAIN powered INTERFACE {interface}"
        ),
    }
    order = link(interpret(source(tmp_path, "BENCH", [row]), catalog=knowledge.function_ids))
    assert not order.residual_demands and order.requirements
    return template, dict(CHOICES), order, knowledge


def verify(tmp_path, **kwargs):
    from busconfig.validation.composition import verify_composition

    verdict = verify_composition(*prepare(tmp_path, **kwargs))
    assert type(verdict).model_validate_json(verdict.model_dump_json()) == verdict
    return verdict


def test_same_function_composition_rejected(tmp_path):
    data = template_data()
    with pytest.raises(ValueError, match="distinct"):
        CompositionTemplate(**(data | {"participants": ("F-CALL", "F-CALL")}))
    from busconfig.validation.composition import verify_composition

    template, choices, order, k = prepare(tmp_path)
    with pytest.raises(ValueError, match="scalar|selection"):
        verify_composition(template, {"F-CALL": ["S1", "S1"]}, order, k)
    with pytest.raises(ValueError, match="owner|FUNCTION"):
        verify_composition(template, choices | {"F-LAMP": "S1"}, order, k)


def test_only_supported_verifiers_can_replay_a_connected_trace(tmp_path, monkeypatch):
    from busconfig.validation import composition

    inputs = prepare(tmp_path)
    old = composition.VERSION
    saved = composition.verify_composition(*inputs)
    monkeypatch.setattr(composition, "VERSION", old + "-next")
    fresh = composition.verify_composition(*inputs)
    assert fresh.behavior.verifier_version == composition.VERSION
    assert {c.comparator for c in fresh.connection_checks} == {composition.VERSION}
    assert composition.replay_composition(*inputs, version=old) == saved
    assert composition.replay_composition(*inputs, version=composition.VERSION) == fresh
    with pytest.raises(ValueError, match="Unknown composition verifier"):
        composition.replay_composition(*inputs, version="unregistered")


def test_complete_allocation_connects_the_actual_selected_outputs(tmp_path):
    row = verify(tmp_path)
    assert row.behavior.outcome == "PASS" and not row.remaining_unknowns
    assert len(row.obligation_results) == 3
    assert {r.allocation.function_id for r in row.obligation_results} == set(CHOICES)
    assert all(
        r.result.outcome == "PASS" and r.allocation.source_assertion_ids
        for r in row.obligation_results
    )
    assert all(c.outcome == "PASS" and c.evidence_ids for c in row.connection_checks)
    assert "20" in row.behavior.verification_scope and "72" in row.behavior.verification_scope


def test_unallocated_obligation_blocks_composition(tmp_path):
    data = template_data()
    with pytest.raises(ValueError, match="owner"):
        CompositionTemplate(**(data | {"obligations": data["obligations"][:-1]}))
    for text in ("emit,activate,clear,flash", "emit,activate"):
        record = verify(tmp_path, clauses=text)
        assert record.remaining_unknowns and record.behavior.outcome == "UNKNOWN"


@pytest.mark.parametrize("key", PORT)
def test_signal_connection_mismatch_fails(tmp_path, key):
    record = verify(tmp_path, port={key: "other"})
    assert record.behavior.outcome == "FAIL"
    assert any(c.outcome == "FAIL" and c.counterexample for c in record.connection_checks)


@pytest.mark.parametrize("change", [{"delay": 18}, {"extra": True}])
def test_matching_names_cannot_hide_joint_timing_or_extra_behavior(tmp_path, change):
    record = verify(tmp_path, **change)
    assert record.behavior.outcome == "FAIL" and record.behavior.counterexample
    assert any(r.result.outcome != "PASS" for r in record.obligation_results)


@pytest.mark.parametrize(
    "change",
    [
        {"missing": True},
        {"interface": "different"},
        {"unreleased": True},
        {"change": {"trace": ()}},
    ],
)
def test_unsupported_and_unverified_compositions_remain_open(tmp_path, change):
    record = verify(tmp_path, **change)
    assert record.remaining_unknowns and record.behavior.outcome == "UNKNOWN"


def test_template_and_all_participants_must_be_pinned(tmp_path):
    from busconfig.validation.composition import verify_composition

    template, choices, order, k = prepare(tmp_path)
    altered = template.model_copy(update={"verification_basis": "modified"})
    for t, selected in ((template, {"F-CALL": "S1"}), (altered, choices)):
        result = verify_composition(t, selected, order, k)
        assert result.remaining_unknowns and result.behavior.outcome == "UNKNOWN"


def test_witness_must_exercise_the_allocated_input_and_output(tmp_path):
    from busconfig.validation.composition import verify_composition

    template, choices, order, k = prepare(tmp_path)
    record = verify_composition(template, choices, order, k)
    assert len({o.result.verification_scope for o in record.obligation_results}) == 3
    swapped = template.model_copy(
        update={
            "trace": tuple(
                step.model_copy(
                    update={"witnesses": ("clear",) if step.ms == 28 else ("activate",)}
                )
                if step.ms in {28, 72}
                else step
                for step in template.trace
            )
        }
    )
    k = k.model_copy(update={"composition_templates": (swapped,)})
    assert verify_composition(swapped, choices, order, k).behavior.outcome == "UNKNOWN"


def test_conflicting_applicability_prevents_a_composition_pass(tmp_path):
    from busconfig.validation.composition import verify_composition

    template, choices, _, k = prepare(tmp_path)
    row = {
        "Item": "F-CALL",
        "Control description": (
            "COMPOSE ANNOUNCE CLAUSES emit,activate,clear DOMAIN powered INTERFACE dedicated\n"
            "FUNCTION F-CALL ABSENT"
        ),
    }
    order = link(interpret(source(tmp_path, "CONFLICT", [row]), catalog=k.function_ids))
    assert any(i.code == "SOURCE_CONFLICT" for i in order.issues)
    assert verify_composition(template, choices, order, k).behavior.outcome == "UNKNOWN"


def test_unwitnessed_driver_and_changed_native_scope_remain_unresolved(tmp_path):
    from busconfig.validation.composition import verify_composition

    template, choices, order, k = prepare(tmp_path, interface="shared")
    [req] = order.requirements
    replacement = req.model_copy(
        update={
            "composition": req.composition.model_copy(update={"interface_assumptions": "dedicated"})
        }
    )
    altered = order.model_copy(update={"requirements": (replacement,)})
    assert verify_composition(template, choices, altered, k).behavior.outcome == "UNKNOWN"


@pytest.mark.parametrize("defect", ["withdrawn", "inverted_pulse"])
def test_ineligible_or_inverted_source_cannot_drive_a_composition(tmp_path, defect):
    from busconfig.validation.composition import verify_composition

    template, choices, order, k = prepare(tmp_path)
    configs = []
    for c in k.config_revisions:
        if c.function_id == "F-CALL":
            behavior = c.formal_behavior
            flipped = behavior.rules[0].model_copy(update={"polarity": "ACTIVE_LOW"})
            c = c.model_copy(
                update={"lifecycle": "withdrawn"}
                if defect == "withdrawn"
                else {"formal_behavior": behavior.model_copy(update={"rules": (flipped,)})}
            )
        configs.append(c)
    k = k.model_copy(update={"config_revisions": tuple(configs)})
    assert verify_composition(template, choices, order, k).behavior.outcome != "PASS"


def test_request_must_be_allocated_from_a_participating_owner(tmp_path):
    from busconfig.validation.composition import verify_composition

    template, choices, _, k = prepare(tmp_path)
    k = k.model_copy(update={"function_ids": (*k.function_ids, "F-OTHER")})
    row = {
        "Item": "F-OTHER",
        "Control description": (
            "COMPOSE ANNOUNCE CLAUSES emit,activate,clear DOMAIN powered INTERFACE dedicated"
        ),
    }
    order = link(interpret(source(tmp_path, "OTHER", [row]), catalog=k.function_ids))
    assert verify_composition(template, choices, order, k).behavior.outcome == "UNKNOWN"


def test_a_dead_input_in_a_predicate_is_not_a_witness(tmp_path):
    from busconfig.domain.contracts import Predicate
    from busconfig.validation.composition import verify_composition

    t, c, o, k = prepare(tmp_path)
    off = Predicate(operator="ALL", operands=(eq("request"), eq("request", False)))
    bypass = Predicate(operator="ANY", operands=(eq("bypass"), off))
    drivers = []
    for revision in k.config_revisions:
        if revision.function_id == "F-LAMP":
            spec = revision.formal_behavior
            bad = spec.rules[0].model_copy(update={"condition": bypass})
            revision = revision.model_copy(
                update={"formal_behavior": spec.model_copy(update={"rules": (bad,)})}
            )
        drivers.append(revision)
    template = t.model_copy(
        update={
            "obligations": tuple(
                x.model_copy(update={"inputs": ("request", "bypass")})
                if x.clause_id == "activate"
                else x
                for x in t.obligations
            ),
            "trace": tuple(
                x.model_copy(update={"inputs": dict(x.inputs) | {"bypass": x.ms == 20}})
                if x.ms in (0, 20)
                else x
                for x in t.trace
            ),
        }
    )
    key = k.model_copy(
        update={"config_revisions": tuple(drivers), "composition_templates": (template,)}
    )
    assert verify_composition(template, c, o, key).behavior.outcome != "PASS"


@pytest.mark.parametrize("detail", [{"polarity": "ACTIVE_LOW"}, {"tolerance_ms": 4}])
def test_connected_candidate_must_honor_declared_electrical_and_temporal_contract(tmp_path, detail):
    from busconfig.validation.composition import verify_composition

    t, c, o, k = prepare(tmp_path)
    drivers = []
    for revision in k.config_revisions:
        config = revision.formal_behavior
        updates = {
            "ports": tuple(
                p.model_copy(update={"polarity_or_encoding": "ACTIVE_HIGH"}) for p in revision.ports
            )
        }
        if revision.function_id == "F-CALL":
            actual = config.rules[0].model_copy(update=detail)
            updates["formal_behavior"] = config.model_copy(update={"rules": (actual,)})
        drivers.append(revision.model_copy(update=updates))
    link_ = t.connections[0].model_copy(update={"polarity_or_encoding": "ACTIVE_HIGH"})
    t = t.model_copy(update={"connections": (link_,)})
    k = k.model_copy(update={"config_revisions": tuple(drivers), "composition_templates": (t,)})
    assert verify_composition(t, c, o, k).behavior.outcome != "PASS"


@pytest.mark.parametrize(
    "change,other",
    [
        ({"timeout_ms": None, "reset_value": None}, {}),
        ({"reset_value": None}, {}),
        ({}, {"defaults": {}}),
        ({"polarity": "ACTIVE_LOW"}, {"evidence_ids": ("MISSING",)}),
        ({"polarity": "ACTIVE_LOW"}, {"unsupported": ("protocol",)}),
    ],
)
def test_incomplete_driver_cannot_prove_a_failure(tmp_path, change, other):
    from busconfig.validation.composition import verify_composition

    t, c, o, k = prepare(tmp_path)
    revs = []
    for r in k.config_revisions:
        if r.function_id == "F-CALL":
            ruled = r.formal_behavior.rules[0].model_copy(update=change)
            formal = r.formal_behavior.model_copy(update={"rules": (ruled,)} | other)
            r = r.model_copy(update={"formal_behavior": formal})
        revs.append(r)
    v = verify_composition(t, c, o, k.model_copy(update={"config_revisions": tuple(revs)}))
    assert v.behavior.outcome == "UNKNOWN"
    assert not any(r.proven_failure for r in v.connection_checks)


@pytest.mark.parametrize("delay", [0, 8])
def test_simultaneous_witness_does_not_blame_an_unrelated_output(tmp_path, delay):
    from busconfig.validation.composition import verify_composition

    t, c, o, k = prepare(tmp_path, delay=delay)
    steps = tuple(
        s.model_copy(
            update={"changes": {"event": True, "lamp": True}, "witnesses": ("emit", "activate")}
        )
        if s.ms == 20
        else s.model_copy(update={"changes": {"event": False}, "witnesses": ()})
        if s.ms == 28
        else s
        for s in t.trace
    )
    t = t.model_copy(update={"trace": steps})
    v = verify_composition(t, c, o, k.model_copy(update={"composition_templates": (t,)}))
    by_clause = {r.allocation.clause_id: r.result.outcome for r in v.obligation_results}
    assert v.behavior.outcome == ("FAIL" if delay else "PASS")
    assert by_clause["emit"] != "FAIL" and by_clause["activate"] == v.behavior.outcome


@pytest.mark.parametrize("owner", ["F-CALL", "F-LAMP"])
def test_wrong_port_owner_is_identified(tmp_path, owner):
    from busconfig.validation.composition import verify_composition

    t, c, o, k = prepare(tmp_path)
    revs = tuple(
        r.model_copy(
            update={
                "ports": tuple(
                    port.model_copy(update={"signal_identity": "Different"}) for port in r.ports
                )
            }
        )
        if r.function_id == owner
        else r
        for r in k.config_revisions
    )
    v = verify_composition(t, c, o, k.model_copy(update={"config_revisions": revs}))
    assert {x.config_revision_id for x in v.connection_checks if x.proven_failure} == {c[owner]}


def test_oversized_allocation_skips_unbounded_diagnostics(tmp_path):
    from busconfig.validation.composition import verify_composition

    t, c, o, k = prepare(tmp_path)
    t = t.model_copy(
        update={
            "obligations": (
                *t.obligations,
                *(t.obligations[0].model_copy(update={"role": str(i)}) for i in range(255)),
            )
        }
    )
    v = verify_composition(t, c, o, k.model_copy(update={"composition_templates": (t,)}))
    assert v.behavior.outcome == "UNKNOWN" and v.remaining_unknowns and not v.obligation_results
