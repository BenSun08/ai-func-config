"""Custom XLSX profiles follow the same ownership and scope rules as native schedules."""

from datetime import date

import pytest
from test_candidate_validation import reviewed
from test_order_interpretation import interpret, source
from test_retrieval import catalog, config

from busconfig.domain.contracts import AliasRegistry, AttributeSpec, Function, ReviewedAlias
from busconfig.domain.serialization import canonical_json
from busconfig.orders.linker import replay_linked_order, resolve_links
from busconfig.orders.native import review_problem
from busconfig.pipeline import run_pipeline
from busconfig.retrieval.evidence import build_order_evidence

TAG = "F-TAG"
DEMAND = "FUNCTION F-TAG REQUIRED\nSET trim = lilac"
ALIAS = ReviewedAlias(
    label="Key",
    layout_profile="test-logic",
    location=None,
    entity_id="TAG-1",
    function_id=TAG,
    reviewer="design",
    source_ref="SOURCE-KEY",
)


@pytest.mark.parametrize(
    "line,code",
    [
        ("FUNCTION F-TAG REQUIRED", None),
        ("FUNCTION F-TAG ABSENT", None),
        ("FUNCTION F-WATER REQUIRED", "CATALOG_UNKNOWN_REQUIREMENT"),
        ("No registered instruction here", "UNPARSED_REQUIREMENT"),
        ("BASELINE MICA-R0", "BASELINE_MISSING"),
        ("SET sheen = satin", None),
    ],
)
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("label", [{}, {"Item": None}])
def test_unlabelled_fact_retains_a_separate_question_for_a_shared_cell(
    tmp_path, line, code, reverse, label
):
    lines = [line, "SET trim = lilac"]
    if reverse:
        lines.reverse()
    doc = source(tmp_path, "LOG", [{**label, "Logic": "\n".join(lines)}])
    order = _trial(doc)
    _verify(order, blocked=True)
    residuals = order.residual_demands
    assert (
        len({r.clause_id for r in residuals})
        == len(residuals)
        == 1 + int(code in {"UNPARSED_REQUIREMENT", "CATALOG_UNKNOWN_REQUIREMENT"})
    )
    [orphan] = [r for r in residuals if r.code == "UNMAPPED_REQUIREMENT"]
    [target] = [c for c in order.clauses if c.clause_id == orphan.clause_id]
    [question] = [
        i for i in order.issues if i.code == orphan.code and i.resolution_target == target.clause_id
    ]
    if not label:
        assert target.kind == "FACT" and target.raw_text.startswith("SET ")
    assert target.clause_id in question.evidence_ids
    for c in order.clauses:
        if c.raw_text.startswith("SET "):
            assert {c.source_span.block_id, *c.assertion_ids} <= set(question.evidence_ids)
    if code:
        [other] = [c for c in order.clauses if c.raw_text == line]
        assert any(i.code == code and other.clause_id in i.evidence_ids for i in order.issues)


@pytest.mark.parametrize(
    "scope", ["absent", "HISTORICAL_REFERENCE", "PLANNED_USE", "CURRENT_ORDER", "blank", "text"]
)
def test_fitment_identity_citation_requires_native_current_fitted_field(tmp_path, scope):
    from busconfig.domain.contracts import CompletenessPolicy
    from busconfig.retrieval.candidates import discover_candidates

    policy = CompletenessPolicy(
        policy_id="P",
        layout_profile="test-logic",
        subject="Key",
        function_id=TAG,
        signer="trim desk",
        reviewer="reviewer",
        source_ref="POLICY-ONLY",
    )
    row = {"Item": TAG, "Device": "Key", "Logic": DEMAND}
    fields = {"CURRENT_ORDER": tuple(row)}
    if scope in ("HISTORICAL_REFERENCE", "PLANNED_USE"):
        row.update({"Fitted": True, "Signed by": "trim desk"})
        fields[scope] = ("Fitted", "Signed by")
    elif scope in ("CURRENT_ORDER", "blank"):
        row.update({"Fitted": True if scope == "CURRENT_ORDER" else None, "Signed by": "trim desk"})
        fields["CURRENT_ORDER"] = tuple(row)
    elif scope == "text":
        row["Logic"] += "\nSET Fitted = TRUE"
    doc = source(tmp_path, "IDENTITY", [row], scopes=fields)
    order = resolve_links(
        interpret(doc, catalog=(TAG,), rule_scope="mica", rule_as_of=date(2026, 1, 1)),
        AliasRegistry(completeness_policies=(policy,)),
    )
    expected = (policy.source_ref,) if scope in ("CURRENT_ORDER", "blank") else ()
    ctx = build_order_evidence(order, Function(function_id=TAG), _library())
    [query] = discover_candidates(order, _library(), policy="row").queries
    assert ctx.identity_sources == query.identity_sources == expected
    if scope in ("absent", "HISTORICAL_REFERENCE", "PLANNED_USE"):
        prior = _verify(_trial(doc), blocked=False)
        actual = _verify(order, blocked=False)
        assert actual.decision.payload_hash == prior.decision.payload_hash
        assert actual.validation.report_hash == prior.validation.report_hash
        assert policy.source_ref not in actual.validation.evidence_ids


