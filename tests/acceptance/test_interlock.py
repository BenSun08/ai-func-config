"""Development-only E04 example, independent of Mica and the paired experiments."""

from itertools import product

import pytest

from busconfig.orders.native import native_document_id, read_order_sources
from busconfig.pipeline import run_pipeline
from busconfig.validation.order import validate_order


@pytest.fixture(scope="module")
def gallery(tmp_path_factory):
    from synthetic.renderers.interlock import render_interlock

    return render_interlock(tmp_path_factory.mktemp("gallery") / "interlock")


def test_interlock_native_behavior_and_truth_tables(gallery):
    # Hand-authored in 00, 01, 10, 11 order. No runtime verifier computes this reference.
    outputs = {"I1.1": (False, False, True, True), "I2.1": (False, True, False, True)}
    assert set(gallery.orders) == {"A", "B", "BOTH"}
    assert gallery.knowledge.function_ids == ("F-INTERLOCK",)
    assert {c.config_revision_id for c in gallery.knowledge.config_revisions} == outputs.keys()
    blocks = {b.block_id: b for b in gallery.library.source_blocks}
    for candidate in gallery.knowledge.config_revisions:
        spec = candidate.formal_behavior
        (ref,) = spec.evidence_ids
        assert spec.mode == "EXACT_WITHIN_DOMAIN"
        assert ref in candidate.source_block_ids
        assert blocks[ref].locator.heading_path == (
            "F-INTERLOCK — Gallery panel",
            candidate.config_revision_id,
        )
        assert blocks[ref].raw_text == candidate.behavior
        assert blocks[ref].effective_status == "CURRENT"
        (rule,) = spec.rules
        assert rule.trigger == "LEVEL" and rule.delay_ms is None and rule.reset is None
        assert rule.output == "WAIT" and rule.effect == "ASSIGN" and rule.value is True
        assert rule.condition.operator == "EQ" and rule.condition.value is True
        assert candidate.behavior == (
            f"Display WAIT while {rule.condition.signal} is TRUE, otherwise clear WAIT. "
            "Evaluate synchronously at each level without delay."
        )
        assert spec.defaults["WAIT"] is False
        for (a, b), expected in zip(
            product((False, True), repeat=2), outputs[candidate.config_revision_id], strict=True
        ):
            high = {"OPEN_A": a, "OPEN_B": b}[rule.condition.signal]
            assert (rule.value if high else spec.defaults["WAIT"]) is expected


@pytest.mark.parametrize(
    "case,signals,selection",
    [
        ("A", ("OPEN_A",), {"F-INTERLOCK": "I1.1"}),
        ("B", ("OPEN_B",), {"F-INTERLOCK": "I2.1"}),
        ("BOTH", ("OPEN_A", "OPEN_B"), {}),
    ],
    ids=("A", "B", "BOTH"),
)
def test_interlock_single_choice(gallery, case, signals, selection):
    order = gallery.orders[case]
    assert not order.issues and not order.residual_demands
    assert order.context.behavior_domain.values == {
        "OPEN_A": (False, True),
        "OPEN_B": (False, True),
    }
    cells = {b.locator.cells[0]: b for b in order.source_blocks if b.locator.sheet == "logic"}
    assert cells["A4"].raw_text == "Gallery panel"
    lines = ["FUNCTION F-INTERLOCK REQUIRED"] + [
        f"WHEN {signal} = TRUE THEN SET WAIT = TRUE" for signal in signals
    ]
    assert cells["B4"].raw_text.splitlines() == lines
    clauses = [c for c in order.clauses if c.source_span.block_id == cells["B4"].block_id]
    assert [c.raw_text for c in clauses] == lines
    assert all(c.statement_scope == "CURRENT_ORDER" and c.requirement_id for c in clauses)
    draft = run_pipeline(order, gallery.knowledge)
    draft.check_binding()
    assert draft.plan.search.complete
    assert set(draft.plan.search.searched_revision_ids) == {"I1.1", "I2.1"}
    assert dict(draft.decision.payload.selections) == selection
    assert draft.validation.approval_eligible is bool(selection)
    if selection:
        assert draft.plan.best_plan_count == 1
        (check,) = draft.validation.checks
        assert check.method == "TRUTH_TABLE" and check.outcome == "PASS"
        assert "4 valid input combinations" in check.verification_scope
        assert "unspecified behavior unassessed" in check.verification_scope
        return

    assert draft.plan.search.unresolved_function_ids == ("F-INTERLOCK",)
    assert draft.plan.assessments[0].resolution == "CONFLICT"
    assert {c.requirement_id for c in clauses[1:]} <= {
        issue.resolution_target
        for issue in draft.validation.issues
        if issue.code == "UNCOVERED_REQUIREMENT" and issue.severity == "BLOCKING"
    }
    # Each alternative misses one compulsory high level. Neither can stand in for the pair.
    for revision, (a, b) in {"I1.1": (False, True), "I2.1": (True, False)}.items():
        forced = draft.plan.model_copy(
            update={"selections": {"F-INTERLOCK": revision}, "issues": ()}
        )
        report = validate_order(order, forced, gallery.knowledge)
        assert not report.approval_eligible
        assert "INELIGIBLE_SELECTION" in {issue.code for issue in report.issues}
        (check,) = report.checks
        assert check.method == "TRUTH_TABLE" and check.proven_failure
        assert set(check.requirement_ids) == {c.requirement_id for c in clauses[1:]}
        assert check.counterexample["inputs"]["OPEN_A"] is a
        assert check.counterexample["inputs"]["OPEN_B"] is b
        assert check.counterexample["output"] == "WAIT"
        assert check.counterexample["expected"] is True
        assert check.counterexample["actual"] is False


def test_interlock_unregistered_subject_stays_unresolved(gallery):
    # The same workbook uses a label absent from the standard Mica alias registry.
    (doc,) = gallery.orders["A"].source_documents
    profile = "mica-logic-v1"
    source = doc.model_copy(
        update={
            "original_path": str(gallery.directory / doc.original_path),
            "layout_profile": profile,
            "document_id": native_document_id(
                doc.role, doc.business_revision, doc.byte_hash, doc.parser_version, profile
            ),
        }
    )
    order = read_order_sources([source], gallery.knowledge, signal_ids=("OPEN_A", "OPEN_B", "WAIT"))
    (residual,) = order.residual_demands
    assert residual.code == "UNMAPPED_REQUIREMENT"
    (behavior,) = [r for r in order.requirements if r.behavior]
    assert residual.requirement_id == behavior.requirement_id
    # Give the control the same input domain so a missing domain cannot mask a false match.
    context = order.context.model_copy(
        update={"behavior_domain": gallery.orders["A"].context.behavior_domain}
    )
    order = order.model_copy(update={"context": context})
    draft = run_pipeline(order, gallery.knowledge)
    assert not draft.decision.payload.selections
    assert not draft.validation.approval_eligible
