import pytest
from test_order_interpretation import interpret, link, source

from busconfig.domain.contracts import ValueState
from busconfig.domain.serialization import canonical_json


def test_same_pin_on_different_controllers_is_not_merged(tmp_path):
    parsed = source(
        tmp_path,
        "PINS",
        [
            {"Device": "Lamp", "Current connection": "CTRL-A/K2.7"},
            {"Device": "Lamp", "Current connection": "CTRL-B/K2.7"},
        ],
        role="pins",
    )
    result = link(interpret(parsed))
    [record] = result.links
    assert record.disposition == "REJECTED"
    assert len(record.evidence_ids) == 4
    assert len({f.subject_id for f in result.facts if f.property == "Current connection"}) == 2


def test_front_rear_ambiguity_requires_review(tmp_path):
    parsed = source(
        tmp_path,
        "PINS",
        [
            {"Device": "Lamp", "Location": "front", "Current connection": "CTRL-A/K2.7"},
            {"Device": "Lamp", "Location": "rear", "Current connection": "CTRL-B/K2.7"},
        ],
        role="pins",
    )
    logic = source(
        tmp_path,
        "LOG",
        [
            {"Item": "Lamp", "Control description": "FUNCTION F-LAMP REQUIRED"},
        ],
    )
    result = link(interpret(parsed, logic))
    alternatives = [record for record in result.links if record.disposition == "UNCERTAIN"]
    assert len(alternatives) == 2 and all(len(r.evidence_ids) >= 2 for r in alternatives)
    assert any(i.code == "AMBIGUOUS_JOIN" and i.severity == "BLOCKING" for i in result.issues)


def test_current_sources_conflict_without_silent_precedence(tmp_path):
    left = source(
        tmp_path,
        "A",
        [
            {
                "Device": "Lamp",
                "Component ID": "LAMP-1",
                "Current connection": "CTRL-A/K2.7",
            }
        ],
        role="pins",
    )
    right = source(
        tmp_path,
        "B",
        [
            {
                "Device": "Lamp",
                "Component ID": "LAMP-1",
                "Current connection": "CTRL-B/K2.7",
            }
        ],
        role="pins",
    )
    result = link(interpret(left, right))
    assert result.links[0].disposition == "ACCEPTED"
    [fact] = [f for f in result.facts if f.property == "Current connection"]
    assert fact.value_state == ValueState.CONFLICT
    assert fact.value is None and len(fact.assertion_ids) == 2
    assert any(i.code == "SOURCE_CONFLICT" and i.severity == "BLOCKING" for i in result.issues)
    assert canonical_json(result) == canonical_json(link(interpret(right, left)))


def test_conflict_cannot_lose_its_blocker_when_copied(tmp_path):
    parsed = source(
        tmp_path,
        "PINS",
        [
            {"Device": "Lamp", "Component ID": "LAMP-1", "Current connection": "CTRL-A/K2.7"},
            {"Device": "Lamp", "Component ID": "LAMP-1", "Current connection": "CTRL-B/K2.7"},
        ],
        role="pins",
    )
    result = link(interpret(parsed))
    with pytest.raises(ValueError, match="conflicting fact requires a blocking issue"):
        result.model_copy(update={"issues": (), "unresolved_items": (), "clarifications": ()})


def test_historical_pin_cannot_establish_current_binding(tmp_path):
    parsed = source(
        tmp_path,
        "PINS",
        [
            {
                "Device": "Lamp",
                "Current connection": "CTRL-A/K2.7",
                "Prior order connection": "CTRL-B/K2.7",
                "Planned use": "future",
            },
            {"Device": "Other", "Current connection": "CTRL-B/K2.7"},
        ],
        role="pins",
        scopes={
            "CURRENT_ORDER": ("Device", "Current connection"),
            "HISTORICAL_REFERENCE": ("Prior order connection",),
            "PLANNED_USE": ("Planned use",),
        },
    )
    result = link(interpret(parsed))
    assert not any(r.disposition == "ACCEPTED" for r in result.links)
    assert {a.statement_scope for a in result.assertions} == {
        "CURRENT_ORDER",
        "HISTORICAL_REFERENCE",
        "PLANNED_USE",
    }
    assert all(f.property not in {"Prior order connection", "Planned use"} for f in result.facts)


def test_reviewed_alias_needs_exact_profile_and_location(tmp_path):
    from busconfig.domain.contracts import ReviewedAlias

    pins = source(
        tmp_path,
        "PINS",
        [
            {"Device": "Lamp", "Location": "front", "Component ID": "LAMP-1"},
            {"Device": "Lamp", "Location": "rear", "Component ID": "LAMP-2"},
        ],
        role="pins",
    )
    logic = source(
        tmp_path,
        "LOG",
        [
            {"Item": "Key", "Location": "front", "Control description": "SET lens = lilac"},
            {"Item": "Key", "Location": "rear", "Control description": "SET lens = amber"},
        ],
    )
    alias = ReviewedAlias(
        label="Key",
        layout_profile="test-logic",
        location="front",
        entity_id="LAMP-1",
        function_id="F-LAMP",
        reviewer="review desk",
        source_ref="SYNTH-ALIAS",
    )
    result = link(interpret(pins, logic), aliases=(alias,))
    [accepted] = [r for r in result.links if r.disposition == "ACCEPTED"]
    assert accepted.method == "REVIEWED_ALIAS"
    assert len(accepted.evidence_ids) >= 4
    assert sum(instance.function_id == "F-LAMP" for instance in result.instances) == 1