def test_fitment_identity_cannot_borrow_field_from_joined_row(tmp_path):
    from busconfig.domain.contracts import CompletenessPolicy
    from busconfig.retrieval.candidates import discover_candidates

    policy = CompletenessPolicy(
        policy_id="P",
        layout_profile="test-logic",
        subject="Key",
        function_id=TAG,
        signer="trim desk",
        reviewer="reviewer",
        source_ref="POLICY-ONLY",
    )
    device = {"Item": TAG, "Component ID": "TAG-A"}
    one = source(tmp_path, "ONE", [{**device, "Device": "Key", "Logic": DEMAND}])
    two = source(tmp_path, "TWO", [{**device, "Fitted": True, "Signed by": "trim desk"}])
    order = resolve_links(
        interpret(one, two, catalog=(TAG,), rule_scope="mica", rule_as_of=date(2026, 1, 1)),
        AliasRegistry(completeness_policies=(policy,)),
    )
    assert len(order.instances) == 1 and any(link.disposition == "ACCEPTED" for link in order.links)
    queries = discover_candidates(order, _library(), policy="row").queries
    assert len(queries) == 2
    assert not any(q.identity_sources for q in queries)
    ctx = build_order_evidence(order, Function(function_id=TAG), _library())
    assert not ctx.identity_sources


def _signed_absence(tmp_path, field, *, marked=True, alias=False):
    from busconfig.domain.contracts import CompletenessPolicy, LayoutProfile
    from busconfig.ingest.xlsx_parser import parse_xlsx

    label = "Key" if alias else TAG
    data = {"Item": label, "Fitted": False, "Signed by": "trim desk", field: "/"}
    src = source(tmp_path, "TRIM", [data], role="trim").document
    doc = parse_xlsx(
        src,
        LayoutProfile(
            profile_id=src.layout_profile,
            role=src.role,
            sheet="trim",
            preamble_rows=1,
            required_headers={"CURRENT_ORDER": tuple(data)},
            blank_inapplicable_if_false={"CURRENT_ORDER": {field: "Fitted"}} if marked else {},
        ),
    )
    policy = CompletenessPolicy(
        policy_id="P",
        layout_profile=src.layout_profile,
        subject=label,
        function_id=TAG,
        signer="trim desk",
        reviewer="reviewer",
        source_ref="TRIM",
    )
    matching = ALIAS.model_copy(update={"layout_profile": src.layout_profile})
    order = resolve_links(
        interpret(doc, catalog=(TAG,), rule_scope="mica", rule_as_of=date(2026, 1, 1)),
        AliasRegistry(completeness_policies=(policy,), aliases=(matching,) if alias else ()),
    )
    assert replay_linked_order(canonical_json(order), order.registry) == order
    return order


@pytest.mark.parametrize(
    "field", ["Current connection", "Network ID", "Frame format", "Frame ID", "Signal ID"]
)
def test_signed_absence_preserves_explicit_inapplicability(tmp_path, field):
    order = _signed_absence(tmp_path, field)
    [cell] = [a for a in order.assertions if a.property == field]
    assert cell.value_state == "NOT_APPLICABLE" and len(cell.source_block_ids) == 2
    [root] = order.root_demands
    assert root.demand_state == "NOT_REQUIRED" and root.resolution == "EXCLUDED"
    assert not order.issues and not order.residual_demands


@pytest.mark.parametrize(
    "field", ["Location", "Component ID", "Function ID", "Device", "Component"]
)
@pytest.mark.parametrize("marked", [True, False])
@pytest.mark.parametrize("alias", [True, False])
def test_inapplicable_identity_requires_clarification_before_exclusion(
    tmp_path, field, marked, alias
):
    order = _signed_absence(tmp_path, field, marked=marked, alias=alias)
    [cell] = [a for a in order.assertions if a.property == field]
    [root] = order.root_demands
    if not marked:
        assert cell.value_state == "MISSING"
        assert (root.demand_state, root.resolution) == ("NOT_REQUIRED", "EXCLUDED")
        assert not order.issues
        return
    assert cell.value_state == "NOT_APPLICABLE" and len(cell.source_block_ids) == 2
    assert root.demand_state == "UNDETERMINED"
    [issue] = [i for i in order.issues if i.code == "IDENTITY_INCOMPLETE"]
    assert issue.severity == "BLOCKING" and set(cell.source_block_ids) <= set(issue.evidence_ids)
    assert all(i.function_id is None for i in order.instances)
    assert ALIAS.source_ref not in issue.evidence_ids


