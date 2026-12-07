"""T07 contracts on fictional native order rows and pinned catalog revisions."""

import json
from pathlib import Path

import pytest
from test_order_interpretation import interpret, link, source

from busconfig.domain.contracts import (
    CandidateAssessment,
    CandidateCheck,
    ConfigRevision,
    KnowledgeSnapshot,
    ValueState,
)
from busconfig.knowledge.snapshots import load_published_snapshot


@pytest.fixture(scope="module")
def mica():
    path = Path(__file__).resolve().parents[2] / "docs/examples/mica-knowledge/snapshot.json"
    return load_published_snapshot(
        path, expected_snapshot_id=json.loads(path.read_bytes())["snapshot_id"]
    )


def config(revision, function, behavior=""):
    return ConfigRevision(
        config_revision_id=revision,
        configuration_id=revision,
        function_id=function,
        revision="1",
        behavior=behavior,
        applicability="Local synthetic context",
        attributes={},
        source_block_ids=(),
    )


def catalog(configs, *functions):
    return KnowledgeSnapshot(
        snapshot_id="TEST-K1",
        function_ids=tuple(functions),
        config_revisions=tuple(configs),
        attribute_revision_ids=(),
        rule_revision_ids=(),
        composition_template_revision_ids=(),
    )


def test_packet_contains_support_conflict_and_missing_fields(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.evidence import build_order_evidence

    rows = [
        {
            "Item": "F-BEACON",
            "Component ID": "BEACON-1",
            "Control description": (
                "SET mechanism = toggle\nSET mechanism = momentary\nSET resets_on_clear = FALSE"
            ),
        },
        {"Item": "F-LAMP", "Component ID": "LAMP-1", "Control description": "SET lens = lilac"},
    ]
    order = link(interpret(source(tmp_path, "LOG", rows), catalog=mica.function_ids))
    result = build_order_evidence(order, Function(function_id="F-BEACON"), mica)
    excerpts = {e.clause.raw_text: e for e in result.excerpts}
    assert excerpts["SET mechanism = toggle"].role == "CONTRARY"
    assert excerpts["SET mechanism = momentary"].role == "CONTRARY"
    assert excerpts["SET resets_on_clear = FALSE"].role == "SUPPORT"
    assert "SET lens = lilac" not in excerpts
    assert {fact.property: fact.value_state for fact in result.facts}[
        "mechanism"
    ] is ValueState.CONFLICT
    assert any("mechanism" in question for question in result.unanswered_questions)
    assert result.source_documents[0].business_revision == "r1"
    assert excerpts["SET mechanism = momentary"].clause.source_span.text_span.start > 0
    assert "assessments" not in result.model_dump()


def test_copied_evidence_is_not_three_independent_sources(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import discover_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    row = {
        "Item": "F-BEACON",
        "Component ID": "BEACON-1",
        "Control description": "SET resets_on_clear = FALSE",
    }
    one = source(tmp_path, "A", [row])
    copies = [source(tmp_path, label, [row]) for label in ("B", "C")]
    original, copied = (
        link(interpret(*inputs, catalog=mica.function_ids)) for inputs in [(one,), (one, *copies)]
    )
    context = build_order_evidence(copied, Function(function_id="F-BEACON"), mica)
    excerpts = [e for e in context.excerpts if e.clause.raw_text == row["Control description"]]
    assert len({e.clause.source_span.block_id for e in excerpts}) == 3
    assert len({e.lineage_id for e in excerpts}) == 1

    traces = [discover_candidates(order, mica, policy="row") for order in (original, copied)]
    assert traces[0].scores == traces[1].scores
    assert set(traces[1].scores.values()) == {-1, 1}
    assert len(traces[1].queries) == 3


def test_known_function_keeps_all_eligible_alternatives(tmp_path):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    revisions = [
        config(f"LAMP-{index:03}", "F-LAMP", "searchlight" if index == 0 else "")
        for index in range(112)
    ]
    knowledge = catalog(revisions, "F-LAMP")
    order = link(
        interpret(
            source(
                tmp_path,
                "A",
                [{"Item": "F-LAMP", "Control description": "FUNCTION F-LAMP REQUIRED"}],
            )
        )
    )
    context = build_order_evidence(order, Function(function_id="F-LAMP"), knowledge)
    result = retrieve_candidates(context, knowledge)
    assert result.candidates == tuple(revisions)
    assert result.search.complete
    assert result.search.nodes_visited == 112
    assert not result.exclusions
    with pytest.raises(ValueError, match="complete known family"):
        result.model_copy(update={"candidates": result.candidates[:-1]})


def test_only_confirmed_hard_mismatch_can_exclude(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    row = {
        "Item": "F-BEACON",
        "Component ID": "BEACON-1",
        "Control description": "SET resets_on_clear = FALSE",
    }
    order = link(interpret(source(tmp_path, "A", [row]), catalog=mica.function_ids))
    context = build_order_evidence(order, Function(function_id="F-BEACON"), mica)
    result = retrieve_candidates(context, mica)
    assert len(result.candidates) == len(result.exclusions) == 1
    [exclusion] = result.exclusions
    assert exclusion.candidate.config_revision_id != result.candidates[0].config_revision_id
    assert exclusion.comparisons[0].outcome == "FAIL"
    assert exclusion.comparisons[0].order_value is False
    assert exclusion.comparisons[0].candidate_value is True
    assert len(exclusion.comparisons[0].evidence_ids) == 2
    assert any("mechanism" in question for question in context.unanswered_questions)


def test_search_limit_does_not_confirm_library_gap(tmp_path):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    knowledge = catalog([config(f"R{i:03}", "F-LAMP", "searchlight") for i in range(120)], "F-LAMP")
    order = link(
        interpret(
            source(tmp_path, "A", [{"Item": "F-OTHER", "Control description": "searchlight"}])
        )
    )
    context = build_order_evidence(order, Function(function_id="F-OTHER"), knowledge)
    result = retrieve_candidates(context, knowledge)
    assert [step.limit for step in result.search.passes] == [20, 100]
    assert [len(step.revision_ids) for step in result.search.passes] == [20, 100]
    assert len(result.candidates) == 100
    assert result.search.budget_exhausted and not result.search.complete
    assert result.search.unresolved_function_ids == ("F-OTHER",)
    assert result.outcome == "UNRESOLVED_MAPPING"


def test_hybrid_runs_residual_query_and_traces_raw_and_expanded_revisions(tmp_path):
    from busconfig.retrieval.candidates import discover_candidates

    knowledge = catalog(
        [
            config("LAMP-A", "F-LAMP", "violet beacon"),
            config("LAMP-B", "F-LAMP", "amber"),
            config("TONE.1", "F-TONE", "chirp"),
        ],
        "F-LAMP",
        "F-TONE",
    )
    rows = [
        {"Item": "F-LAMP", "Control description": "FUNCTION F-LAMP REQUIRED"},
        {"Item": "Shelf", "Control description": "chirp"},
        {"Item": "Desk", "Control description": "quartz"},
    ]
    first = link(interpret(source(tmp_path, "A", rows), catalog=knowledge.function_ids))
    second = link(interpret(source(tmp_path, "B", rows[::-1]), catalog=knowledge.function_ids))
    function = discover_candidates(first, knowledge, policy="function", row_limit=1)
    row = discover_candidates(first, knowledge, policy="row", row_limit=1)
    hybrid = discover_candidates(first, knowledge, policy="hybrid", row_limit=1)
    reordered = discover_candidates(second, knowledge, policy="hybrid", row_limit=1)
    assert len(row.queries) == 3
    assert {q.trigger for q in hybrid.queries} == {"RESIDUAL_DEMAND"}
    assert {q.disposition for q in hybrid.queries} == {"HITS", "ZERO_HITS"}
    assert hybrid.confirmed_function_ids == ("F-LAMP",)
    assert hybrid.tentative_function_ids == ("F-TONE",)
    assert hybrid.raw_revision_ids == ("TONE.1",)
    assert hybrid.expanded_revision_ids == ("LAMP-A", "LAMP-B", "TONE.1")
    assert function.expanded_revision_ids == ("LAMP-A", "LAMP-B")
    assert hybrid.residual_clause_ids == tuple(sorted(d.clause_id for d in first.residual_demands))
    assert reordered.raw_revision_ids == hybrid.raw_revision_ids
    assert reordered.expanded_revision_ids == hybrid.expanded_revision_ids
    assert reordered.scores == hybrid.scores


def test_packet_retains_full_config_parent_context(tmp_path, mica):
    from busconfig.domain.contracts import EvidencePacket, Function
    from busconfig.retrieval.candidates import discover_candidates, retrieve_candidates
    from busconfig.retrieval.evidence import build_comparison_packet, build_order_evidence

    order = link(
        interpret(
            source(
                tmp_path,
                "A",
                [{"Item": "F-CALL", "Control description": "FUNCTION F-CALL REQUIRED"}],
            ),
            catalog=mica.function_ids,
        )
    )
    trace = discover_candidates(order, mica, policy="row", row_limit=1)
    assert len(trace.raw_revision_ids) == 1
    assert trace.expanded_revision_ids == ("SEND.1", "STORE.1")
    ctx = build_order_evidence(order, Function(function_id="F-CALL"), mica)
    candidates = retrieve_candidates(ctx, mica)
    check = CandidateCheck(
        check_id="T08-HANDOFF",
        config_revision_id="SEND.1",
        outcome="UNKNOWN",
        comparator="example-timing-v1",
        requirement_ids=(ctx.requirements[0].requirement_id,),
        evidence_ids=(ctx.source_blocks[0].block_id,),
    )
    assessment = CandidateAssessment(
        config_revision_id="SEND.1",
        checks=(check,),
        evidence_sufficient=False,
        issues=(),
        context_hash=ctx.context_hash,
    )
    result = build_comparison_packet(ctx, candidates, [assessment])
    send = next(s for s in result.candidates.sources if s.config_revision_id == "SEND.1")
    assert send.function_heading.raw_text.startswith("F-CALL")
    assert send.configuration_heading.raw_text == "SEND.1"
    [revision] = [c for c in result.candidates.candidates if c.config_revision_id == "SEND.1"]
    assert revision.revision == "1" and len(send.body) > 1
    assert (
        tuple(b.block_id for b in (send.configuration_heading, *send.body))
        == revision.source_block_ids
    )
    assert result.differences == (check,)
    rule = next(r for r in result.rules if r.rule_revision_id == "RECEIVER.1")
    assert rule.effective_from == next(
        r.effective_from for r in mica.contents.rules.rules if r.rule_revision_id == "RECEIVER.1"
    )
    assert rule.source_locator.sheet == "Rules"
    assert [t.template_revision_id for t in result.composition_templates] == [
        "MICA-CALL-ANNUNCIATION.1"
    ]
    assert EvidencePacket.model_validate_json(result.model_dump_json()) == result
    with pytest.raises(ValueError, match="context"):
        build_comparison_packet(
            ctx, candidates, [assessment.model_copy(update={"context_hash": "sha256:" + "0" * 64})]
        )


def test_frontier_budget_marks_preparation_incomplete(tmp_path, mica):
    from busconfig.retrieval.candidates import discover_candidates, expand_frontier

    order = link(
        interpret(
            source(
                tmp_path,
                "A",
                [{"Item": "F-CALL", "Control description": "FUNCTION F-CALL REQUIRED"}],
            ),
            catalog=mica.function_ids,
        )
    )
    discovery = discover_candidates(order, mica, policy="hybrid")
    limited = expand_frontier(order, mica, discovery, limit=1)
    assert not limited.complete and limited.budget_exhausted
    assert tuple(limited.candidate_sets) == ("F-CALL",)
    assert limited.pending_function_ids == ("F-LAMP",)
    with pytest.raises(ValueError, match="frontier cannot be complete"):
        limited.model_copy(update={"complete": True})
    assert {edge.provenance_id for edge in limited.edges} == {
        "RECEIVER.1",
        "MICA-CALL-ANNUNCIATION.1",
    }
    assert any(edge.parent_revision_id == "SEND.1" for edge in limited.edges)
    complete = expand_frontier(order, mica, discovery, limit=2)
    assert complete.complete and not complete.pending_function_ids
    assert [c.config_revision_id for c in complete.candidate_sets["F-LAMP"].candidates] == [
        "DC.1",
        "PULSE.1",
    ]


def test_hybrid_broadens_unmapped_demand_without_confirming_its_top_hit(tmp_path):
    from busconfig.retrieval.candidates import discover_candidates

    knowledge = catalog([config(f"R{i:03}", "F-LAMP", "searchlight") for i in range(120)], "F-LAMP")
    order = link(
        interpret(source(tmp_path, "A", [{"Item": "Shelf", "Control description": "searchlight"}]))
    )
    trace = discover_candidates(order, knowledge, policy="hybrid")
    [query] = trace.queries
    assert [step.limit for step in query.search.passes] == [20, 100]
    assert query.search.budget_exhausted and not trace.complete
    assert len(query.hits) == 100
    assert trace.confirmed_function_ids == ()
    assert trace.tentative_function_ids == ("F-LAMP",)
    first_hit = query.hits[0]
    searchlight = next(c for c in query.clauses if c.raw_text == "searchlight")
    assert first_hit.matches[0].clause_id == searchlight.clause_id


def test_frontier_reaches_dependencies_of_tentative_hits_without_resolving_them(tmp_path, mica):
    from busconfig.retrieval.candidates import discover_candidates, expand_frontier

    order = link(
        interpret(
            source(tmp_path, "A", [{"Item": "Shelf", "Control description": "SEND.1"}]),
            catalog=mica.function_ids,
        )
    )
    trace = discover_candidates(order, mica, policy="row", row_limit=1)
    assert trace.raw_revision_ids == ("SEND.1",)
    assert trace.confirmed_function_ids == ()
    frontier = expand_frontier(order, mica, trace, limit=0)
    assert frontier.pending_function_ids == ("F-LAMP",)
    assert not frontier.complete
    assert any(e.parent_revision_id == "SEND.1" for e in frontier.edges)


def test_missing_candidate_attribute_survives_a_known_order_value(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    row = {"Item": "F-CALL", "Control description": "SET emit_delay_ms = 0"}
    order = link(interpret(source(tmp_path, "A", [row]), catalog=mica.function_ids))
    context = build_order_evidence(order, Function(function_id="F-CALL"), mica)
    result = retrieve_candidates(context, mica)
    assert [c.config_revision_id for c in result.candidates] == ["SEND.1", "STORE.1"]
    assert next(f for f in context.facts if f.property == "emit_delay_ms").value == 0
    assert ("STORE.1", "emit_delay_ms", "CANDIDATE_MISSING") in {
        (item.config_revision_id, item.attribute, item.reason) for item in result.open_comparisons
    }


def test_packet_rejects_checks_citing_other_order_sources(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_comparison_packet, build_order_evidence

    row = {"Item": "F-CALL", "Control description": "FUNCTION F-CALL REQUIRED"}
    ctx, other = (
        build_order_evidence(
            link(interpret(source(tmp_path, label, [row]), catalog=mica.function_ids)),
            Function(function_id="F-CALL"),
            mica,
        )
        for label in ("A", "B")
    )
    candidates = retrieve_candidates(ctx, mica)
    with pytest.raises(ValueError, match="different evidence context"):
        build_comparison_packet(other, candidates, [])
    check = CandidateCheck(
        check_id="CHECK-1",
        config_revision_id="SEND.1",
        outcome="UNKNOWN",
        comparator="example-v1",
        requirement_ids=(),
        evidence_ids=(other.source_blocks[0].block_id,),
    )
    assessment = CandidateAssessment(
        config_revision_id="SEND.1",
        checks=(check,),
        evidence_sufficient=False,
        issues=(),
        context_hash=ctx.context_hash,
    )
    with pytest.raises(ValueError, match="evidence outside"):
        build_comparison_packet(ctx, candidates, [assessment])


def test_blocked_knowledge_draft_cannot_supply_released_families(tmp_path, mica):
    from busconfig.domain.order_sources import issue
    from busconfig.domain.serialization import canonical_hash, canonical_json
    from busconfig.retrieval.candidates import discover_candidates

    payload = mica.model_dump(mode="json", exclude={"snapshot_id"})
    payload["contents"]["issues"] = [
        issue("LIBRARY_INVALID", "test", "draft", (), "Review the fictional library.").model_dump(
            mode="json"
        )
    ]
    draft = type(mica).model_validate_json(
        canonical_json({**payload, "snapshot_id": canonical_hash(payload)})
    )
    row = {"Item": "F-CALL", "Control description": "FUNCTION F-CALL REQUIRED"}
    order = link(interpret(source(tmp_path, "A", [row]), catalog=mica.function_ids))
    with pytest.raises(ValueError, match="KNOWLEDGE_PUBLICATION_BLOCKED"):
        discover_candidates(order, draft)
