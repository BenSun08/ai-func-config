"""Exposed selection controls. Neither rank nor a library entry proves applicability."""

import pytest
from test_candidate_validation import reviewed
from test_order_interpretation import interpret, link, source
from test_retrieval import catalog, config

from busconfig.domain.contracts import AttributeSpec, CompletenessPolicy
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.pipeline import run_pipeline
from busconfig.retrieval.candidates import (
    CatalogIndex,
    DiscoveryTrace,
    discover_candidates,
    expand_frontier,
)
from busconfig.retrieval.inventory import register


def revision(key, owner, value, description=""):
    return config(key, owner, description).model_copy(
        update={
            "applicability": "always",
            "source_block_ids": ("K-1",),
            "conditions": (AttributeSpec(attribute_code="pattern"),),
            "attributes": {"configuration/pattern": reviewed(value)},
        }
    )


def linked(tmp_path, knowledge, *rows, scopes=None):
    return link(
        interpret(
            source(tmp_path, "LOG", list(rows), scopes=scopes), catalog=knowledge.function_ids
        )
    )


LAMP = {
    "Item": "F-LAMP",
    "Component ID": "PANEL-1",
    "Control description": "FUNCTION F-LAMP REQUIRED\nSET pattern = wave",
}


def test_last_rank_and_unrequested_singleton(tmp_path):
    knowledge = catalog(
        [
            revision("A", "F-LAMP", "amber", "PANEL-1 wave"),
            revision("B", "F-LAMP", "violet", "PANEL-1 wave"),
            revision("Z", "F-LAMP", "wave"),
            revision("SOLO", "F-OTHER", "chime"),
        ],
        "F-LAMP",
        "F-OTHER",
    )
    order = linked(tmp_path, knowledge, LAMP)
    # The old exact and lexical arms remain executable on the very same snapshots.
    for policy in ("function", "row", "catalog-v1"):
        draft = run_pipeline(order, knowledge, policy=policy, row_limit=1)
        assert draft.plan.selections == {"F-LAMP": "Z"}
        assert draft.plan.search.searched_revision_ids == ("A", "B", "Z")
        assert draft.preparation.completeness.complete
        assert not draft.validation.approval_eligible  # legacy unresolved applicability
        if policy != "function":
            assert draft.discovery.raw_revision_ids == ("A",)
    ranked = discover_candidates(order, knowledge, policy="catalog-v1")
    assert [hit.config_revision_id for hit in ranked.queries[0].hits] == ["A", "B", "Z"]
    assert ranked.families["F-LAMP"].revision_ids == ("A", "B", "Z")
    assert ranked.families["F-LAMP"].required_fields == ("pattern",)
    assert ranked.families["F-LAMP"].varying_fields == ("pattern",)
    assert ranked.families["F-OTHER"].revision_ids == ("SOLO",)
    assert ranked.families["F-OTHER"].varying_fields == ()
    assert ranked.families["F-OTHER"].reach == "NO_CLUE"
    assert not draft.discovery.complete  # raw shortlist was truncated
    assert draft.discovery.expanded_revision_ids == ("A", "B", "Z")
    assert DiscoveryTrace.model_validate_json(ranked.model_dump_json()) == ranked


def test_unmatched_clauses_have_distinct_pinned_dispositions(tmp_path):
    knowledge = catalog(
        [
            revision("X", "F-TONE", "cyan", "专用提示灯"),
            revision("Y", "F-TONE", "pink"),
            revision("OLD", "F-ARCHIVE", "lime", "仅供历史"),
        ],
        "F-TONE",
        "F-ARCHIVE",
    )
    order = linked(
        tmp_path,
        knowledge,
        {
            "Item": "Panel",
            "Control description": "禁止点亮提示灯\nFUNCTION F-OUTSIDE REQUIRED\n陌生说明",
            "Former": "仅供历史",
        },
        scopes={
            "CURRENT_ORDER": ("Item", "Control description"),
            "HISTORICAL_REFERENCE": ("Former",),
        },
    )
    draft = run_pipeline(order, knowledge, policy="catalog-v1", row_limit=1)
    trace = draft.discovery
    assert not draft.plan.selections and not draft.validation.approval_eligible
    assert trace.raw_revision_ids == ("X",)
    assert trace.expanded_revision_ids == ("X", "Y")
    assert draft.plan.search.searched_revision_ids == ("X", "Y")
    assert not trace.confirmed_function_ids and trace.tentative_function_ids == ("F-TONE",)
    assert trace.families["F-TONE"].reach == "LEXICAL"
    assert trace.families["F-ARCHIVE"].reach == "NO_CLUE"
    clauses = {c.clause_id: c for c in order.clauses}
    gaps = {clauses[g.clause_id].raw_text: g for g in trace.unmatched}
    assert sorted(g.clause_id for g in gaps.values()) == list(trace.residual_clause_ids)
    assert all(g.source_span == clauses[g.clause_id].source_span for g in gaps.values())
    assert gaps["禁止点亮提示灯"].outcome == "UNRESOLVED_MAPPING"
    assert gaps["禁止点亮提示灯"].function_ids == ("F-TONE",)
    assert gaps["FUNCTION F-OUTSIDE REQUIRED"].code == "CATALOG_UNKNOWN_REQUIREMENT"
    assert gaps["FUNCTION F-OUTSIDE REQUIRED"].outcome == "NO_MATCH_FOUND"
    assert gaps["陌生说明"].outcome == "NO_MATCH_FOUND"
    assert not any(a.resolution == "LIBRARY_GAP_CONFIRMED" for a in draft.plan.assessments)
    changed = trace.model_copy(update={"unmatched": trace.unmatched[:-1]})
    with pytest.raises(ValueError, match="replay"):
        expand_frontier(order, knowledge, changed)