def _library():
    a = config("A.1", TAG).model_copy(
        update={
            "applicability": "always",
            "source_block_ids": ("K-1",),
            "conditions": (AttributeSpec(attribute_code="trim"),),
            "attributes": {"configuration/trim": reviewed("lilac")},
        }
    )
    return catalog([a], TAG)


def _trial(*docs, aliases=()):
    return resolve_links(
        interpret(*docs, catalog=(TAG,), rule_scope="mica", rule_as_of=date(2026, 1, 1)),
        AliasRegistry(aliases=aliases),
    )


def test_generic_scope_keeps_its_own_reader_and_registry(tmp_path):
    order = _read(tmp_path, [{"Item": "Key", "Logic": DEMAND}], aliases=(ALIAS,))
    assert order.context.link_policy == "order-link-v11"
    assert order.context.language_profile is None and order.registry.aliases == (ALIAS,)
    assert review_problem(order) is None


def _read(tmp_path, rows, *, aliases=()):
    return _trial(source(tmp_path, "LOG", rows), aliases=aliases)


def _verify(order, *, blocked):
    assert replay_linked_order(canonical_json(order), order.registry) == order
    draft = run_pipeline(order, _library())
    assert draft.validation.approval_eligible is (not blocked)
    if not blocked:
        assert dict(draft.decision.payload.selections) == {TAG: "A.1"}
    return draft


@pytest.mark.parametrize(
    "value", [None, "/", False, 0, 1, "   ", "UNKNOWN", "未知", "rear", "front"]
)
def test_location_free_alias_never_consumes_a_supplied_location(tmp_path, value):
    named = ALIAS.model_copy(update={"location": "front", "source_ref": "SOURCE-FRONT"})
    order = _read(
        tmp_path, [{"Item": "Key", "Location": value, "Logic": DEMAND}], aliases=(ALIAS, named)
    )
    [claim] = [a for a in order.assertions if a.property == "Location"]
    blank = value is None or value == "/"
    if blank:
        assert claim.value_state == "MISSING"
    else:
        assert (
            claim.value_state == "KNOWN"
            and type(claim.value) is type(value)
            and claim.value == value
        )
    expected = ALIAS if blank else named if value == "front" else None
    _verify(order, blocked=expected is None)
    [instance] = order.instances
    assert instance.function_id == (TAG if expected else None)
    ctx = build_order_evidence(order, Function(function_id=TAG), _library())
    assert ctx.identity_sources == ((expected.source_ref,) if expected else ())
    if expected is None and value != "rear":
        [problem] = [i for i in order.issues if i.code == "IDENTITY_INCOMPLETE"]
        assert problem.resolution_target == claim.subject_id and problem.severity == "BLOCKING"
        assert set(claim.source_block_ids) <= set(problem.evidence_ids)
        assert ALIAS.source_ref not in problem.evidence_ids
        assert any(q.issue_id == problem.issue_id for q in order.clarifications)


@pytest.mark.parametrize("value", [False, 0, "  ", "UNKNOWN"])
def test_invalid_location_cannot_join_an_alias_to_an_exact_component(tmp_path, value):
    logic = source(tmp_path, "LOG", [{"Item": "Key", "Location": value, "Logic": DEMAND}])
    pins = source(
        tmp_path,
        "PINS",
        [{"Device": "Tag", "Component ID": "TAG-1", "Function ID": TAG}],
        role="pins",
    )
    order = _trial(logic, pins, aliases=(ALIAS,))
    assert not any(item.disposition == "ACCEPTED" for item in order.links)
    assert len(order.instances) == 2
    assert sum(ins.function_id == TAG for ins in order.instances) == 1
    assert canonical_json(order) == canonical_json(_trial(pins, logic, aliases=(ALIAS,)))
    _verify(order, blocked=True)


