"""Whole-order consistency over native, typed clauses is independent of candidate checks."""

import pytest
from test_order_interpretation import interpret, link, source
from test_order_validation import validate
from test_planner import select
from test_retrieval import catalog

from busconfig.domain.contracts import InputDomain, Predicate
from busconfig.domain.serialization import canonical_json
from busconfig.validation import order as validator
from busconfig.validation.source_behavior import findings

A = "A = TRUE"
DOUBLE = "NOT(NOT(A = TRUE))"
BOTH = "ALL(A = TRUE, B = TRUE)"
SIGNALS = ("A", "B", "C", "L", "M")
VALUES = {"A": (True, False), "B": (True, False)}
AB = Predicate(
    operator="ALL",
    operands=tuple(Predicate(operator="EQ", signal=k, value=True) for k in ("A", "B")),
)


def statement(trigger=A, action="L = TRUE"):
    return f"WHEN {trigger} THEN SET {action}"


def run(order):
    k = catalog([], "F-LAMP")
    proposal = select(order, k)
    # No candidate and no planner warning can settle a contradiction in the order.
    report = validate(order, proposal.model_copy(update={"issues": ()}), k)
    return [i for i in report.issues if i.code in {"SOURCE_CONFLICT", "UNVERIFIED_BEHAVIOR"}]


def description(text, component="X"):
    return {"Item": "F-LAMP", "Component ID": component, "Control description": text}


def native(tmp_path, left, right, domain=None):
    doc = source(tmp_path, "L", [description(left + "\n" + right)])
    return link(interpret(doc, signal_ids=SIGNALS, behavior_domain=domain))


@pytest.mark.parametrize(
    ("trigger", "domain", "code"),
    [
        (DOUBLE, None, "SOURCE_CONFLICT"),
        ("NOT(A = FALSE)", None, "SOURCE_CONFLICT"),
        ("ANY(A = TRUE, ALL(B = TRUE,A = TRUE))", None, "SOURCE_CONFLICT"),
        ("A = FALSE", None, None),
        ("NOT(A = TRUE)", None, None),
        (BOTH, None, "UNVERIFIED_BEHAVIOR"),
        (BOTH, InputDomain(values=VALUES), "SOURCE_CONFLICT"),
        (
            BOTH,
            InputDomain(values=VALUES, valid_when=Predicate(operator="NOT", operands=(AB,))),
            None,
        ),
        (
            "B = TRUE",
            InputDomain(values=VALUES, valid_when=Predicate(operator="NOT", operands=(AB,))),
            None,
        ),
        ("B = TRUE", InputDomain(values={"A": (False, True)}), "UNVERIFIED_BEHAVIOR"),
        ("A = 1", None, "UNVERIFIED_BEHAVIOR"),
        ("A = TRUE", None, "SOURCE_CONFLICT"),
    ],
)
def test_opposing_actions_on_a_single_device(tmp_path, trigger, domain, code):
    order = native(tmp_path, statement(), statement(trigger, "L = FALSE"), domain)
    raw = canonical_json(order)
    issues = run(order)
    if code:
        [problem] = issues
        assert problem.code == code and problem.severity == "BLOCKING"
        assert {c.clause_id for c in order.clauses if c.kind == "BEHAVIOR"} <= set(
            problem.evidence_ids
        )
        assert problem.resolution_target == order.instances[0].instance_id
    else:
        assert not issues
    assert canonical_json(order) == raw


