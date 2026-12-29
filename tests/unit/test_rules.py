"""Exercise reviewed rules through the workbook, compiled AST and order evaluation."""

import hashlib
import json
from datetime import date
from pathlib import Path

import pytest
from openpyxl import Workbook

from busconfig.domain.contracts import (
    CandidateAssessment,
    CandidateCheck,
    ResolvedFact,
    SourceDocument,
    ValueState,
)

ROOT = Path(__file__).resolve().parents[2]
PATHS = {"options.assist": "BOOLEAN", "pulse.count": "INTEGER", "trim.code": "STRING"}
OWNERS = {"SEND.1": "F-CALL", "STORE.1": "F-CALL", "PULSE.1": "F-LAMP", "DC.1": "F-LAMP"}
HEADERS = (
    "rule_id",
    "revision",
    "rule_revision_id",
    "scope",
    "effective_from",
    "effective_through",
    "rule_type",
    "condition",
    "effect",
    "priority_category",
    "exceptions",
    "source_ref",
    "basis",
    "owner",
    "review_state",
    "reviewer",
    "schema_version",
)
ASSIST = {"op": "eq", "path": "options.assist", "value": True}
PULSE = {"function_id": "F-LAMP", "config_revision_id": "PULSE.1"}
SEND = {"function_id": "F-CALL", "config_revision_id": "SEND.1"}
DEP = {"parent": SEND, "function_id": "F-LAMP", "allowed_configs": ["PULSE.1"]}


def row(name, kind, effect, *, condition=ASSIST, **changes):
    priority = {
        "PREFER_CONFIG": "PREFERENCE",
        "INFORMATIONAL": "INFORMATIONAL",
        "EVIDENCE_HINT": "HINT",
    }.get(kind, "HARD")
    return (
        dict(
            rule_id=name,
            revision="1",
            rule_revision_id=name + ".1",
            scope="mica",
            effective_from="2025-01-01",
            effective_through=None,
            rule_type=kind,
            condition=condition,
            effect=effect,
            priority_category=priority,
            exceptions=[],
            source_ref="Fictional Mica bench note r1, clause 3",
            basis="The bench record confirms the operating condition.",
            owner="Demo team",
            review_state="CONFIRMED",
            reviewer="Demo reviewer",
            schema_version="1.0",
        )
        | changes
    )


def source(path):
    return SourceDocument(
        document_id="MICA-EXPERIENCE",
        business_revision="1",
        role="experience",
        layout_profile="experience-rules-v1",
        parser_version="rules-v1",
        original_path=str(path),
        byte_hash="sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
    )


def compile_rows(tmp_path, *rows):
    from busconfig.knowledge.rules import compile_rules

    book = Workbook()
    sheet = book.active
    sheet.title = "Rules"
    sheet.append(HEADERS)
    for record in rows:
        sheet.append(
            [
                json.dumps(record[k])
                if record[k] is not None and k in {"condition", "effect", "exceptions"}
                else record[k]
                for k in HEADERS
            ]
        )
    path = tmp_path / "rules.xlsx"
    book.save(path)
    return compile_rules(source(path), fact_paths=PATHS, config_owners=OWNERS)


def fact(path="options.assist", value=True, state=ValueState.KNOWN):
    return ResolvedFact(
        fact_id="fact-" + path,
        order_snapshot_id="order.1",
        subject_id="mica",
        property=path,
        value_state=state,
        value=value,
        assertion_ids=("source-" + path,),
        resolution_method="native field",
        review_state="CONFIRMED",
    )


def evaluate(rules, *facts, selections=None, assessments=(), scope="mica", day=date(2026, 1, 1)):
    from busconfig.knowledge.rules import FactSet, evaluate_rules

    inputs = FactSet(
        order_snapshot_id="order.1", scope=scope, as_of=day, facts=facts, assessments=assessments
    )
    return evaluate_rules(inputs, rules, selections or {})


def assessment(outcome):
    check = CandidateCheck(
        check_id="check",
        config_revision_id="PULSE.1",
        requirement_ids=(),
        outcome=outcome,
        comparator="EXACT_FIELD",
        evidence_ids=("evidence",),
    )
    return CandidateAssessment(
        config_revision_id="PULSE.1", checks=(check,), evidence_sufficient=True, issues=()
    )


def active(result):
    return {item.rule_revision_id for item in result.effects}