@pytest.mark.parametrize(
    "field", ["Device", "Item", "Component", "Location", "Component ID", "Function ID"]
)
@pytest.mark.parametrize(
    "scope",
    [
        {"Current connection": "CTRL-A/K2.7@R1"},
        {"Network ID": "BUS", "Frame ID": "11", "Frame format": "standard", "Signal ID": "READY"},
    ],
)
def test_nonnumeric_identity_fields_never_collapse_false_and_zero(tmp_path, field, scope):
    standard = {"Device": "Key", "Function ID": TAG}
    rows = [
        {**standard, **scope, field: False, "Logic": "FUNCTION F-TAG REQUIRED"},
        {**standard, **scope, "Function ID": None, field: 0, "Logic": "SET trim = lilac"},
    ]
    order = _read(tmp_path, rows)
    [link] = order.links
    assert link.disposition == "UNCERTAIN"
    assert len(order.instances) == 2
    refs = {b for a in order.assertions if a.property == field for b in a.source_block_ids}
    assert len(refs) == 2 and refs <= set(link.evidence_ids)
    assert {i.resolution_target for i in order.issues if i.code == "IDENTITY_INCOMPLETE"} == {
        i.instance_id for i in order.instances
    }
    _verify(order, blocked=True)


@pytest.mark.parametrize("status", ["REQUIRED", "ABSENT"])
@pytest.mark.parametrize("owner", ["Function ID", "declaration", "alias", "additional label"])
def test_native_label_and_competing_owner_survive_catalog_filtering(tmp_path, owner, status):
    from busconfig.retrieval.candidates import discover_candidates

    statement = f"FUNCTION F-TAG {status}"
    row = {"Item": "F-WATER", "Logic": statement + "\nSET trim = amber"}
    aliases = ()
    if owner == "Function ID":
        row["Function ID"] = TAG
    elif owner == "additional label":
        row["Device"] = TAG
    elif owner == "alias":
        aliases = (ALIAS.model_copy(update={"label": "F-WATER"}),)
    # Supplying the only compatible trim on a distinct row must not hide
    # the opposing record, even if F-WATER is absent from this snapshot.
    order = _read(
        tmp_path,
        [
            {
                "Item": TAG,
                "Logic": "SET trim = lilac",
                **{k: None for k in row.keys() - {"Item", "Logic"}},
            },
            row,
        ],
        aliases=aliases,
    )
    [claim] = [c for c in order.clauses if c.raw_text == statement]
    [label] = [c for c in order.clauses if c.raw_text == "F-WATER"]
    [root] = order.root_demands
    assert (root.demand_state, root.resolution) == ("UNDETERMINED", "CONFLICT")
    [issue] = [
        i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == TAG
    ]
    assert {label.source_span.block_id, claim.source_span.block_id, claim.clause_id} <= set(
        issue.evidence_ids
    )
    for policy in ("row", "hybrid"):
        trace = discover_candidates(order, _library(), policy=policy)
        [query] = [
            q for q in trace.queries if any(c.clause_id == claim.clause_id for c in q.clauses)
        ]
        assert query.resolved_owner is None
        assert not any(
            m.candidate_field == "exact_owner" for hit in query.hits for m in hit.matches
        )
    assert not _verify(order, blocked=True).plan.selections


@pytest.mark.parametrize("label", ["F-WATER", "Unmapped", None])
def test_unassigned_projected_property_cannot_disappear(tmp_path, label):
    order = _read(
        tmp_path, [{"Item": TAG, "Logic": DEMAND}, {"Item": label, "Logic": "SET trim = amber"}]
    )
    _verify(order, blocked=True)
    [fact] = [c for c in order.clauses if c.raw_text == "SET trim = amber"]
    [residual] = order.residual_demands
    assert residual.code == (
        "CATALOG_UNKNOWN_REQUIREMENT" if label == "F-WATER" else "UNMAPPED_REQUIREMENT"
    )
    assert any(
        i.resolution_target == residual.clause_id and fact.source_span.block_id in i.evidence_ids
        for i in order.issues
    )


def test_preflight_link_token_cannot_authorize_a_compatible_ledger(tmp_path):
    import json

    order = _read(tmp_path, [{"Function ID": TAG, "Logic": DEMAND}])
    _verify(order, blocked=False)
    payload = json.loads(canonical_json(order))
    payload["context"]["link_policy"] = "order-link-v10"
    # Two unreleased readers shared v10. Even a compatible result needs
    # its original build for inspection and fresh intake for approval.
    with pytest.raises(ValueError, match="link_policy"):
        replay_linked_order(canonical_json(payload), order.registry)
    assert order.context.link_policy == "order-link-v11"


