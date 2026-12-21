"""A fresh digest cannot turn a different observation into a native fact."""

from copy import deepcopy
from functools import cache

import pytest

from evals.runners.acquire import capture
from evals.runners.comparison import measure
from evals.runners.freeze import _cells, materialize
from evals.runners.native_evidence import verify_scalars
from evals.runners.observations import inspect_audit, verify_observations
from evals.runners.records import key
from evals.runners.references import encode, read_json, scoring_references
from evals.runners.study import software
from synthetic.renderers.review import append_order
from tests.acceptance.development_pins import development_inputs
from tests.acceptance.test_capture_origin import _seal_controls, _seal_order
from tests.acceptance.test_decision_inventory import _reseal


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    work = tmp_path_factory.mktemp("typed-values")
    folder = work / "native"
    materialize("development", folder)
    pins = development_inputs(folder, work, software("b" * 40))
    refs = scoring_references("development")
    manifest = folder / "manifest.json"
    inventory = read_json(manifest.read_bytes())
    tables = {
        "logic": [
            {
                "A": "F-X",
                "B": (
                    "FUNCTION F-X REQUIRED\nSET count = 0\n设置 ready = 假\n"
                    'SET options = JSON [0, false, {"scale": 0.0}]\n'
                    "SET choice = FALSE\nSET choice = 0\nSET label = OFF"
                ),
                "C": False,
            },
            {"A": "F-Y", "B": "SET limit = -1", "C": 0},
        ]
    }
    append_order(folder, "typed", tables, inventory["files"])
    manifest.write_bytes(encode(inventory))

    @cache
    def original(name):
        if name == "typed":
            record = capture(folder, name, "function", limit=20, audit=True)
            inspect_audit(record)
            verify_observations(record)
            [item] = [v for v in inventory["files"] if v["path"] == "orders/typed/logic.xlsx"]
            cells = _cells(folder / item["path"], item)
            native = {addr: dict(typed=key(value)) for addr, (_, value) in cells.items()}
            verify_scalars(record, native)
            return native, record, None
        pin = pins[name]
        record = capture(folder, name, "function", limit=pin["k"], audit=False)
        assert measure(pin, record, "function", refs[name])["correct"]
        return pin, record, refs[name]

    return lambda name: deepcopy(original(name))


def _copies(record):
    source = record["source"]
    yield source["order"]
    yield source["decision"]["payload"]
    for packet in source["preparation"]["packets"].values():
        yield packet["context"]
    yield from record.get("native_receipts", [])
    for control in record.get("normalization", {}).values():
        yield control["contents"]


def _rewrite(record, field, value, *, dtype=None, include_facts=False, index=0):
    order = record["source"]["order"]
    claim = [a for a in order["assertions"] if a["property"] == field][index]
    ref = claim["assertion_id"]
    assert encode(claim["value"]) != encode(value)
    for contents in _copies(record):
        for assertion in contents.get("assertions", []):
            if assertion["assertion_id"] == ref:
                assertion["value"] = value
        if dtype:
            for block in contents.get("source_blocks", []):
                if block["block_id"] in claim["source_block_ids"]:
                    block["formatting"]["data_type"] = dtype
        if include_facts:
            for fact in contents.get("facts", []):
                if ref in fact["assertion_ids"]:
                    fact["value"] = value
    _seal_order(record)
    _reseal(record)
    if "normalization" in record:
        _seal_controls(record)
        record["order_check"]["plan_hash"] = record["plan_hash"]


def test_literal_false_cannot_become_text_before_the_first_seal(samples):
    pins, receipt, ref = samples("complete")
    _rewrite(receipt, "Fitted", "False", dtype="s")
    with pytest.raises(ValueError, match="native scalar"):
        measure(pins, receipt, "function", ref)


def test_synchronized_native_zero_and_text_need_different_workbook_pins(samples):
    native, record, _ = samples("typed")
    _rewrite(record, "Reset on CLEAR", "0", dtype="s", include_facts=True, index=1)
    with pytest.raises(ValueError, match="native scalar"):
        verify_scalars(record, native)


def test_disabled_control_preserves_the_boolean_property(samples):
    _, record, _ = samples("typed")
    disabled = record["normalization"]["without"]["contents"]
    next(a for a in disabled["assertions"] if a["property"] == "ready")["value"] = 0
    _seal_controls(record)
    with pytest.raises(ValueError, match="projection"):
        inspect_audit(record)