def test_preference_cannot_override_hard_failure(tmp_path):
    prefer = row("favor", "PREFER_CONFIG", PULSE)
    rules = compile_rows(tmp_path, prefer, row("block", "FORBID_CONFIG", PULSE))
    result = evaluate(rules, fact(), assessments=(assessment("PASS"),))
    assert active(result) == {"block.1"}
    preference_alone = compile_rows(tmp_path, prefer)
    for outcome in ("FAIL", "UNKNOWN"):
        assert not active(evaluate(preference_alone, fact(), assessments=(assessment(outcome),)))
    assert active(evaluate(preference_alone, fact(), assessments=(assessment("PASS"),))) == {
        "favor.1"
    }


def test_unknown_predicate_does_not_become_false(tmp_path):
    rules = compile_rows(tmp_path, row("demand", "REQUIRE_FUNCTION", {"function_id": "F-CALL"}))
    result = evaluate(rules)
    assert [(o.rule_revision_id, o.outcome) for o in result.outcomes] == [("demand.1", "UNKNOWN")]
    assert any("options.assist" in q for q in result.unresolved_questions)
    assert not result.derived_requirements and not active(result)


def test_rules_do_not_execute_code(tmp_path):
    marker = tmp_path / "executed"
    payload = f"__import__('pathlib').Path({str(marker)!r}).touch()"
    with pytest.raises(ValueError):
        compile_rows(tmp_path, row("bad", "FORBID_CONFIG", PULSE, condition=payload))
    assert not marker.exists()


def test_hard_conflict_needs_an_applicable_reviewed_exception(tmp_path):
    dep = row("follow", "REQUIRE_DEPENDENCY", DEP)
    block = row("block", "FORBID_CONFIG", PULSE)
    select = {"F-CALL": "SEND.1"}
    for entries in ((dep, block), (block, dep)):
        result = evaluate(compile_rows(tmp_path, *entries), fact(), selections=select)
        assert "DEPENDENCY_CONFLICT" in {i.code for i in result.issues}
        assert active(result) == {"follow.1", "block.1"}
    rules = compile_rows(tmp_path, dep | {"exceptions": ["block.1"]}, block)
    result = evaluate(rules, fact(), selections=select)
    assert not result.issues and active(result) == {"follow.1"}
    assert (
        result.derived_requirements
        and "source-options.assist" in result.derived_requirements[0].source_assertion_ids
    )
    assert active(evaluate(rules, fact(), selections={"F-CALL": "STORE.1"})) == {"block.1"}


def test_conflicting_fact_is_reported_even_when_sibling_is_false(tmp_path):
    expr = {
        "op": "all",
        "args": [ASSIST, {"op": "not", "arg": {"op": "gt", "path": "pulse.count", "value": 0}}],
    }
    rules = compile_rows(tmp_path, row("off", "FORBID_CONFIG", PULSE, condition=expr))
    result = evaluate(rules, fact(value=False), fact("pulse.count", None, ValueState.CONFLICT))
    assert result.outcomes[0].outcome == "FALSE"
    assert any(
        i.code == "SOURCE_CONFLICT" and "source-pulse.count" in i.evidence_ids
        for i in result.issues
    )
    assert not active(result)


@pytest.mark.parametrize(
    "changes",
    [
        {"condition": {"op": "eq", "path": "options.assist", "value": 0}},
        {"condition": {"op": "eq", "path": "not.registered", "value": True}},
        {"condition": {"op": "exec", "path": "options.assist", "value": True}},
        {"condition": {"op": "any", "args": []}},
        {"review_state": "UNREVIEWED"},
        {"reviewer": None},
        {"exceptions": ["missing.1"]},
        {"priority_category": "PREFERENCE"},
        {"effect": PULSE | {"sql": "select 1"}},
        {"effect": PULSE | {"function_id": "F-CALL"}},
    ],
)
def test_invalid_draft_is_rejected(tmp_path, changes):
    with pytest.raises(ValueError):
        compile_rows(tmp_path, row("bad", "FORBID_CONFIG", PULSE) | changes)


def test_same_function_dependency_conflicts_at_compile_time(tmp_path):
    with pytest.raises(ValueError, match="RULE_CARDINALITY_CONFLICT"):
        compile_rows(
            tmp_path,
            row(
                "bad",
                "REQUIRE_DEPENDENCY",
                DEP | {"function_id": "F-CALL", "allowed_configs": ["STORE.1"]},
            ),
        )


