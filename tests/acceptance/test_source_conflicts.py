"""Even a consistent order and packet need native evidence for their disputes."""

from copy import deepcopy

import pytest

from evals.runners import acquire
from evals.runners.comparison import measure
from evals.runners.observations import verify_observations
from evals.runners.references import encode
from synthetic.renderers.review import append_order
from tests.acceptance import test_observation_scope as scope
from tests.acceptance.test_capture_origin import _seal_order
from tests.acceptance.test_native_clauses import _inject
from tests.acceptance.test_observation_scope import _capture

development = scope.development


@pytest.mark.parametrize(
    "code", ["SOURCE_CONFLICT", "AMBIGUOUS_JOIN", "LINK_SCOPE_LIMIT", "PARSE_INCOMPLETE"]
)
def test_confirmed_identity_cannot_be_disputed_using_its_own_evidence(
    development, tmp_path, monkeypatch, code
):
    fault = f"""
from busconfig.domain import order_linking
join = order_linking._link_rows
def altered(order, observations, disputed):
    canonical, edges, issues = join(order, observations, disputed)
    row = next(iter(observations.values()))
    issues.append(order_linking.issue(
        {code!r}, order.order_snapshot_id, canonical[row.subject], row.evidence,
        "Confirm the component and function against the reviewed identity scope."))
    return canonical, edges, issues
order_linking._link_rows = altered
"""
    pins, record, ref = _capture("M36-r1", development, tmp_path, monkeypatch, fault)
    order = record["source"]["order"]
    assert len(order["links"]) == 3
    assert all(
        row["method"] == "REVIEWED_ALIAS" and row["disposition"] == "ACCEPTED"
        for row in order["links"]
    )
    packet = record["source"]["preparation"]["packets"]["F-BEACON"]
    assert [a["config_revision_id"] for a in packet["assessments"]] == ["GLINT.1", "SHADE.1"]
    assert record["advisory_packet"]
    # On this profile an invented parse failure also changes the engineering operands.
    match = "native dispute"
    if code == "PARSE_INCOMPLETE":
        match += "|Different source or definition operand"
    with pytest.raises(ValueError, match=match):
        measure(pins, record, "function", ref)


def test_registered_properties_do_not_establish_competing_output_actions(
    development, tmp_path, monkeypatch
):
    fault = """
from busconfig.domain import order_demands
inspect = order_demands._behavior_conflicts
def altered(order, canonical, issues):
    inspect(order, canonical, issues)
    clauses = [c for c in order.clauses if c.requirement_id]
    issues.append(order_demands.issue(
        "SOURCE_CONFLICT", order.order_snapshot_id, canonical[clauses[0].subject_id],
        [r for c in clauses for r in (c.clause_id, c.source_span.block_id)],
        "Confirm the output value, polarity, delay and reset."))
order_demands._behavior_conflicts = altered
"""
    pins, record, ref = _capture("M36-r1", development, tmp_path, monkeypatch, fault)
    with pytest.raises(ValueError, match="native dispute"):
        measure(pins, record, "function", ref)


@pytest.mark.parametrize("name", ["M36-r1", "E19"])
def test_authentic_dispositions_remain_measurable(development, name):
    folder, pins, refs = development
    record = acquire.capture(folder, name, "function", limit=pins[name]["k"], audit=False)
    if name == "M36-r1":
        assert not record["source"]["preparation"]["packets"]["F-BEACON"]["assessments"]
        assert record["advisory_packet"] is None
    else:
        assert any(i["code"] == "SOURCE_CONFLICT" for i in record["source"]["order"]["issues"])
    assert measure(pins[name], record, "function", refs[name])["correct"]


@pytest.fixture(scope="module")
def disputed_rows(tmp_path_factory, development):
    folder = tmp_path_factory.mktemp("disputes")
    rows = [
        {"A": "F-LEVEL", "B": "FUNCTION F-LEVEL REQUIRED\nFUNCTION F-LEVEL ABSENT"},
        {"A": "Unregistered component", "B": "Await a second reading."},
        {"A": "Unregistered component"},
    ]
    files = []
    append_order(folder, "conflicts", {"logic": rows}, files)
    (folder / "manifest.json").write_bytes(encode({"files": files}))
    return folder, development[0] / "knowledge"


@pytest.fixture(scope="module")
def authentic(disputed_rows):
    folder, knowledge = disputed_rows
    record = acquire.capture(
        folder, "conflicts", "function", limit=20, audit=False, knowledge=knowledge
    )
    order = record["source"]["order"]
    assert sorted(i["code"] for i in order["issues"]) == [
        "AMBIGUOUS_JOIN",
        "AMBIGUOUS_JOIN",
        "SOURCE_CONFLICT",
        "UNPARSED_REQUIREMENT",
    ]
    verify_observations(record)
    return record


def test_real_disputes_cannot_be_relabelled_as_parser_failures(authentic):
    record = deepcopy(authentic)
    order = record["source"]["order"]
    dispute = next(i for i in order["issues"] if i["code"] == "AMBIGUOUS_JOIN")
    order["source_issue_ids"].append(dispute["issue_id"])
    _seal_order(record)
    with pytest.raises(ValueError, match="interpretation blockers"):
        verify_observations(record)


@pytest.mark.parametrize("code", ["SOURCE_CONFLICT", "AMBIGUOUS_JOIN"])
def test_later_blockers_cannot_replace_an_omitted_native_dispute(authentic, code):
    record = deepcopy(authentic)
    order = record["source"]["order"]
    item = next(i for i in order["issues"] if i["code"] == code)
    order["issues"].remove(item)
    order["unresolved_items"].remove(item["issue_id"])
    order["clarifications"] = [
        q for q in order["clarifications"] if q["issue_id"] != item["issue_id"]
    ]
    _seal_order(record)
    with pytest.raises(ValueError, match="native dispute"):
        verify_observations(record)


@pytest.mark.parametrize(
    "code, change",
    [("SOURCE_CONFLICT", "target"), ("SOURCE_CONFLICT", "short"), ("AMBIGUOUS_JOIN", "short")],
)
def test_native_disputes_need_exact_targets_and_references(
    disputed_rows, tmp_path, monkeypatch, code, change
):
    folder, knowledge = disputed_rows
    _inject(
        tmp_path,
        monkeypatch,
        f"""
from busconfig.domain import order_demands, order_linking
original = order_demands.issue
def altered(code, scope, target, refs, message):
    if code == {code!r}:
        if {change!r} == "target":
            target = "F-BEACON"
        else:
            refs = sorted(refs)[1:]
    return original(code, scope, target, refs, message)
order_demands.issue = order_linking.issue = altered
""",
    )
    record = acquire.capture(
        folder, "conflicts", "function", limit=20, audit=False, knowledge=knowledge
    )
    with pytest.raises(ValueError, match="native dispute"):
        verify_observations(record)