@pytest.mark.parametrize(
    "name, field, substitute",
    [
        ("complete", "awake_step", False),
        ("complete", "ignore_asleep", 1),
        ("complete", "sequence", [False, 2, 5, 0]),
        ("M32-r1", "mechanism", "latching"),
        ("M32-r1", "binding", "DIAL-B"),
        ("M32-r1", "sequence", [0, 2, 0, 5]),
        ("M40-r1", "mode", ["local"]),
        ("M40-r1", "call_interface", "wrong wire"),
    ],
)
def test_projected_values_must_follow_the_whole_native_clause(samples, name, field, substitute):
    pins, receipt, ref = samples(name)
    _rewrite(receipt, field, substitute)
    with pytest.raises(ValueError, match="projection"):
        measure(pins, receipt, "function", ref)


@pytest.mark.parametrize(
    "name, field, changes",
    [
        ("typed", "ready", dict(value=0)),
        ("typed", "count", dict(value_state="UNKNOWN", value=None)),
        ("complete", "Socket", dict(value_state="NOT_APPLICABLE")),
        ("M34-r1", "Fitted", dict(value_state="KNOWN", value=False)),
        ("M34-r1", "Socket", dict(value_state="KNOWN", value="")),
        ("M34-r1", "Fitted", dict(resolution_method="OVERRIDE")),
        ("M34-r1", "Fitted", dict(review_state="CONFIRMED")),
        ("M34-r1", "Fitted", dict(order_snapshot_id="another snapshot")),
        ("typed", "choice", dict(value_state="KNOWN", value=False)),
    ],
)
def test_fact_requires_exact_typed_agreement(samples, name, field, changes):
    pins, receipt, ref = samples(name)
    for contents in _copies(receipt):
        for fact in contents.get("facts", []):
            if fact["property"] == field:
                fact.update(changes)
    _seal_order(receipt)
    _reseal(receipt)
    with pytest.raises(ValueError, match="fact"):
        if name == "typed":
            verify_observations(receipt)
        else:
            measure(pins, receipt, "function", ref)


def test_typed_properties_survive_both_vocabulary_controls(samples):
    _, record, _ = samples("typed")
    for arm in ("with", "without"):
        contents = record["normalization"][arm]["contents"]
        claims = {a["property"]: a["value"] for a in contents["assertions"]}
        assert claims["ready"] is False
        assert encode(claims["count"]) == b"0"
        assert encode(claims["options"]) == b'[0,false,{"scale":0.0}]'
        assert ("resets_on_clear" in claims) == (arm == "with")
    facts = record["source"]["order"]["facts"]
    conflict = next(f for f in facts if f["property"] == "choice")
    assert conflict["value_state"] == "CONFLICT" and conflict["value"] is None


@pytest.mark.parametrize(
    "field, value",
    [
        ("count", False),
        ("ready", 0),
        ("options", [0, 0, {"scale": 0.0}]),
        ("options", [0, False, {"scale": 0}]),
        ("label", False),
        ("limit", 1),
        ("resets_on_clear", 0),
    ],
)
def test_synchronized_assertions_and_facts_still_need_native_support(samples, field, value):
    _, record, _ = samples("typed")
    _rewrite(record, field, value, include_facts=True)
    with pytest.raises(ValueError, match="projection"):
        inspect_audit(record)
    with pytest.raises(ValueError, match="projection"):
        verify_observations(record)


def test_agreeing_controls_cannot_rewrite_the_source_line(samples):
    _, record, _ = samples("typed")
    _rewrite(record, "count", 1, include_facts=True)
    for contents in _copies(record):
        for row in contents.get("clauses", []) + contents.get("assertions", []):
            if row["raw_text"] == "SET count = 0":
                row["raw_text"] = "SET count = 1"
    _seal_order(record)
    _seal_controls(record)
    record["order_check"]["plan_hash"] = record["plan_hash"]
    with pytest.raises(ValueError, match="native clause"):
        inspect_audit(record)


def test_conflicting_typed_inputs_need_their_original_blocker(samples):
    _, record, _ = samples("typed")
    order = record["source"]["order"]
    [issue] = [i for i in order["issues"] if i["code"] == "SOURCE_CONFLICT"]
    order["issues"].remove(issue)
    order["unresolved_items"].remove(issue["issue_id"])
    # Drop the matching question as well, so the independent fact check
    # must recover the conflict even with a consistent open-item list.
    questions = order["clarifications"]
    [question] = [q for q in questions if q["issue_id"] == issue["issue_id"]]
    questions.remove(question)
    _seal_order(record)
    with pytest.raises(ValueError, match="fact conflict"):
        verify_observations(record)