def test_truncating_display_hits_preserves_all_reachable_families(tmp_path):
    knowledge = catalog(
        [revision(f"R{i:03}", "F-A", "blue", "chime") for i in range(112)]
        + [revision("Z", "F-B", "grey", "chime"), revision("Z2", "F-B", "green")],
        "F-A",
        "F-B",
    )
    order = linked(tmp_path, knowledge, {"Item": "Shelf", "Control description": "chime"})
    control = discover_candidates(order, knowledge, policy="hybrid", row_limit=1)
    assert control.tentative_function_ids == ("F-A",)
    assert len(control.expanded_revision_ids) == 100
    trace = discover_candidates(order, knowledge, policy="catalog-v1", row_limit=1)
    assert trace.raw_revision_ids == ("R000",)
    assert trace.tentative_function_ids == ("F-A", "F-B")
    assert len(trace.expanded_revision_ids) == 114
    assert trace.unmatched[0].function_ids == ("F-A", "F-B")
    limited = run_pipeline(order, knowledge, policy="catalog-v1", preparation_limit=1)
    assert limited.preparation.pending_function_ids == ("F-B",)
    assert not limited.preparation.completeness.complete
    assert not limited.plan.selections and not limited.validation.approval_eligible
    assert not limited.plan.search.complete
    assert "PREPARATION_LIMIT_REACHED" in {i.code for i in limited.validation.issues}
    full = expand_frontier(order, knowledge, trace)
    assert full.complete and full.discovery_hash == canonical_hash(trace)
    assert len(full.candidate_sets["F-A"].candidates) == 112
    assert len(full.candidate_sets["F-B"].candidates) == 2


def test_signed_exclusion_never_seeds_a_partial_dependency_frontier(tmp_path):
    knowledge = catalog([revision("A", "F-LAMP", "wave"), revision("B", "F-LAMP", "sun")], "F-LAMP")
    parsed = source(
        tmp_path,
        "TRIM",
        [{"Component": "F-LAMP", "Fitted": False, "Signed by": "trim desk"}],
        role="trim",
    )
    policy = CompletenessPolicy(
        policy_id="FIT.1",
        layout_profile="test-trim",
        subject="F-LAMP",
        function_id="F-LAMP",
        signer="trim desk",
        reviewer="review desk",
        source_ref="SYNTH-FIT",
    )
    order = link(interpret(parsed), completeness_policies=(policy,))
    for limit in (1, 2):
        trace = discover_candidates(order, knowledge, policy="catalog-v1", row_limit=limit)
        assert trace.families["F-LAMP"].reach == "EXCLUDED"
        assert len(trace.raw_revision_ids) == limit
        assert not trace.expanded_revision_ids and not trace.tentative_function_ids
        frontier = expand_frontier(order, knowledge, trace)
        assert not frontier.tentative_revision_ids and not frontier.candidate_sets


def test_common_chinese_text_cannot_multiply_into_megabytes_of_examples(tmp_path):
    text = "".join(chr(0x4E00 + i) for i in range(2000))
    knowledge = catalog([revision(f"R{i:02}", "F-LAMP", "wave", text) for i in range(20)], "F-LAMP")
    order = linked(tmp_path, knowledge, {"Item": "Shelf", "Control description": text})
    trace = discover_candidates(order, knowledge, policy="catalog-v1")
    [query] = trace.queries
    assert len(trace.expanded_revision_ids) == len(query.hits) == 20
    assert len(canonical_json(trace)) < 128 * 1024
    assert all(hit.matches_truncated and 0 < len(hit.matches) <= 4 for hit in query.hits)
    assert any(c.raw_text == text for c in query.clauses)
    assert trace.unmatched[0].function_ids == ("F-LAMP",)


