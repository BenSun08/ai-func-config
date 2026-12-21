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


@pytest.mark.parametrize("policy", ["function", "row", "hybrid"])
def test_catalog_mismatch_cannot_drop_required_demand(tmp_path, mica, policy):
    from busconfig.retrieval.candidates import discover_candidates

    row = {"Item": "F-OTHER", "Control description": "FUNCTION F-OTHER REQUIRED"}
    order = link(interpret(source(tmp_path, "DIFFERENT", [row]), catalog=("F-OTHER",)))
    with pytest.raises(ValueError, match="catalog"):
        discover_candidates(order, mica, policy=policy)


def test_frontier_replays_public_trace_against_pinned_inputs(tmp_path, mica):
    from busconfig.retrieval.candidates import DiscoveryTrace, discover_candidates, expand_frontier

    row = {"Item": "F-CALL", "Control description": "FUNCTION F-CALL REQUIRED"}
    order = link(interpret(source(tmp_path, "TRACE", [row]), catalog=mica.function_ids))
    trace = discover_candidates(order, mica, policy="row")
    replay = DiscoveryTrace.model_validate_json(trace.model_dump_json())
    assert set(expand_frontier(order, mica, replay).candidate_sets) == {"F-CALL", "F-LAMP"}
    for change in (
        {"confirmed_function_ids": ()},
        {"queries": ()},
        {"raw_revision_ids": ("FOREIGN",)},
        {"scores": {"SEND.1": 81}},
    ):
        with pytest.raises(ValueError, match="trace"):
            expand_frontier(order, mica, replay.model_copy(update=change))