@pytest.mark.parametrize("label", ["F-WATER", "Key"])
def test_old_approval_inputs_replay_but_cannot_support_a_new_report(tmp_path, monkeypatch, label):
    from busconfig.domain.order_sources import outdated_links
    from busconfig.orders import linker
    from busconfig.validation.order import report_version

    row = {"Item": label, "Logic": DEMAND}
    if label == "Key":
        row["Location"] = False
    else:
        row["Function ID"] = TAG
    doc = source(tmp_path, "LOG", [row])
    with monkeypatch.context() as old:
        old.setattr(linker, "link_policy", lambda *_: None)
        prior = _trial(doc, aliases=(ALIAS,))
    assert not prior.issues
    assert prior.instances[0].function_id == TAG
    assert outdated_links(prior)
    historical = _verify(prior, blocked=True)
    assert "SOURCE_REPLAY_MISMATCH" in {i.code for i in historical.validation.issues}
    current = _trial(doc, aliases=(ALIAS,))
    assert (
        current.assertions == prior.assertions and current.context.link_policy == "order-link-v11"
    )
    assert not outdated_links(current)
    assert report_version(current) != "whole-order-v1"
    _verify(current, blocked=True)


@pytest.mark.parametrize(
    "extra",
    [
        {"Logic": "SET trim = amber"},
        {"Component ID": "OTHER", "Logic": "SET trim = amber"},
        {"Device": "F-WATER", "Current connection": "CTRL-A/K2.7"},
        {"Frame ID": "33", "Signal ID": "OPEN"},
    ],
)
def test_unowned_current_fields_need_a_review_even_without_a_label_column(tmp_path, extra):
    primary = source(tmp_path, "LOG", [{"Item": TAG, "Logic": DEMAND}])
    other = source(tmp_path, "EXT", [extra], role="pins")
    order = _trial(primary, other)
    _verify(order, blocked=True)
    [item] = order.residual_demands
    issue = next(
        i for i in order.issues if i.code == item.code and i.resolution_target == item.clause_id
    )
    assert item.code in {"CATALOG_UNKNOWN_REQUIREMENT", "UNMAPPED_REQUIREMENT"}
    assert all(
        b.block_id in issue.evidence_ids
        for b in other.source_blocks
        if b.formatting["header"] != "Component ID"
    )


@pytest.mark.parametrize("scope", ["HISTORICAL_REFERENCE", "PLANNED_USE"])
def test_unowned_noncurrent_fields_cannot_change_identity(tmp_path, scope):
    primary = source(tmp_path, "LOG", [{"Item": TAG, "Logic": DEMAND}])
    other = source(
        tmp_path,
        "EXT",
        [{"Location": False, "Logic": "SET trim = amber"}],
        role="pins",
        scopes={scope: ("Location", "Logic")},
    )
    order = _trial(primary, other)
    assert not order.residual_demands and not order.issues
    _verify(order, blocked=False)


@pytest.mark.parametrize(
    "label,device,reviewed,blocked",
    [
        ("F-WATER", "Front lamp", None, True),
        ("Front lamp", "F-WATER", None, True),
        ("Key", "F-TAG", "F-WATER", True),
        ("F-TAG", "Key", "F-WATER", True),
        ("F-TAG", "Route tag", None, False),
        ("Route tag", "F-TAG", None, False),
        ("Key", "F-TAG", "F-TAG", False),
    ],
)
def test_multiple_label_columns_retain_each_claim(tmp_path, label, device, reviewed, blocked):
    aliases = (ALIAS.model_copy(update={"function_id": reviewed}),) if reviewed else ()
    # One row holds the compatible property. A second document supplies the demand.
    other = source(
        tmp_path,
        "OTHER",
        [
            {
                "Item": label,
                "Device": device,
                "Component ID": "TAG-1",
                "Logic": "FUNCTION F-TAG REQUIRED",
            }
        ],
    )
    primary = source(
        tmp_path, "LOG", [{"Item": TAG, "Component ID": "TAG-1", "Logic": "SET trim = lilac"}]
    )
    order = _trial(primary, other, aliases=aliases)
    if blocked:
        [root] = order.root_demands
        assert root.resolution == "CONFLICT"
        [issue] = [
            i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == TAG
        ]
        assert {b.block_id for b in other.source_blocks} <= set(issue.evidence_ids)
        if reviewed:
            assert ALIAS.source_ref in issue.evidence_ids
    else:
        assert not order.issues
    _verify(order, blocked=blocked)


@pytest.mark.parametrize("identity", [None, "TAG-2"])
def test_another_tag_instance_cannot_supply_the_missing_property(tmp_path, identity):
    primary = source(
        tmp_path, "LOG", [{"Item": TAG, "Component ID": "TAG-1", "Logic": "SET trim = lilac"}]
    )
    other = source(
        tmp_path,
        "OTHER",
        [
            {
                "Item": TAG,
                "Device": "Route tag",
                "Component ID": identity,
                "Logic": "FUNCTION F-TAG REQUIRED",
            }
        ],
    )
    order = _trial(primary, other)
    assert len(order.instances) == 2
    [link] = order.links
    if identity is None:
        assert (link.method, link.disposition) == ("INSUFFICIENT_SCOPE", "UNCERTAIN")
        assert {i.code for i in order.issues} == {"AMBIGUOUS_JOIN"}
        assert {i.resolution_target for i in order.issues} == {
            i.instance_id for i in order.instances
        }
    else:
        assert not order.issues
        assert (link.method, link.disposition) == ("DISTINCT_COMPONENT_SCOPE", "REJECTED")
    assert {i.function_id for i in order.instances} == {TAG}
    result = _verify(order, blocked=True)
    assert "UNCOVERED_REQUIREMENT" in {i.code for i in result.validation.issues}