@pytest.mark.parametrize(
    ("first", "second", "code"),
    [
        ("TRUE", "TRUE", None),
        ("FALSE", "0", "SOURCE_CONFLICT"),
        ("TRUE POLARITY ACTIVE_LOW", "TRUE POLARITY ACTIVE_HIGH", "SOURCE_CONFLICT"),
        ("TRUE AFTER 1 s", "TRUE AFTER 1000 ms", None),
        ("TRUE AFTER 2 ms", "TRUE AFTER 1 ms", "SOURCE_CONFLICT"),
        ("TRUE", "TRUE AFTER 1 ms", None),
        ("TRUE RESET WHEN B = TRUE", "TRUE RESET WHEN NOT(B = FALSE)", None),
        ("TRUE RESET WHEN B = TRUE", "TRUE RESET WHEN B = FALSE", "UNVERIFIED_BEHAVIOR"),
        ("TRUE RESET WHEN B = FALSE", "TRUE RESET WHEN B = 0", "UNVERIFIED_BEHAVIOR"),
        ("TRUE RESET WHEN B = 1", "TRUE RESET WHEN B = TRUE", "UNVERIFIED_BEHAVIOR"),
    ],
)
def test_typed_values_and_explicit_timing_polarity_and_reset(tmp_path, first, second, code):
    order = native(tmp_path, statement(A, "L = " + first), statement(DOUBLE, "L = " + second))
    assert [i.code for i in run(order)] == ([code] if code else [])


@pytest.mark.parametrize(
    ("other", "action", "code"),
    [
        ("X", "L = FALSE", "SOURCE_CONFLICT"),
        ("Y", "L = FALSE", None),
        ("X", "M = FALSE", None),
    ],
)
def test_only_confirmed_linked_entities_with_the_same_output_share_scope(
    tmp_path, other, action, code
):
    doc1 = source(tmp_path, "ONE", [description(statement())])
    doc2 = source(tmp_path, "TWO", [description(statement(DOUBLE, action), other)], role="pins")
    order = link(interpret(doc1, doc2, signal_ids=SIGNALS))
    issues = run(order)
    assert [i.code for i in issues] == ([code] if code else [])
    if code:
        assert {c.source_span.block_id for c in order.clauses if c.kind == "BEHAVIOR"} <= set(
            issues[0].evidence_ids
        )


@pytest.mark.parametrize("scope", ["PLANNED_USE", "HISTORICAL_REFERENCE", "OTHER_DEVICE"])
def test_noncurrent_or_unrelated_domain_evidence_cannot_hide_simultaneous_outputs(tmp_path, scope):
    text = statement() + "\n" + statement(BOTH, "L = FALSE")
    if scope == "OTHER_DEVICE":
        doc = source(
            tmp_path, "D", [description(text), description("FUNCTION F-LAMP REQUIRED", "Y")]
        )
        ref = next(
            b.block_id for b in doc.source_blocks if b.raw_text == "FUNCTION F-LAMP REQUIRED"
        )
    else:
        row = description(text)
        doc = source(
            tmp_path,
            "D",
            [row | {"Earlier": "Restrict B"}],
            scopes={"CURRENT_ORDER": tuple(row), scope: ("Earlier",)},
        )
        ref = next(b.block_id for b in doc.source_blocks if b.raw_text == "Restrict B")
    domain = InputDomain(
        values=VALUES, valid_when=Predicate(operator="NOT", operands=(AB,)), evidence_ids=(ref,)
    )
    order = link(interpret(doc, signal_ids=SIGNALS, behavior_domain=domain))
    [result] = run(order)
    assert result.code == "UNVERIFIED_BEHAVIOR" and ref not in result.evidence_ids


def test_cross_clause_comparison_is_bounded_and_exhaustion_is_visible(tmp_path):
    lines = [statement(f"A = {i}", f"L = {i}") for i in range(26)]
    doc = source(tmp_path, "MANY", [description("\n".join(lines))])
    order = link(interpret(doc, signal_ids=SIGNALS))
    [blocker] = run(order)
    assert blocker.code == "UNVERIFIED_BEHAVIOR" and "limit" in blocker.message
    assert len([r for r in blocker.evidence_ids if r.startswith("CLAUSE-")]) >= 2


def test_multiple_source_actions_bind_the_validator_but_simple_snapshots_keep_their_pin(tmp_path):
    base = source(tmp_path, "ONE", [description(statement())])
    original = link(interpret(base, signal_ids=SIGNALS))
    multiple = native(tmp_path, statement(), statement(DOUBLE, "L = FALSE"))
    assert validator.report_version(original) == validator.report_version()
    assert validator.report_version(multiple) != validator.report_version()