def test_scope_dates_review_and_unknown_protect_current_order(tmp_path):
    r = row("req", "REQUIRE_FUNCTION", {"function_id": "F-LAMP"}, effective_through="2026-01-01")
    rules = compile_rows(tmp_path, r)
    assert not active(evaluate(rules, scope="other"))
    assert not active(evaluate(rules, fact(), day=date(2026, 1, 2)))
    assert active(evaluate(rules, fact())) == {"req.1"}
    for f in (
        fact(value=None, state=ValueState.MISSING),
        fact(value=None, state=ValueState.NOT_APPLICABLE),
        fact(value=""),
        fact(value=0),
        fact().model_copy(update={"review_state": "UNREVIEWED"}),
    ):
        result = evaluate(rules, f)
        assert result.outcomes[0].outcome == "UNKNOWN" and result.unresolved_questions
        assert not result.derived_requirements
    with pytest.raises(ValueError):
        evaluate(rules, fact().model_copy(update={"order_snapshot_id": "older"}))


def test_in_any_and_numeric_predicates(tmp_path):
    expr = {
        "op": "any",
        "args": [
            {"op": "in", "path": "trim.code", "values": ["salt", "reed"]},
            {"op": "le", "path": "pulse.count", "value": 0},
        ],
    }
    rules = compile_rows(
        tmp_path, row("hint", "EVIDENCE_HINT", {"text": "Read the trim sheet"}, condition=expr)
    )
    assert active(evaluate(rules, fact("pulse.count", 0))) == {"hint.1"}
    assert evaluate(rules, fact("pulse.count", 1)).outcomes[0].outcome == "UNKNOWN"
    assert (
        evaluate(rules, fact("pulse.count", 2), fact("trim.code", "ash")).outcomes[0].outcome
        == "FALSE"
    )


def test_excluded_pair_blocks_branch_and_preference(tmp_path):
    rules = compile_rows(
        tmp_path,
        row("pair", "EXCLUDE_PAIR", {"left": SEND, "right": PULSE}),
        row("favor", "PREFER_CONFIG", PULSE),
    )
    result = evaluate(
        rules, fact(), selections={"F-CALL": "SEND.1"}, assessments=(assessment("PASS"),)
    )
    assert active(result) == {"pair.1"}
    result = evaluate(rules, fact(), selections={"F-CALL": "SEND.1", "F-LAMP": "PULSE.1"})
    assert result.issues


def test_template_compiles_to_saved_typed_predicates(monkeypatch):
    from busconfig.knowledge.rules import RuleSet, compile_rules

    monkeypatch.chdir(ROOT)
    sample = RuleSet.model_validate_json(
        (ROOT / "docs/examples/experience-rules-example.json").read_bytes()
    )
    compiled = compile_rules(
        source(Path("templates/experience_rules.xlsx")),
        fact_paths=PATHS,
        config_owners=OWNERS,
    )
    assert compiled == sample
    assert {r.action.type for r in compiled.rules} == {
        "REQUIRE_FUNCTION",
        "REQUIRE_DEPENDENCY",
        "FORBID_CONFIG",
        "EXCLUDE_PAIR",
        "PREFER_CONFIG",
        "EVIDENCE_HINT",
        "INFORMATIONAL",
    }
    assert all(r.locator.sheet == "Rules" and r.basis and r.reviewer for r in compiled.rules)


def test_shared_rule_evaluation_replays_results_and_earlier_payloads(tmp_path):
    from busconfig.domain.contracts import RuleEvaluation

    rules = compile_rows(tmp_path, row("off", "FORBID_CONFIG", PULSE))
    result = evaluate(rules, fact())
    restored = RuleEvaluation.model_validate_json(result.model_dump_json())
    assert restored == result and active(restored) == {"off.1"}
    old = {
        "schema_version": "1.0",
        "outcomes": [],
        "derived_requirements": [],
        "guards": [],
        "issues": [],
    }
    assert RuleEvaluation.model_validate_json(json.dumps(old)).model_dump(mode="json") == old