def test_link_conflicts_and_unowned_observations_are_independent_blockers(tmp_path):
    rows = [
        {"Device": "Tag", "Component ID": "TAG-1", "Current connection": "CTRL-A/K2.7"},
        {"Device": "Tag", "Component ID": "TAG-1", "Current connection": "CTRL-B/K2.7"},
    ]
    order = _read(tmp_path, rows)
    assert len(order.residual_demands) == 2
    for code, message in [
        ("SOURCE_CONFLICT", "conflicting fact requires a blocking issue"),
        ("UNMAPPED_REQUIREMENT", "residual demand requires its source clause"),
    ]:
        assert any(i.code == code for i in order.issues)
        with pytest.raises(ValueError, match=message):
            order.model_copy(update={"issues": tuple(i for i in order.issues if i.code != code)})


_FULL_SIGNAL = {
    "Network ID": "V1",
    "Frame ID": "32",
    "Frame format": "standard",
    "Signal ID": "HERO",
}


@pytest.mark.parametrize("scope", [{"Current connection": "CTRL-A/K2.7@R1"}, _FULL_SIGNAL])
@pytest.mark.parametrize("second", [None, "West", "East"])
def test_structural_match_compares_all_native_labels(tmp_path, scope, second):
    a = source(
        tmp_path,
        "A",
        [
            {
                "Item": "Tag",
                "Device": "West",
                "Function ID": TAG,
                **scope,
                "Logic": "FUNCTION F-TAG REQUIRED",
            }
        ],
    )
    labels = {"Component": "Tag", "Item": second} if second else {}
    b = source(tmp_path, "B", [{**labels, **scope, "Logic": "SET trim = lilac"}])
    order = _trial(a, b)
    [link] = order.links
    assert link.disposition == ("ACCEPTED" if second == "West" else "UNCERTAIN")
    if second != "West":
        assert any(i.code == "AMBIGUOUS_JOIN" for i in order.issues)
    assert {
        block.block_id
        for doc in (a, b)
        for block in doc.source_blocks
        if block.formatting["header"] != "Logic"
    } <= set(link.evidence_ids)
    _verify(order, blocked=second != "West")


@pytest.mark.parametrize(
    "scope",
    [
        {"Current connection": v}
        for v in ("UNKNOWN/K2.7@R1", "CTRL-A/unknown.7", "CTRL-A/K2.UNKNOWN", "CTRL-A/K2.7@UNKNOWN")
    ]
    + [{**_FULL_SIGNAL, k: "未知"} for k in _FULL_SIGNAL],
)
def test_partial_unknown_cannot_supply_an_exact_structural_match(tmp_path, scope):
    rows = [
        {"Device": "Tag", "Function ID": TAG, **scope, "Logic": "FUNCTION F-TAG REQUIRED"},
        {"Device": "Tag", "Function ID": None, **scope, "Logic": "SET trim = lilac"},
    ]
    order = _read(tmp_path, rows)
    [link] = order.links
    assert link.disposition == "UNCERTAIN"
    assert len(order.instances) == 2
    assert {i.resolution_target for i in order.issues if i.code == "IDENTITY_INCOMPLETE"} == {
        i.instance_id for i in order.instances
    }
    _verify(order, blocked=True)


