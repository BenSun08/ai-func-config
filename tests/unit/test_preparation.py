"""Preparation must cover possible branches without changing actual demand."""

import pytest
from test_order_interpretation import interpret, link, source
from test_retrieval import catalog, config

from busconfig.domain.contracts import AssessmentPreparation
from busconfig.domain.serialization import canonical_hash


def prepared(order, knowledge, **kwargs):
    from busconfig.retrieval.evidence import prepare_assessments

    return prepare_assessments(order, knowledge, **kwargs)


def test_inactive_dependency_is_prepared_before_search(load_case, release):
    order = load_case("M42-r2")
    before = canonical_hash(order)
    result = prepared(order, release)
    assert result.completeness.complete and not result.issues
    assert set(result.packets) == {"F-CALL", "F-LAMP"}
    assert {a.function_id for a in order.root_demands if a.demand_state == "REQUIRED"} == {"F-CALL"}
    assert not result.allocations
    [guard] = result.guards
    assert guard.rule_revision_id == "FOLLOW.1" and guard.config_revision_id == "SEND.1"
    assert result.order_content_hash == before == canonical_hash(order)
    assert result.knowledge_hash == canonical_hash(release)
    assert result.limit == 500
    for packet in result.packets.values():
        owner = packet.context.function_id
        checks = result.assessments[packet.context.context_hash]
        assert {c.config_revision_id for c in checks} == {
            c.config_revision_id for c in release.config_revisions if c.function_id == owner
        }
        assert all(c.context_hash == packet.context.context_hash for c in checks)
    assert AssessmentPreparation.model_validate_json(result.model_dump_json()) == result


def test_zero_retained_candidates_after_proven_failures_is_complete(load_case, release):
    result = prepared(load_case("M36-r1"), release)
    packet = result.packets["F-BEACON"]
    assert not packet.candidates.candidates and result.completeness.complete
    assert len(packet.candidates.exclusions) == 2
    checks = result.assessments[packet.context.context_hash]
    assert len(checks) == 2 and all(any(c.proven_failure for c in a.checks) for a in checks)


def test_allocations_have_scoped_checks_and_full_joint_obligations(load_case, release):
    order = load_case("M40-r1")
    result = prepared(order, release)
    assert not result.issues and result.completeness.complete
    assert {a.clause_id for a in result.allocations} == {"count", "emit", "activate", "clear"}
    for owner, ref in {"F-CALL": "SEND.1", "F-LAMP": "PULSE.1"}.items():
        packet = result.packets[owner]
        assert packet.context.allocation_hash
        assert len(packet.obligations) == 2 and all(
            a.function_id == owner for a in packet.obligations
        )
        assert {a.config_revision_id for a in packet.assessments if a.eligible} == {ref}
        assert all(
            a.requirement_id == order.requirements[0].requirement_id for a in packet.obligations
        )
        [check] = [a for a in packet.assessments if a.config_revision_id == ref]
        assert any(
            c.reason == "LOCAL_ALLOCATION" and c.independently_supported for c in check.checks
        )
        if owner == "F-LAMP":
            assert not packet.context.requirements
            assert {
                c.operands.target for c in check.checks if c.operands and c.outcome == "PASS"
            } >= {"input", "steady_supply"}


def test_rule_context_requires_verified_order_fact_and_branch(load_case, release):
    from busconfig.validation.constraints import RuleContext

    order = load_case("M41-r1")
    evaluator = RuleContext(order, release)
    assert not evaluator.evaluate({}).derived_requirements
    assert not evaluator.evaluate({"F-CALL": "STORE.1"}).derived_requirements
    active = evaluator.evaluate({"F-CALL": "SEND.1"})
    [edge] = active.effects
    assert edge.action.allowed_configs == ("PULSE.1",)
    [demand] = active.derived_requirements
    [fact] = [f for f in order.facts if f.property == "count_once"]
    assert set(demand.source_assertion_ids) == set(fact.assertion_ids)
    assert not evaluator.evaluate({"F-CALL": "STORE.1"}).derived_requirements
    assert evaluator.evaluate({"F-CALL": "SEND.1", "F-LAMP": "DC.1"}).issues