def test_distinct_hard_prohibitions_cannot_cancel_each_other(tmp_path):
    other = dict(function_id="F-LAMP", config_revision_id="DC.1")
    with pytest.raises(ValueError, match="exception|Exception"):
        compile_rows(
            tmp_path,
            row("dc", "FORBID_CONFIG", other, exceptions=["pulse.1"]),
            row("pulse", "FORBID_CONFIG", PULSE),
        )


def test_overlapping_versions_require_an_explicit_effective_boundary(tmp_path):
    first = row("off", "FORBID_CONFIG", PULSE, effective_through="2026-02-01")
    second = first | {
        "revision": "2",
        "rule_revision_id": "off.2",
        "effective_from": "2026-02-01",
        "effective_through": None,
    }
    with pytest.raises(ValueError, match="overlap"):
        compile_rows(tmp_path, first, second)
    rules = compile_rows(tmp_path, first, second | {"effective_from": date(2026, 2, 2)})
    assert active(evaluate(rules, fact(), day=date(2026, 2, 2))) == {"off.2"}


def test_reviewed_exception_cannot_erase_current_order_failure(tmp_path):
    dep = row("follow", "REQUIRE_DEPENDENCY", DEP, exceptions=["block.1"])
    rules = compile_rows(tmp_path, dep, row("block", "FORBID_CONFIG", PULSE))
    facts = fact()
    failed = assessment("FAIL")
    result = evaluate(rules, facts, selections={"F-CALL": "SEND.1"}, assessments=(failed,))
    assert result.excepted_rule_revision_ids == ("block.1",)
    assert result.derived_requirements
    (issue,) = result.issues
    assert issue.code == "DEPENDENCY_CONFLICT"
    assert {"evidence", "source-options.assist"} <= set(issue.evidence_ids)
    assert failed.checks[0].outcome == "FAIL"


def test_nested_unknown_only_requests_decisive_missing_paths(tmp_path):
    cond = {
        "op": "all",
        "args": [
            {"op": "any", "args": [ASSIST, {"op": "eq", "path": "trim.code", "value": "reed"}]},
            {"op": "gt", "path": "pulse.count", "value": 2},
        ],
    }
    rules = compile_rows(tmp_path, row("follow", "FORBID_CONFIG", PULSE, condition=cond))
    result = evaluate(rules, fact())
    (question,) = result.unresolved_questions
    assert "pulse.count" in question and "trim.code" not in question


def test_numeric_literal_cannot_round_into_a_different_predicate(tmp_path):
    from openpyxl import load_workbook

    from busconfig.knowledge.rules import compile_rules

    compile_rows(tmp_path, row("edge", "FORBID_CONFIG", PULSE))
    path = tmp_path / "rules.xlsx"
    book = load_workbook(path)
    book["Rules"].cell(
        2, HEADERS.index("condition") + 1
    ).value = '{"op":"eq","path":"threshold","value":0.10000000000000001}'
    book.save(path)
    with pytest.raises(ValueError, match="precision"):
        compile_rules(source(path), fact_paths={"threshold": "NUMBER"}, config_owners=OWNERS)


def test_rule_formulas_rejected_and_informational_text_inert(tmp_path):
    marker = tmp_path / "executed"
    note = row("memo", "INFORMATIONAL", {"text": f"open({str(marker)!r},'w')"}, condition=None)
    rules = compile_rows(tmp_path, note)
    result = evaluate(rules)
    assert not (result.effects or result.outcomes or result.issues or marker.exists())
    with pytest.raises(ValueError, match="Formula"):
        compile_rows(tmp_path, note | {"basis": "=1+1"})


def test_basis_and_reviewed_source_reference_are_independent(tmp_path):
    item = row("off", "FORBID_CONFIG", PULSE, basis="The alternate receiver cannot accept pulses.")
    rules = compile_rows(tmp_path, item)
    assert rules.rules[0].source_ref == "Fictional Mica bench note r1, clause 3"
    assert rules.rules[0].basis == item["basis"]
    with pytest.raises(ValueError):
        compile_rows(tmp_path, item | {"source_ref": None})


def test_exception_cannot_erase_a_compatible_function_demand(tmp_path):
    with pytest.raises(ValueError, match="Exception"):
        compile_rows(
            tmp_path,
            row("require", "REQUIRE_FUNCTION", {"function_id": "F-LAMP"}),
            row("ban", "FORBID_CONFIG", PULSE, exceptions=["require.1"]),
        )