@pytest.mark.parametrize("owner", ["Function ID", "label", "alias"])
@pytest.mark.parametrize("status", ["REQUIRED", "ABSENT"])
@pytest.mark.parametrize("layout", ["together", "separate"])
def test_declarations_agree_with_the_whole_accepted_component(tmp_path, owner, status, layout):
    from busconfig.retrieval.candidates import discover_candidates

    aliases = (ALIAS.model_copy(update={"function_id": "F-WATER"}),) if owner == "alias" else ()
    labels = (
        {"Function ID": "F-WATER"}
        if owner == "Function ID"
        else {"Item": "Key" if owner == "alias" else "F-WATER"}
    )
    declaration = f"FUNCTION F-TAG {status}"
    rows = [
        {"Component ID": "TAG-1", "Function ID": None, "Item": None, "Logic": None, **labels},
        {"Component ID": "TAG-1", "Logic": declaration},
        {"Component ID": "TAG-2", "Item": TAG, "Logic": "SET trim = lilac"},
    ]
    if layout == "together":
        docs = [source(tmp_path, "ALL", rows)]
    else:
        docs = [source(tmp_path, f"PART-{i}", [row]) for i, row in enumerate(rows)]
    order = _trial(*docs, aliases=aliases)
    assert canonical_json(order) == canonical_json(_trial(*reversed(docs), aliases=aliases))
    [link] = [v for v in order.links if v.disposition == "ACCEPTED"]
    assert link.method == "EXACT_COMPONENT_ID"
    _verify(order, blocked=True)
    [root] = order.root_demands
    assert (root.demand_state, root.resolution) == ("UNDETERMINED", "CONFLICT")
    [claim] = [c for c in order.clauses if c.raw_text == declaration]
    [conflict] = [
        i for i in order.issues if i.code == "SOURCE_CONFLICT" and i.resolution_target == TAG
    ]
    assert {*link.evidence_ids, claim.clause_id, claim.source_span.block_id} <= set(
        conflict.evidence_ids
    )
    if aliases:
        assert ALIAS.source_ref in conflict.evidence_ids
    for policy in ("row", "hybrid"):
        trace = discover_candidates(order, _library(), policy=policy)
        group = {link.source_entity_id, link.target_entity_id}
        hits = [q for q in trace.queries if any(c.subject_id in group for c in q.clauses)]
        assert len(hits) == 2 and all(q.resolved_owner is None for q in hits)
        if policy == "row":
            [third] = [q for q in trace.queries if q not in hits]
            assert third.resolved_owner == TAG


@pytest.mark.parametrize("evidence", [{}, {"Item": "Tag"}, {"Item": TAG}, {"Function ID": TAG}])
@pytest.mark.parametrize("second", ["TAG-1", "TAG-2"])
def test_explicit_component_demand_cannot_borrow_a_different_instance(tmp_path, evidence, second):
    primary = source(
        tmp_path, "A", [{"Component ID": "TAG-1", **evidence, "Logic": "FUNCTION F-TAG REQUIRED"}]
    )
    prop = source(
        tmp_path, "B", [{"Component ID": second, "Item": TAG, "Logic": "SET trim = lilac"}]
    )
    order = _trial(primary, prop)
    result = _verify(order, blocked=second != "TAG-1")
    if second == "TAG-1":
        assert len(order.instances) == 1 and not order.issues
    else:
        assert len(order.instances) == 2
        if TAG in evidence.values():
            assert "UNCOVERED_REQUIREMENT" in {i.code for i in result.validation.issues}
        else:
            [problem] = [i for i in order.issues if i.code == "IDENTITY_INCOMPLETE"]
            assert {b.block_id for b in primary.source_blocks} <= set(problem.evidence_ids)
            assert problem.severity == "BLOCKING"


@pytest.mark.parametrize("fitted", [True, False])
@pytest.mark.parametrize("which", ["first", "second", "both", "other-signer", "opposed"])
@pytest.mark.parametrize("reverse", [True, False])
def test_signed_policy_keeps_each_matching_label(tmp_path, fitted, which, reverse):
    from busconfig.domain.contracts import CompletenessPolicy

    first = CompletenessPolicy(
        policy_id="P1",
        layout_profile="test-trim",
        subject=TAG,
        function_id=TAG,
        signer="trim desk",
        reviewer="team",
        source_ref="SIGNED-TAG",
    )
    second = first.model_copy(
        update={
            "policy_id": "P2",
            "subject": "Tag",
            "source_ref": "SIGNED-OTHER",
            "signer": "other" if which == "other-signer" else "trim desk",
            "function_id": "F-WATER" if which == "opposed" else TAG,
        }
    )
    policies = (first,) if which == "first" else (second,) if which == "second" else (first, second)
    labels = {"Component": TAG, "Device": "Tag"}
    if reverse:
        labels = dict(reversed(labels.items()))
    doc = source(
        tmp_path,
        "TRIM",
        [{**labels, "Fitted": fitted, "Signed by": "trim desk", "Logic": DEMAND}],
        role="trim",
    )
    registry = AliasRegistry(completeness_policies=policies)
    order = resolve_links(
        interpret(doc, catalog=(TAG,), rule_scope="mica", rule_as_of=date(2026, 1, 1)), registry
    )
    blocked = not fitted or which == "opposed"
    _verify(order, blocked=blocked)
    [root] = order.root_demands
    assert (root.resolution == "CONFLICT") is blocked
    [basis] = order.demand_evidence
    refs = set(basis.evidence_ids)
    if which == "opposed":
        assert {"SIGNED-TAG", "SIGNED-OTHER"} <= refs
        return
    applicable = [p for p in policies if p.signer == "trim desk"]
    assert refs & {"SIGNED-TAG", "SIGNED-OTHER"} == {p.source_ref for p in applicable}
    assert basis.policy_id == (applicable[0].policy_id if len(applicable) == 1 else None)
    assert {
        a.assertion_id for a in order.assertions if a.property in {"Fitted", "Signed by"}
    } <= refs
    assert not order.residual_demands