def test_distinctive_unassigned_value_recovers_its_family_without_sharing_device_facts(tmp_path):
    knowledge = catalog(
        [
            revision("A", "F-STROBE", "B997"),
            revision("B", "F-STROBE", "wave"),
            revision("C", "F-OTHER", "wave"),
            revision("D", "F-LAMP", "blue"),
        ],
        "F-STROBE",
        "F-OTHER",
        "F-LAMP",
    )
    order = linked(
        tmp_path,
        knowledge,
        {
            "Item": "Shelf",
            "Control description": "请安装 Ｂ９９７\n备注 pattern wave\n请安装 B9970",
        },
    )
    trace = discover_candidates(order, knowledge, policy="catalog-v1")
    assert trace.raw_revision_ids == ("A",)
    assert trace.expanded_revision_ids == ("A", "B")
    assert trace.families["F-STROBE"].reach == "LEXICAL"
    assert trace.families["F-OTHER"].reach == "NO_CLUE"
    assert [d.function_ids for d in trace.unmatched if d.function_ids] == [("F-STROBE",)]
    assert any(
        match.token == "b997" and match.candidate_field == "configuration/pattern"
        for match in trace.queries[0].hits[0].matches
    )
    bound = linked(
        tmp_path,
        knowledge,
        LAMP | {"Control description": "FUNCTION F-LAMP REQUIRED\nSET pattern = B997"},
    )
    assert discover_candidates(bound, knowledge, policy="catalog-v1").expanded_revision_ids == (
        "D",
    )


def test_distinctive_values_keep_leading_and_repeated_identifier_separators():
    names = ("B997", "_B997", "B997__TAIL", "B997--TAIL", "B997_")
    families = tuple(f"F-N{i}" for i in range(len(names)))
    knowledge = catalog(
        [revision(f"R{i}", families[i], name) for i, name in enumerate(names)], *families
    )
    index = CatalogIndex(knowledge, policy="catalog-v1")
    for i, name in enumerate(names):
        assert [r for r, _ in index.rank(f"请安装 {name}", ())] == [f"R{i}"]


@pytest.mark.parametrize(("key", "hits"), [("pattern", ("A",)), ("pigment", ())])
def test_unassigned_property_lead_preserves_the_field(tmp_path, key, hits):
    knowledge = catalog([revision("A", "F-STROBE", "sprig")], "F-STROBE")
    order = linked(
        tmp_path, knowledge, {"Item": "Shelf", "Control description": f"SET {key} = sprig"}
    )
    trace = discover_candidates(order, knowledge, policy="catalog-v1")
    assert trace.raw_revision_ids == hits
    assert not trace.confirmed_function_ids


def test_a_field_name_is_not_the_value_of_an_unassigned_property(tmp_path):
    knowledge = catalog([revision("A", "F-STROBE", "pattern")], "F-STROBE")
    order = linked(
        tmp_path, knowledge, {"Item": "Shelf", "Control description": "SET pattern = violet"}
    )
    trace = discover_candidates(order, knowledge, policy="catalog-v1")
    assert not trace.raw_revision_ids and not trace.expanded_revision_ids
    assert not any(d.function_ids for d in trace.unmatched)


@pytest.mark.parametrize("lead", ["SET pattern = sprig", "请安装 sprig"])
def test_only_the_matching_clause_can_supply_an_example(tmp_path, lead):
    knowledge = catalog(
        [revision("A", "F-STROBE", "sprig"), revision("B", "F-AIR", "blue", "sprig")],
        "F-STROBE",
        "F-AIR",
    )
    text = "\n".join([f"SET {k} = sprig" for k in ("tone", "paint", "color", "border")] + [lead])
    order = linked(tmp_path, knowledge, {"Item": "Shelf", "Control description": text})
    trace = discover_candidates(order, knowledge, policy="catalog-v1")
    assert trace.raw_revision_ids == (("A",) if lead.startswith("SET") else ("A", "B"))
    [query] = trace.queries
    for hit in query.hits:
        assert not hit.matches_truncated
        [match] = hit.matches
        assert match.token == "sprig"
        assert next(c.raw_text for c in query.clauses if c.clause_id == match.clause_id) == lead


@pytest.mark.parametrize(
    ("spec", "a", "b", "different"),
    [
        (dict(value_type="DECIMAL", unit="s"), 1, 1.0, False),
        (
            dict(value_type="SET", comparison_operator="SET_EQUALS"),
            ("blue", "pink"),
            ("pink", "blue"),
            False,
        ),
        (
            dict(value_type="ORDERED_SEQUENCE", comparison_operator="SEQUENCE_EQUALS"),
            ("blue", "pink"),
            ("pink", "blue"),
            True,
        ),
        (dict(value_type="BOOLEAN"), False, 0, True),
    ],
)
def test_inventory_observes_typed_comparison_semantics(spec, a, b, different):
    conditions = (AttributeSpec(attribute_code="pattern", **spec),)
    knowledge = catalog(
        [
            revision(key, "F-LAMP", value).model_copy(update={"conditions": conditions})
            for key, value in (("A", a), ("B", b))
        ],
        "F-LAMP",
    )
    varying = register(CatalogIndex(knowledge))["F-LAMP"].varying_fields
    assert varying == (("pattern",) if different else ())