def _sender_assessment(outcome):
    candidate = assessment(outcome)
    check = candidate.checks[0].model_copy(update={"config_revision_id": "SEND.1"})
    return candidate.model_copy(update={"config_revision_id": "SEND.1", "checks": (check,)})


def test_preferred_candidate_must_pass_its_own_dependency_guard(tmp_path):
    rules = compile_rows(
        tmp_path,
        row("prefer", "PREFER_CONFIG", SEND),
        row("dependency", "REQUIRE_DEPENDENCY", DEP),
        row("ban", "FORBID_CONFIG", PULSE),
    )
    result = evaluate(rules, fact(), assessments=(_sender_assessment("PASS"),))
    assert "prefer.1" not in active(result)


def test_unknown_check_on_selected_revision_withholds_other_preference(tmp_path):
    rules = compile_rows(tmp_path, row("prefer", "PREFER_CONFIG", PULSE))
    result = evaluate(
        rules,
        fact(),
        selections={"F-CALL": "SEND.1"},
        assessments=(assessment("PASS"), _sender_assessment("UNKNOWN")),
    )
    assert "prefer.1" not in active(result)


def test_model_only_pass_cannot_enable_preference(tmp_path):
    rules = compile_rows(tmp_path, row("prefer", "PREFER_CONFIG", PULSE))
    candidate = assessment("PASS")
    check = candidate.checks[0].model_copy(
        update={
            "comparator": "MODEL_COMPARISON",
            "requirement_ids": ("required-reset",),
            "evidence_ids": (),
        }
    )
    candidate = candidate.model_copy(update={"checks": (check,)})
    assert "prefer.1" not in active(evaluate(rules, fact(), assessments=(candidate,)))
    verified = (
        assessment("PASS")
        .checks[0]
        .model_copy(update={"check_id": "native-reset", "requirement_ids": ("required-reset",)})
    )
    corroborated = candidate.model_copy(update={"checks": (check, verified)})
    assert "prefer.1" in active(evaluate(rules, fact(), assessments=(corroborated,)))


@pytest.mark.parametrize("optional", [None, "PREFERENCE", "DISPLAY_ONLY"])
def test_versioned_method_checks_support_preferences_without_overriding_failures(
    tmp_path, optional
):
    rules = compile_rows(tmp_path, row("favor", "PREFER_CONFIG", PULSE))
    base = assessment("PASS")
    verified = base.checks[0].model_copy(
        update={"method": "EXACT_FIELD", "comparator": "typed-engineering-v1/EQ"}
    )
    other = (
        (
            verified.model_copy(
                update={"check_id": "description", "outcome": "FAIL", "decision_role": optional}
            ),
        )
        if optional
        else ()
    )
    candidate = base.model_copy(update={"checks": (verified, *other)})
    assert "favor.1" in active(evaluate(rules, fact(), assessments=(candidate,)))
    blocker = verified.model_copy(update={"outcome": "UNKNOWN"})
    declined = base.model_copy(update={"checks": (blocker, *other)})
    assert not active(evaluate(rules, fact(), assessments=(declined,)))


def test_explicit_model_method_cannot_masquerade_as_native(tmp_path):
    rules = compile_rows(tmp_path, row("favor", "PREFER_CONFIG", PULSE))
    base = assessment("PASS")
    untrusted = base.checks[0].model_copy(update={"method": "MODEL_COMPARISON"})
    candidate = base.model_copy(update={"checks": (untrusted,)})
    assert not active(evaluate(rules, fact(), assessments=(candidate,)))


@pytest.mark.parametrize(
    "method,evidence,blocked",
    [
        ("MODEL_COMPARISON", ("MODEL",), False),
        ("EXACT_FIELD", (), False),
        ("EXACT_FIELD", ("NATIVE",), True),
    ],
)
def test_only_independently_proven_failures_can_prune(tmp_path, method, evidence, blocked):
    rules = compile_rows(tmp_path, row("prefer", "PREFER_CONFIG", PULSE))
    base = assessment("FAIL")
    check = base.checks[0].model_copy(update={"method": method, "evidence_ids": evidence})
    result = evaluate(
        rules,
        fact(),
        selections={"F-LAMP": "PULSE.1"},
        assessments=(base.model_copy(update={"checks": (check,)}),),
    )
    assert any(i.code == "DEPENDENCY_CONFLICT" for i in result.issues) is blocked
    assert not active(result)