def test_unverified_or_absent_rule_inputs_never_activate_a_dependency(load_case, release):
    from busconfig.validation.constraints import RuleContext

    missing = RuleContext(load_case("E01"), release)
    result = missing.evaluate({"F-CALL": "SEND.1"})
    assert not result.effects and {i.code for i in result.issues} == {"UNKNOWN_REQUIRED_FIELD"}
    order = load_case("M41-r1")
    altered = order.model_copy(
        update={
            "assertions": tuple(
                a.model_copy(update={"value": False}) if a.property == "count_once" else a
                for a in order.assertions
            ),
            "facts": tuple(
                f.model_copy(update={"value": False}) if f.property == "count_once" else f
                for f in order.facts
            ),
        }
    )
    assert "SOURCE_REPLAY_MISMATCH" in {i.code for i in prepared(altered, release).issues}
    result = RuleContext(altered, release).evaluate({"F-CALL": "SEND.1"})
    assert not result.effects and result.issues


def test_preparation_limit_is_distinct_from_a_missing_family(load_case, release):
    result = prepared(load_case("M42-r2"), release, limit=1)
    assert not result.completeness.complete
    assert set(result.packets) == {"F-CALL"}
    assert result.pending_function_ids == ("F-LAMP",)
    assert "PREPARATION_LIMIT_REACHED" in {i.code for i in result.issues}
    with pytest.raises(ValueError):
        prepared(load_case("E01"), release, limit=True)


def test_501st_function_is_unprepared_at_default_limit(tmp_path):
    owners = tuple(f"F-{n:03}" for n in range(501))
    order = link(
        interpret(
            source(
                tmp_path,
                "many",
                [{"Item": owner, "Text": f"FUNCTION {owner} REQUIRED"} for owner in owners],
            ),
            catalog=owners,
        )
    )
    knowledge = catalog([config(f"R{n:03}", owner) for n, owner in enumerate(owners)], *owners)
    result = prepared(order, knowledge)
    assert len(result.packets) == 500 and not result.completeness.complete
    assert result.pending_function_ids == ("F-500",)
    assert "PREPARATION_LIMIT_REACHED" in {i.code for i in result.issues}


def test_mismatched_or_incomplete_retrieval_cannot_create_a_complete_packet(tmp_path):
    from busconfig.retrieval.candidates import discover_candidates

    order = link(
        interpret(source(tmp_path, "one", [{"Item": "F-LAMP", "Text": "FUNCTION F-LAMP REQUIRED"}]))
    )
    empty = catalog([], "F-LAMP")
    result = prepared(order, empty)
    assert not result.completeness.complete
    [missing] = [i for i in result.issues if i.code == "MISSING_ASSESSMENT_CONTEXT"]
    assert missing.message == "Restore the missing family, rule or search context."
    assert not any(i.code == "ALLOCATION_FIELD_CONFLICT" for i in result.issues)
    trace = discover_candidates(order, empty)
    with pytest.raises(ValueError):
        prepared(
            order,
            empty,
            discovery=trace.model_copy(update={"order_content_hash": "sha256:" + "1" * 64}),
        )


def test_joint_trace_cannot_bypass_an_allocated_field(tmp_path):
    from test_composition import template_data, verify

    data = template_data()
    data["obligations"][1]["required_fields"] = {"missing_capability": True}
    result = verify(tmp_path, change={"obligations": data["obligations"]})
    assert result.behavior.outcome == "UNKNOWN" and result.remaining_unknowns


def test_preparation_rejects_stale_settings_or_removed_checks(load_case, release):
    result = prepared(load_case("E01"), release)
    with pytest.raises(ValueError, match="HASH_MISMATCH"):
        result.model_copy(update={"limit": 1})
    with pytest.raises(ValueError, match="checks"):
        result.model_copy(update={"assessments": {}, "preparation_hash": None})


def test_unsupported_allocation_never_supplies_a_passing_order_check(tmp_path):
    from test_composition import prepare

    _, _, order, knowledge = prepare(tmp_path, interface="unspecified")
    result = prepared(order, knowledge)
    assert not result.completeness.complete
    assert not result.allocations and "UNSUPPORTED_COMPOSITION" in {i.code for i in result.issues}
    assert all(not a.eligible for p in result.packets.values() for a in p.assessments)
