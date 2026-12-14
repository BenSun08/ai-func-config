"""Development-only comparison controls, independent of live inference."""

import json
from pathlib import Path

import pytest

from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.pipeline import run_pipeline

PROJECT = Path(__file__).resolve().parents[2]
REF = PROJECT / "evals/gold/semantic_dev.json"


@pytest.fixture(scope="module")
def suite(tmp_path_factory):
    from evals.runners.semantic_inputs import development_inputs

    return development_inputs(tmp_path_factory.mktemp("model-eval"))


def test_development_inputs_are_paired_native_and_gold_free(suite, tmp_path):
    from evals.runners.semantic_inputs import development_inputs

    knowledge, cases = suite
    second, repeated = development_inputs(tmp_path)
    assert knowledge.snapshot_id == second.snapshot_id
    expected = json.loads(REF.read_text())
    split = json.loads((PROJECT / "evals/splits.json").read_text())["development"]
    assert sorted(c.name for c in cases) == sorted(expected)
    assert len(cases) == 9
    for case, other in zip(cases, repeated, strict=True):
        assert case.family in split
        assert case.input_hash == other.input_hash == canonical_hash(case.order)
        assert [p.document for p in case.parsed] == list(case.order.source_documents)
        body = canonical_json(case.order).decode()
        assert str(tmp_path) not in body
        assert all(marker not in body for marker in ["expected", "gold/", "recommendation"])
        assert case.stage == expected[case.name]["stage"]
        if case.name == "tail":
            assert "EXCEPTION" in body and len(case.order.issues) > 0


def test_m1_baseline_is_retained_on_the_extended_orders(suite):
    knowledge, cases = suite
    expected = json.loads(REF.read_text())
    for case in cases:
        draft = run_pipeline(case.order, knowledge)
        draft.check_binding()
        reference = expected[case.name]
        assert dict(draft.plan.selections) == reference["selection"], case.name
        assert draft.validation.approval_eligible is reference["eligible"], case.name
        if case.stage == "link":
            assert sum(link.disposition == "UNCERTAIN" for link in case.order.links) == 2
        if case.stage == "extract":
            assert "UNPARSED_REQUIREMENT" in {i.code for i in case.order.issues}
        if case.name == "tail":
            assert "UNPARSED_REQUIREMENT" in {i.code for i in draft.validation.issues}