def test_missing_device_on_a_clause_is_not_an_implicit_match_or_a_sort_error(tmp_path):
    doc = source(tmp_path, "L", [description(statement() + "\n" + statement(DOUBLE, "L = FALSE"))])
    order = interpret(doc, signal_ids=SIGNALS)
    target = next(c for c in order.clauses if c.kind == "BEHAVIOR")
    clauses = tuple(
        c.model_copy(update={"subject_id": None}) if c is target else c for c in order.clauses
    )
    [problem] = findings(link(order.model_copy(update={"clauses": clauses})))
    assert problem.code == "UNVERIFIED_BEHAVIOR"
    assert target.clause_id in problem.evidence_ids
    assert problem.resolution_target == target.clause_id


def test_large_domain_evidence_cannot_expand_every_pair_or_silence_a_contradiction(tmp_path):
    doc = source(tmp_path, "L", [description(statement() + "\n" + statement(BOTH, "L = FALSE"))])
    ref = next(b.block_id for b in doc.source_blocks if b.raw_text.startswith("WHEN"))
    domain = InputDomain(
        values=VALUES,
        valid_when=Predicate(operator="NOT", operands=(AB,)),
        evidence_ids=(ref,) * 129,
    )
    order = link(interpret(doc, signal_ids=SIGNALS, behavior_domain=domain))
    [blocker] = run(order)
    assert blocker.code == "UNVERIFIED_BEHAVIOR" and len(blocker.evidence_ids) <= 6


@pytest.mark.parametrize("condition", [A, DOUBLE])
@pytest.mark.parametrize(
    ("reset", "expected"),
    [
        ("NOT(B = TRUE)", None),
        ("B = 0", "UNVERIFIED_BEHAVIOR"),
        ("B = TRUE", "UNVERIFIED_BEHAVIOR"),
    ],
)
def test_reset_verdict_is_independent_of_trigger_spelling(tmp_path, condition, reset, expected):
    order = native(
        tmp_path,
        statement(A, "L = TRUE RESET WHEN B = FALSE"),
        statement(condition, "L = TRUE RESET WHEN " + reset),
    )
    assert [i.code for i in run(order)] == ([expected] if expected else [])


@pytest.mark.parametrize("ref_kind", ["block", "assertion", "control"])
def test_disputed_evidence_cannot_restrict_simultaneous_actions(tmp_path, ref_kind):
    primary = "SET mechanism = momentary"
    text = statement() + "\n" + statement("B = TRUE", "L = FALSE")
    rows = [description(text), description(primary)]
    if ref_kind != "control":
        rows.append(description("SET mechanism = latching"))
    doc = source(tmp_path, "D", rows)
    original = link(interpret(doc, signal_ids=SIGNALS))
    [block] = [b.block_id for b in doc.source_blocks if b.raw_text == primary]
    [claim] = [
        a.assertion_id
        for a in original.assertions
        if a.property == "mechanism" and block in a.source_block_ids
    ]
    ref = claim if ref_kind == "assertion" else block
    domain = InputDomain(
        values=VALUES, valid_when=Predicate(operator="NOT", operands=(AB,)), evidence_ids=(ref,)
    )
    order = link(interpret(doc, signal_ids=SIGNALS, behavior_domain=domain))
    assert [i.code for i in findings(original)] == ["UNVERIFIED_BEHAVIOR"]
    if ref_kind == "control":
        assert not list(findings(order))
        return
    assert any(i.code == "SOURCE_CONFLICT" and ref in i.evidence_ids for i in order.issues)
    [result] = findings(order)
    assert result.code == "UNVERIFIED_BEHAVIOR" and ref not in result.evidence_ids