def test_structural_endpoint_and_network_signal_matches_require_full_scope(tmp_path):
    rows = [
        {"Device": "Lamp", "Current connection": "CTRL-A/K2.7@R1"},
        {"Device": "Lamp", "Current connection": "CTRL-A/K2.7@R1"},
        {
            "Device": "Key",
            "Network ID": "NET-A",
            "Frame ID": "3",
            "Frame format": "standard",
            "Signal ID": "KEY",
        },
        {
            "Device": "Key",
            "Network ID": "NET-A",
            "Frame ID": "3",
            "Frame format": "standard",
            "Signal ID": "KEY",
        },
        {
            "Device": "Key",
            "Network ID": "NET-B",
            "Frame ID": "3",
            "Frame format": "standard",
            "Signal ID": "KEY",
        },
    ]
    parsed = source(
        tmp_path,
        "PINS",
        rows,
        role="pins",
        scopes={
            "CURRENT_ORDER": (
                "Device",
                "Current connection",
                "Network ID",
                "Frame ID",
                "Frame format",
                "Signal ID",
            )
        },
    )
    result = link(interpret(parsed))
    assert {r.method for r in result.links if r.disposition == "ACCEPTED"} == {
        "SCOPED_ENDPOINT",
        "SCOPED_SIGNAL",
    }
    assert sum(r.method == "DISTINCT_SIGNAL_SCOPE" for r in result.links) == 2


def test_conflicting_control_actions_on_the_same_entity_preserve_both_clauses(tmp_path):
    rows = [
        {
            "Item": "F-LAMP",
            "Component ID": "LAMP-01",
            "Control description": "WHEN ALL(A = TRUE, B = FALSE) THEN SET OUT = 0",
        },
        {
            "Item": "F-LAMP",
            "Component ID": "LAMP-01",
            "Control description": "WHEN ALL(B = FALSE, A = TRUE) THEN SET OUT = FALSE",
        },
    ]
    result = link(interpret(source(tmp_path, "LOG", rows), signal_ids=("A", "B", "OUT")))
    assert len(result.requirements) == 2
    [conflict] = [i for i in result.issues if i.code == "SOURCE_CONFLICT"]
    assert len(conflict.evidence_ids) == 4
    assert len(result.root_demands) == 1


def test_different_labels_for_reviewed_same_entity_do_not_conflict(tmp_path):
    from busconfig.domain.contracts import ReviewedAlias

    rows = [
        {"Device": "Lamp", "Component ID": "LAMP-1", "Location": "front"},
        {"Device": "Marker", "Component ID": None, "Location": "front"},
    ]
    alias = ReviewedAlias(
        layout_profile="test-pins",
        label="Marker",
        location="front",
        entity_id="LAMP-1",
        function_id="F-LAMP",
        reviewer="review desk",
        source_ref="SYNTH-ALIAS",
    )
    result = link(interpret(source(tmp_path, "PINS", rows, role="pins")), aliases=(alias,))
    assert result.links[0].disposition == "ACCEPTED"
    assert not result.issues
    assert {a.value for a in result.assertions if a.property == "Device"} == {"Lamp", "Marker"}


def test_ambiguity_between_canonical_groups_remains_blocking(tmp_path):
    rows = [
        {"Component ID": "A", "Device": "Lamp", "Location": loc}
        for loc in ("front", "front", "rear", "rear")
    ]
    result = link(interpret(source(tmp_path, "PINS", rows, role="pins")))
    uncertain = {r.link_id for r in result.links if r.disposition == "UNCERTAIN"}
    assert len(uncertain) == 4
    issues = [i for i in result.issues if i.code == "AMBIGUOUS_JOIN"]
    assert {i.resolution_target for i in issues} == {i.instance_id for i in result.instances}
    assert uncertain <= {ref for i in issues for ref in i.evidence_ids}
    assert {i.issue_id for i in issues} <= {q.issue_id for q in result.clarifications}


def test_alias_only_match_records_reviewed_method(tmp_path):
    from busconfig.domain.contracts import ReviewedAlias

    labels = ("Lamp", "Marker")
    aliases = tuple(
        ReviewedAlias(
            layout_profile="test-pins",
            label=label,
            location="front",
            entity_id="L1",
            function_id="F-LAMP",
            reviewer="desk",
            source_ref="REF-" + label,
        )
        for label in labels
    )
    rows = [{"Device": label, "Location": "front"} for label in labels]
    result = link(interpret(source(tmp_path, "PINS", rows, role="pins")), aliases=aliases)
    [record] = result.links
    assert record.disposition == "ACCEPTED"
    assert record.method == "REVIEWED_ALIAS"
    assert {"REF-Lamp", "REF-Marker"} <= set(record.evidence_ids)