_PIN = {"Current connection": "CTRL/K.7@R1"}


@pytest.mark.parametrize(
    "primary, alternate, valid",
    [
        (_FULL_SIGNAL, {"Current connection": text}, False)
        for text in (
            "BROKEN",
            "CTRL/K.",
            "CTRL/.7",
            "/K.7",
            "CTRL/K.7@",
            "CTRL/K.7@rev@2",
            "controller/K. 7",
        )
    ]
    + [(_PIN, {**_FULL_SIGNAL, k: None}, False) for k in _FULL_SIGNAL]
    + [(_PIN, {k: v}, False) for k, v in _FULL_SIGNAL.items()]
    + [(_PIN, {**_FULL_SIGNAL, k: "/"}, False) for k in _FULL_SIGNAL]
    + [
        (_PIN, {k: None for k in _FULL_SIGNAL}, True),
        (_PIN, {k: "/" for k in _FULL_SIGNAL}, True),
        (_FULL_SIGNAL, {"Current connection": "/"}, True),
        (_FULL_SIGNAL, {"Current connection": None}, True),
        (_FULL_SIGNAL, {"Current connection": "CTRL/K.7"}, True),
        (_FULL_SIGNAL, _PIN, True),
        (_PIN, _FULL_SIGNAL, True),
    ],
)
def test_partial_alternate_key_cannot_drop_out_of_a_structural_join(
    tmp_path, primary, alternate, valid
):
    rows = [
        {
            "Device": "Tag",
            "Function ID": TAG,
            **primary,
            **alternate,
            "Logic": "FUNCTION F-TAG REQUIRED",
        },
        {"Device": "Tag", **primary, "Logic": "SET trim = lilac"},
    ]
    order = _read(tmp_path, rows)
    [link] = order.links
    assert link.disposition == ("ACCEPTED" if valid else "UNCERTAIN")
    _verify(order, blocked=not valid)
    if not valid:
        [problem] = [i for i in order.issues if i.code == "IDENTITY_INCOMPLETE"]
        assert problem.severity == "BLOCKING"
        assert {
            b
            for a in order.assertions
            if a.property in alternate and a.subject_id == problem.resolution_target
            for b in a.source_block_ids
        } <= set(problem.evidence_ids)
        assert len(order.instances) == 2


@pytest.mark.parametrize("value", [False, 0, "  "])
@pytest.mark.parametrize(
    "scope,other",
    [
        ({"Current connection": "CTRL-A/K2.7@R1"}, "Signal ID"),
        (_FULL_SIGNAL, "Current connection"),
    ],
)
def test_invalid_alternate_identity_is_not_ignored(tmp_path, value, scope, other):
    rows = [
        {
            "Device": "Tag",
            "Function ID": TAG,
            **scope,
            other: value,
            "Logic": "FUNCTION F-TAG REQUIRED",
        },
        {"Device": "Tag", "Function ID": None, **scope, other: None, "Logic": "SET trim = lilac"},
    ]
    order = _read(tmp_path, rows)
    _verify(order, blocked=True)
    [link] = order.links
    assert link.disposition == "UNCERTAIN"
    assert len(order.instances) == 2
    [problem] = [i for i in order.issues if i.code == "IDENTITY_INCOMPLETE"]
    [raw] = [a for a in order.assertions if a.property == other and a.value_state == "KNOWN"]
    assert (
        type(raw.value) is type(value)
        and raw.value == value
        and set(raw.source_block_ids) <= set(problem.evidence_ids)
    )


@pytest.mark.parametrize("label", ["Item", "Component", "Device", "Location", None])
def test_unassigned_label_cannot_be_dropped_when_another_instance_is_known(tmp_path, label):
    row = {label: "Upper"} if label else {}
    row["Logic"] = "FUNCTION F-TAG REQUIRED"
    a = source(tmp_path, "A", [row])
    b = source(tmp_path, "B", [{"Item": TAG, "Logic": "SET trim = lilac"}])
    order = _trial(a, b)
    _verify(order, blocked=label is not None)
    if label is not None:
        [problem] = [i for i in order.issues if i.code == "IDENTITY_INCOMPLETE"]
        assert {b.block_id for b in a.source_blocks} <= set(problem.evidence_ids)