@pytest.mark.parametrize("replacement", ["momentary", "latching"])
def test_only_corroborated_original_claims_can_supply_a_domain(tmp_path, replacement):
    from busconfig.domain.contracts import ReviewedFact, ReviewState

    text = statement() + "\n" + statement("B = TRUE", "L = FALSE")
    doc = source(tmp_path, "M", [description(text), description("SET mechanism = momentary")])
    order = link(interpret(doc, signal_ids=SIGNALS))
    [fact] = [f for f in order.facts if f.property == "mechanism"]
    answer = ReviewedFact(
        request_hash="sha256:" + "a" * 64,
        source_revision_id="R1",
        reviewer="desk",
        reason="Recheck the input",
        basis="Synthetic receipt",
        source_fact_id=fact.fact_id,
        fact_id=fact.fact_id,
        subject_id=fact.subject_id,
        function_id="F-LAMP",
        property="mechanism",
        assertion_ids=fact.assertion_ids,
        value=replacement,
    )
    domain = InputDomain(
        values=VALUES,
        valid_when=Predicate(operator="NOT", operands=(AB,)),
        evidence_ids=fact.assertion_ids,
    )
    updated = link(
        interpret(
            doc, signal_ids=SIGNALS, behavior_domain=domain, review=ReviewState(facts=(answer,))
        )
    )
    if replacement == "momentary":
        assert not list(findings(updated))
    else:
        [result] = findings(updated)
        assert result.code == "UNVERIFIED_BEHAVIOR"
        assert not set(result.evidence_ids).intersection(fact.assertion_ids)


@pytest.mark.parametrize(
    ("reset", "expected"),
    [
        ("ALL(B = TRUE, B = FALSE)", []),
        ("NOT(ANY(B = TRUE, B = FALSE))", []),
        ("B = FALSE", ["UNVERIFIED_BEHAVIOR"]),
        ("B = 0", ["UNVERIFIED_BEHAVIOR"]),
    ],
)
def test_two_empty_reset_sets_agree_without_inventing_a_shared_trigger(tmp_path, reset, expected):
    never = "ALL(B = TRUE, B = FALSE)"
    order = native(
        tmp_path,
        statement(A, "L = TRUE RESET WHEN " + never),
        statement(DOUBLE, "L = TRUE RESET WHEN " + reset),
    )
    assert [i.code for i in run(order)] == expected
    mutually_inactive = native(
        tmp_path,
        statement(never, "L = TRUE"),
        statement("NOT(ANY(B = TRUE, B = FALSE))", "L = FALSE"),
    )
    assert not run(mutually_inactive)


@pytest.mark.parametrize(
    ("trigger", "domain"),
    [
        ("ALL(B = TRUE, B = FALSE)", None),
        (A, InputDomain(values={"A": (False,)})),
        (BOTH, InputDomain(values=VALUES, valid_when=Predicate(operator="NOT", operands=(AB,)))),
    ],
)
@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("TRUE", "FALSE"),
        ("TRUE AFTER 10 ms", "TRUE AFTER 0 ms"),
        ("TRUE POLARITY ACTIVE_LOW", "TRUE POLARITY ACTIVE_HIGH"),
    ],
)
def test_inactive_trigger_does_not_create_a_link_conflict(tmp_path, trigger, domain, left, right):
    order = native(
        tmp_path, statement(trigger, "L = " + left), statement(trigger, "L = " + right), domain
    )
    assert len([r for r in order.requirements if r.behavior]) == 2
    assert not run(order)
    assert not any(i.code == "SOURCE_CONFLICT" for i in order.issues)


@pytest.mark.parametrize("supported", [False, True])
def test_unreachable_trigger_only_uses_a_supported_domain(tmp_path, supported):
    line = statement(A) + "\n" + statement(A, "L = FALSE")
    doc = source(tmp_path, "L", [description(line)])
    ref = next(b.block_id for b in doc.source_blocks if b.raw_text == line)
    domain = InputDomain(values={"A": (False,)}, evidence_ids=(ref if supported else "elsewhere",))
    order = link(interpret(doc, signal_ids=SIGNALS, behavior_domain=domain))
    assert [i.code for i in run(order)] == ([] if supported else ["UNVERIFIED_BEHAVIOR"])