def test_questions_and_open_comparisons_cover_each_instance(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    rows = [
        {
            "Item": "F-BEACON",
            "Component ID": "B1",
            "Control description": (
                "FUNCTION F-BEACON REQUIRED\nSET mechanism = latching\nSET resets_on_clear = TRUE"
            ),
        },
        {
            "Item": "F-BEACON",
            "Component ID": "B2",
            "Control description": "FUNCTION F-BEACON REQUIRED",
        },
    ]
    order = link(interpret(source(tmp_path, "SEPARATE", rows), catalog=mica.function_ids))
    context = build_order_evidence(order, Function(function_id="F-BEACON"), mica)
    b2 = next(f.subject_id for f in context.facts if f.value == "B2")
    assert any(b2 in q and "mechanism" in q for q in context.unanswered_questions)
    result = retrieve_candidates(context, mica)
    assert {
        (item.instance_id, item.attribute, item.reason)
        for item in result.open_comparisons
        if item.config_revision_id == "SHADE.1"
    } == {(b2, "mechanism", "ORDER_MISSING"), (b2, "resets_on_clear", "ORDER_MISSING")}


def test_parent_behavior_in_packet_and_lexical_index(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import discover_candidates, retrieve_candidates
    from busconfig.retrieval.evidence import build_comparison_packet, build_order_evidence

    rows = [{"Item": "Marble", "Control description": "retrigger"}]
    order = link(interpret(source(tmp_path, "PARENT", rows), catalog=mica.function_ids))
    trace = discover_candidates(order, mica, policy="row")
    assert set(trace.raw_revision_ids) == {"SEND.1", "STORE.1"}
    ctx = build_order_evidence(order, Function(function_id="F-CALL"), mica)
    packet = build_comparison_packet(ctx, retrieve_candidates(ctx, mica), [])
    for unit in packet.candidates.sources:
        [parent] = unit.function_preamble
        assert "Holding the button does not retrigger it" in parent.raw_text
        assert parent in mica.contents.library.source_blocks
        assert parent.effective_status == "CURRENT"
    assert len(packet.candidates.sources) == 2


def test_different_explicit_demands_share_text_but_not_obligations(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.evidence import build_order_evidence

    raw = "FUNCTION F-CALL REQUIRED\nFUNCTION F-BEACON REQUIRED"
    row = {"Item": "Marble", "Control description": raw}
    order = link(interpret(source(tmp_path, "SHARED", [row]), catalog=mica.function_ids))
    for owner in ("F-CALL", "F-BEACON"):
        ctx = build_order_evidence(order, Function(function_id=owner), mica)
        assert [r.action for r in ctx.requirements] == [f"Require {owner}"]
        assert raw in {b.raw_text for b in ctx.source_blocks}
        assert {
            e.clause.function_id
            for e in ctx.excerpts
            if e.clause.kind == "DEMAND" and e.role == "SUPPORT"
        } == {owner}


def test_resolved_shortlist_limit_does_not_truncate_prepared_family(tmp_path, mica):
    from busconfig.retrieval.candidates import discover_candidates, expand_frontier

    row = {"Item": "F-CALL", "Control description": "FUNCTION F-CALL REQUIRED"}
    order = link(interpret(source(tmp_path, "LIMIT", [row]), catalog=mica.function_ids))
    trace = discover_candidates(order, mica, policy="row", row_limit=1)
    assert not trace.complete
    frontier = expand_frontier(order, mica, trace)
    assert frontier.complete and not frontier.budget_exhausted
    assert set(frontier.candidate_sets) == {"F-CALL", "F-LAMP"}
    other = link(
        interpret(
            source(tmp_path, "UNMAPPED", [{"Item": "Blue", "Control description": "Call"}]),
            catalog=mica.function_ids,
        )
    )
    result = expand_frontier(
        other, mica, discover_candidates(other, mica, policy="row", row_limit=1)
    )
    assert not result.complete and result.budget_exhausted


def test_unresolved_copies_do_not_gain_score_from_historical_columns(tmp_path, mica):
    from busconfig.retrieval.candidates import discover_candidates

    rows = [
        source(
            tmp_path,
            label,
            [
                {
                    "Item": "F-BEACON",
                    "Control description": "SET resets_on_clear = TRUE",
                    "Old": label,
                }
            ],
            scopes={
                "CURRENT_ORDER": ("Item", "Control description"),
                "HISTORICAL_REFERENCE": ("Old",),
            },
        )
        for label in ("oldA", "oldB")
    ]
    order = link(interpret(*rows, catalog=mica.function_ids))
    assert any(i.code == "AMBIGUOUS_JOIN" for i in order.issues)
    trace = discover_candidates(order, mica, policy="row")
    assert trace.scores["SHADE.1"] == trace.scores["GLINT.1"] == 0
    assert {
        item.reason for row in trace.queries for hit in row.hits for item in hit.contributions
    } == {"AMBIGUOUS_JOIN"}
    assert len(trace.queries) == 2


def test_known_family_packet_rejects_changed_owners_missing_sources_and_false_status(
    tmp_path, mica
):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_comparison_packet, build_order_evidence

    row = {"Item": "F-CALL", "Control description": "FUNCTION F-CALL REQUIRED"}
    order = link(interpret(source(tmp_path, "SOURCE", [row]), catalog=mica.function_ids))
    ctx = build_order_evidence(order, Function(function_id="F-CALL"), mica)
    result = retrieve_candidates(ctx, mica)
    send, store = result.candidates
    for update in (
        {"candidates": (send.model_copy(update={"function_id": "F-BEACON"}), store)},
        {"sources": ()},
        {"outcome": "NO_MATCH_FOUND"},
    ):
        with pytest.raises(ValueError):
            build_comparison_packet(ctx, result.model_copy(update=update), [])
    missing = result.sources[0].model_copy(update={"function_preamble": ()})
    with pytest.raises(ValueError):
        changed = result.model_copy(update={"sources": (missing, result.sources[1])})
        build_comparison_packet(ctx, changed, [])


def test_demand_conflict_does_not_taint_a_behavior_in_same_native_cell(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.evidence import build_order_evidence

    row = {
        "Item": "F-BEACON",
        "Control description": "FUNCTION F-BEACON REQUIRED\n"
        "FUNCTION F-BEACON ABSENT\nWHEN BUTTON = TRUE THEN SET LAMP = FALSE",
    }
    order = link(
        interpret(
            source(tmp_path, "SAME", [row]),
            catalog=mica.function_ids,
            signal_ids=("BUTTON", "LAMP"),
        )
    )
    ctx = build_order_evidence(order, Function(function_id="F-BEACON"), mica)
    assert {e.role for e in ctx.excerpts if e.clause.kind == "DEMAND"} == {"CONTRARY"}
    assert {e.role for e in ctx.excerpts if e.clause.kind == "BEHAVIOR"} == {"SUPPORT"}


def test_alias_hits_retain_native_scope_and_review_source(tmp_path, mica):
    from busconfig.domain.contracts import Function, ReviewedAlias
    from busconfig.retrieval.candidates import discover_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    row = {"Item": "Znqq", "Location": "ZZ"}
    alias = ReviewedAlias(
        label="Znqq",
        location="ZZ",
        layout_profile="test-logic",
        entity_id="Z",
        function_id="F-BEACON",
        reviewer="Fictional",
        source_ref="ALIAS_1",
    )
    order = link(
        interpret(source(tmp_path, "ALIAS", [row]), catalog=mica.function_ids), aliases=(alias,)
    )
    trace = discover_candidates(order, mica, policy="row")
    [query] = trace.queries
    assert query.hits and all(hit.matches for hit in query.hits)
    assert all(
        {m.clause_id for m in h.matches} == {c.clause_id for c in query.clauses} for h in query.hits
    )
    assert "ALIAS_1" in trace.model_dump_json()
    ctx = build_order_evidence(order, Function(function_id="F-BEACON"), mica)
    assert "ALIAS_1" in ctx.model_dump_json()


def test_function_policy_explores_unknown_function_without_promoting_it(tmp_path, mica):
    from busconfig.retrieval.candidates import discover_candidates, expand_frontier

    rows = [{"Item": "F-X", "Control description": "FUNCTION F-X REQUIRED\nSEND.1"}]
    order = link(interpret(source(tmp_path, "OUTSIDE", rows), catalog=mica.function_ids))
    trace = discover_candidates(order, mica)
    assert trace.tentative_function_ids and "F-CALL" in trace.tentative_function_ids
    assert trace.confirmed_function_ids == () and trace.queries == ()
    assert "SEND.1" in trace.expanded_revision_ids
    assert [step.limit for step in trace.explorations["F-X"].passes] == [20, 100]
    assert "SEND.1" in expand_frontier(order, mica, trace).tentative_revision_ids


def test_link_scope_limit_disables_unsafe_hard_filters(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    rows = [
        {
            "Item": "F-BEACON",
            "Control description": "FUNCTION F-BEACON REQUIRED\nSET resets_on_clear = "
            + ("TRUE" if n else "FALSE"),
        }
        for n in range(129)
    ]
    order = link(interpret(source(tmp_path, "MANY", rows), catalog=mica.function_ids))
    ctx = build_order_evidence(order, Function(function_id="F-BEACON"), mica)
    assert any(i.code == "LINK_SCOPE_LIMIT" for i in ctx.issues)
    candidates = retrieve_candidates(ctx, mica)
    assert not candidates.exclusions
    assert {c.config_revision_id for c in candidates.candidates} == {"GLINT.1", "SHADE.1"}
    assert {
        c.config_revision_id for c in candidates.open_comparisons if c.reason == "LINK_SCOPE_LIMIT"
    } == {"GLINT.1", "SHADE.1"}


def test_partial_document_blockers_reach_affected_context(tmp_path, mica):
    from busconfig.domain.contracts import Function, LayoutProfile
    from busconfig.ingest.xlsx_parser import parse_xlsx
    from busconfig.retrieval.evidence import build_order_evidence

    row = {
        "Item": "F-CALL",
        "Control description": "FUNCTION F-CALL REQUIRED",
        "Unexpected": "Important",
    }
    original = source(tmp_path, "PARTIAL", [row])
    profile = LayoutProfile(
        profile_id="test-logic",
        role="logic",
        sheet="logic",
        preamble_rows=1,
        required_headers={"CURRENT_ORDER": tuple(row)[:2]},
    )
    partial = parse_xlsx(original.document, profile)
    order = link(interpret(partial, catalog=mica.function_ids))
    ctx = build_order_evidence(order, Function(function_id="F-CALL"), mica)
    assert any(i.code == "PARSE_INCOMPLETE" for i in ctx.issues)
    assert set(i.issue_id for i in partial.issues) <= set(ctx.unresolved_items)


def test_row_score_is_scoped_to_the_observed_function(tmp_path, mica):
    from busconfig.retrieval.candidates import discover_candidates

    rows = [{"Item": "F-CALL", "Control description": "SET mechanism = latching"}]
    order = link(interpret(source(tmp_path, "LABEL", rows), catalog=mica.function_ids))
    trace = discover_candidates(order, mica, policy="row")
    assert trace.scores["SHADE.1"] == trace.scores["GLINT.1"] == 0


def test_context_pins_released_family_even_if_candidate_digest_is_replaced(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_comparison_packet, build_order_evidence

    row = {"Item": "F-CALL", "Control description": "FUNCTION F-CALL REQUIRED"}
    order = link(interpret(source(tmp_path, "REPIN", [row]), catalog=mica.function_ids))
    ctx = build_order_evidence(order, Function(function_id="F-CALL"), mica)
    result = retrieve_candidates(ctx, mica)
    altered = result.candidates[0].model_copy(update={"behavior": "Altered behavior"})
    for mutation in ({"sources": ()}, {"candidates": (altered, result.candidates[1])}):
        with pytest.raises(ValueError, match="pinned family"):
            changed = result.model_copy(update={"material_hash": None, **mutation})
            build_comparison_packet(ctx, changed, [])


@pytest.mark.parametrize("label", [{}, {"Item": None}, {"Item": "Key"}])
@pytest.mark.parametrize("reverse", [False, True])
def test_current_fact_needs_a_device_owner_even_beside_a_function(tmp_path, mica, label, reverse):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import discover_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    claim = "FUNCTION F-BEACON REQUIRED"
    fact = "SET resets_on_clear = FALSE"
    rows = [{**label, "Logic": "\n".join([fact, claim] if reverse else [claim, fact])}]
    order = link(interpret(source(tmp_path, "ORPHAN", rows), catalog=mica.function_ids))
    assert order.context.link_policy == "order-link-v11"
    assert all(not instance.function_id for instance in order.instances)
    [orphan] = [r for r in order.residual_demands if r.code == "UNMAPPED_REQUIREMENT"]
    ctx = build_order_evidence(order, Function(function_id="F-BEACON"), mica)
    excerpts = {e.clause.raw_text: e for e in ctx.excerpts}
    assert excerpts[claim].role == "SUPPORT"
    assert excerpts[fact].role == "UNRESOLVED"
    [question] = [q for q in ctx.issues if q.resolution_target == orphan.clause_id]
    assert set(excerpts[fact].clause.assertion_ids) <= set(question.evidence_ids)
    assert excerpts[fact].clause.source_span.block_id in question.evidence_ids
    for policy in ("row", "hybrid"):
        trace = discover_candidates(order, mica, policy=policy)
        assert "F-BEACON" in trace.confirmed_function_ids
        [query] = trace.queries
        assert query.resolved_owner is None
        assert not any(m.candidate_field == "exact_owner" for h in query.hits for m in h.matches)
        assert {trace.scores[k] for k in ("GLINT.1", "SHADE.1")} == {0}
        assert {(c.sign, c.reason) for h in query.hits for c in h.contributions} == {
            (0, "OUT_OF_SCOPE")
        }
    [query] = discover_candidates(order, mica, policy="hybrid", row_limit=1).queries
    assert query.trigger == "RESIDUAL_DEMAND"
    assert [s.limit for s in query.search.passes] == [1, 100]


@pytest.mark.parametrize("reverse", [False, True])
def test_unassigned_property_cannot_offset_an_independent_device_score(tmp_path, mica, reverse):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import discover_candidates, score_row_hits
    from busconfig.retrieval.evidence import build_order_evidence

    a = source(tmp_path, "CURRENT", [{"Item": "F-BEACON", "Logic": "SET resets_on_clear = TRUE"}])
    b = source(
        tmp_path,
        "UNASSIGNED",
        [{"Logic": "FUNCTION F-BEACON REQUIRED\nSET resets_on_clear = FALSE"}],
    )
    order = link(interpret(*([b, a] if reverse else [a, b]), catalog=mica.function_ids))
    ctx = build_order_evidence(order, Function(function_id="F-BEACON"), mica)
    assert {e.clause.raw_text: e.role for e in ctx.excerpts if e.clause.projects_values} == {
        "SET resets_on_clear = TRUE": "SUPPORT",
        "SET resets_on_clear = FALSE": "UNRESOLVED",
    }
    trace = discover_candidates(order, mica, policy="row")
    assert trace.scores["GLINT.1"] == -1 and trace.scores["SHADE.1"] == 1
    assert trace.scores == score_row_hits(trace.queries[::-1])


@pytest.mark.parametrize("name", ["F-CALL", "F-WATER"])
def test_other_device_fact_is_not_evidence_for_the_declared_function(tmp_path, mica, name):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.evidence import build_order_evidence

    row = {"Item": name, "Logic": "FUNCTION F-BEACON REQUIRED\nSET resets_on_clear = FALSE"}
    order = link(interpret(source(tmp_path, "COMPETING", [row]), catalog=mica.function_ids))
    ctx = build_order_evidence(order, Function(function_id="F-BEACON"), mica)
    [fact] = [e for e in ctx.excerpts if e.clause.projects_values]
    assert fact.role == "UNRESOLVED"
    if name in mica.function_ids:
        own = build_order_evidence(order, Function(function_id=name), mica)
        [local] = [e for e in own.excerpts if e.clause.projects_values]
        assert local.role == "SUPPORT"


@pytest.mark.parametrize("policy", ["function", "row", "hybrid"])
def test_unowned_current_property_stays_open_in_saved_draft(tmp_path, mica, policy):
    from busconfig.domain.contracts import AssessmentPreparation
    from busconfig.orders.replay import NativeEvidence
    from busconfig.pipeline import run_pipeline, write_draft

    row = {"Logic": "FUNCTION F-BEACON REQUIRED\nSET resets_on_clear = FALSE"}
    order = link(interpret(source(tmp_path, "ORPHAN", [row]), catalog=mica.function_ids))
    draft = run_pipeline(order, mica, policy=policy)
    draft.check_binding()
    folder = tmp_path / "draft"
    write_draft(draft, folder)
    preparation = AssessmentPreparation.model_validate_json(
        (folder / "preparation.json").read_bytes()
    )
    packet = preparation.packets["F-BEACON"]
    ctx = packet.context
    native = NativeEvidence(ctx)
    [requirement] = ctx.requirements
    assert native.intact and native.verified(requirement)
    [fact] = [f for f in ctx.facts if f.property == "resets_on_clear"]
    assert not any(native.supports_fact(ref, fact) for ref in fact.assertion_ids)
    checks = [
        check
        for a in packet.assessments
        for check in a.checks
        if check.operands and check.operands.target.endswith("resets_on_clear")
    ]
    assert {c.config_revision_id for c in checks} == {"GLINT.1", "SHADE.1"}
    assert all(c.outcome == "UNKNOWN" and c.reason == "ORDER_MISSING" for c in checks)
    assert not draft.validation.approval_eligible
    assert {"UNMAPPED_REQUIREMENT", "RESIDUAL_DEMAND"} <= {i.code for i in draft.validation.issues}


def test_out_of_scope_copy_cannot_erase_a_comparable_observation(tmp_path, mica):
    from busconfig.retrieval.candidates import discover_candidates, score_row_hits

    plain = {
        "Item": "F-BEACON",
        "Component ID": "CP-1",
        "Control description": "SET mechanism = latching",
    }
    mixed = dict(plain)
    mixed["Control description"] += "\nFUNCTION F-CALL REQUIRED"
    for position in range(4):
        rows = [mixed] * 4
        rows[position] = plain
        parsed = source(tmp_path, f"SHARED-{position}", rows)
        order = link(interpret(parsed, catalog=mica.function_ids))
        trace = discover_candidates(order, mica, policy="row")
        signs = [
            c.sign
            for q in trace.queries
            for h in q.hits
            if h.config_revision_id == "SHADE.1"
            for c in h.contributions
        ]
        assert sorted(signs) == [0, 0, 0, 1]
        assert trace.scores["SHADE.1"] == 1
        assert trace.scores["GLINT.1"] == -1
        assert trace.scores == score_row_hits(trace.queries[::-1])


@pytest.mark.parametrize("policy", ["function", "row", "hybrid", "evidence"])
def test_legacy_order_needs_reinterpretation_before_retrieval(tmp_path, mica, policy):
    from busconfig.domain.contracts import Function, LinkedOrder
    from busconfig.retrieval.candidates import discover_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    row = {"Item": "F-CALL", "Control description": "FUNCTION F-CALL REQUIRED"}
    current = link(interpret(source(tmp_path, "A", [row]), catalog=mica.function_ids))
    legacy = LinkedOrder(
        **{
            name: getattr(current, name)
            for name in (
                "order_snapshot_id",
                "facts",
                "instances",
                "requirements",
                "issues",
                "unresolved_items",
                "links",
            )
        }
    )
    assert legacy.requirements
    with pytest.raises(ValueError, match="context and registry"):
        if policy == "evidence":
            build_order_evidence(legacy, Function(function_id="F-CALL"), mica)
        else:
            discover_candidates(legacy, mica, policy=policy)


def test_direct_order_projection_rejects_catalog_mismatch(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.evidence import build_order_evidence

    row = {"Item": "F-BEACON", "Control description": "FUNCTION F-BEACON REQUIRED"}
    current = link(interpret(source(tmp_path, "A", [row]), catalog=("F-X",)))
    assert current.residual_demands
    with pytest.raises(ValueError, match="catalog"):
        build_order_evidence(current, Function(function_id="F-BEACON"), mica)


def test_direct_retrieval_rejects_changed_family_scope(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    row = {"Item": "F-CALL", "Control description": "FUNCTION F-CALL REQUIRED"}
    order = link(interpret(source(tmp_path, "A", [row]), catalog=mica.function_ids))
    ctx = build_order_evidence(order, Function(function_id="F-CALL"), mica)
    with pytest.raises(ValueError, match="pinned family"):
        retrieve_candidates(ctx.model_copy(update={"function_id": "F-LAMP"}), mica)


def test_modified_derived_value_cannot_hide_a_viable_revision(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    row = {"Item": "F-BEACON", "Control description": "SET resets_on_clear = FALSE"}
    raw = interpret(source(tmp_path, "DERIVED", [row]), catalog=mica.function_ids)
    forged = raw.model_copy(
        update={
            "assertions": tuple(
                a.model_copy(update={"value": True}) if a.property == "resets_on_clear" else a
                for a in raw.assertions
            )
        }
    )
    context = build_order_evidence(link(forged), Function(function_id="F-BEACON"), mica)
    assert not retrieve_candidates(context, mica).exclusions


def test_changed_owner_does_not_justify_hard_exclusion(tmp_path, mica):
    from busconfig.domain.contracts import Function
    from busconfig.retrieval.candidates import retrieve_candidates
    from busconfig.retrieval.evidence import build_order_evidence

    row = {"Item": "F-CALL", "Control description": "SET resets_on_clear = FALSE"}
    base = interpret(source(tmp_path, "OWNER", [row]), catalog=mica.function_ids)
    raw = base.model_copy(
        update={
            "assertions": tuple(
                a.model_copy(update={"origin": "MODEL_PROPOSAL", "value": "F-BEACON"})
                if a.property == "Item"
                else a
                for a in base.assertions
            )
        }
    )
    ctx = build_order_evidence(link(raw), Function(function_id="F-BEACON"), mica)
    assert any(i.code == "SOURCE_REPLAY_MISMATCH" for i in ctx.issues)
    assert not retrieve_candidates(ctx, mica).exclusions
