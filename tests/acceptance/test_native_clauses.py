"""A shared interpretation error must not authenticate its own retrieval or coverage."""

from copy import deepcopy
from functools import cache

import pytest

from evals.runners import acquire
from evals.runners.comparison import measure
from evals.runners.freeze import materialize
from evals.runners.observations import inspect_audit
from evals.runners.records import key
from evals.runners.references import encode, read_json, scoring_references
from evals.runners.study import software
from synthetic.renderers.review import append_order
from tests.acceptance.development_pins import development_inputs
from tests.acceptance.test_capture_origin import _seal_controls, _seal_order
from tests.acceptance.test_decision_inventory import _reseal

_COMPOSE = "COMPOSE PAIR CLAUSES emit,activate DOMAIN powered INTERFACE linked"


@pytest.fixture(scope="module")
def development(tmp_path_factory):
    work = tmp_path_factory.mktemp("native-clauses")
    folder = work / "native"
    materialize("development", folder)
    pins = development_inputs(folder, work, software("b" * 40))
    refs = scoring_references("development")
    path = folder / "manifest.json"
    inventory = read_json(path.read_bytes())
    append_order(
        folder,
        "fields",
        {
            "logic": [
                {"A": "F-X", "B": "FUNCTION F-X REQUIRED\nSET count = 0", "C": True},
                {"A": "F-Y", "B": "功能 F-Y 缺席", "C": 0},
                {"A": "F-Z", "B": "BASELINE MICA-R0"},
                {"A": "F-Q", "B": "Unregistered instruction"},
                {"A": "F-C", "B": _COMPOSE},
                {"A": "F-D", "B": _COMPOSE.replace("activate", "emit")},
            ],
            "trim": [
                {"A": "Route tag", "B": False, "D": "trim desk"},
                {"A": "Stop request", "B": "/", "C": "  "},
            ],
            "pins": [
                {"A": "Shelf dial", "B": "DIAL-A", "C": "Reed collar", "D": "DIAL-B", "E": "spare"}
            ],
            "switches": [{"A": "Beacon keys", "B": "unknown mechanism", "D": "PETAL"}],
        },
        inventory["files"],
    )
    path.write_bytes(encode(inventory))
    return folder, pins, refs


def _inject(tmp_path, monkeypatch, fault):
    worker = tmp_path / "faulty.py"
    worker.write_text(
        "from busconfig.orders import interpreter, replay\n" + fault + acquire.DISPATCH.read_text()
    )
    monkeypatch.setattr(acquire, "DISPATCH", worker)


def test_misclassified_trim_cannot_erase_four_native_queries(development, tmp_path, monkeypatch):
    folder, pins, refs = development
    pin = pins["complete"]
    original = acquire.capture(folder, "complete", "row", limit=pin["k"], audit=False)
    measure(pin, original, "row", refs["complete"])
    _inject(
        tmp_path,
        monkeypatch,
        """
ledger = interpreter._ledger
def wrong(result, *args, **kwargs):
    clauses, claims, requests, issues = ledger(result, *args, **kwargs)
    docs = result.source_documents if hasattr(result, "source_documents") else [result.document]
    trim = {d.document_id for d in docs if d.role == "trim"}
    blocks = {b.block_id for b in result.source_blocks if b.document_id in trim}
    altered = [c.model_copy(update={"disposition": "IRRELEVANT"})
               if c.source_span.block_id in blocks else c for c in clauses]
    return altered, claims, requests, issues
interpreter._ledger = replay._ledger = wrong
""",
    )
    altered = acquire.capture(folder, "complete", "row", limit=pin["k"], audit=False)
    assert original["files"] == altered["files"] == pin["files"]
    assert original["usage"]["row_queries"] == 5
    assert altered["usage"]["row_queries"] == 1
    with pytest.raises(ValueError, match="native clause"):
        measure(pin, altered, "row", refs["complete"])


def test_contradictory_coverage_cannot_endorse_a_changed_action(development, tmp_path, monkeypatch):
    folder, pins, refs = development
    pin = pins["E01"]
    _inject(
        tmp_path,
        monkeypatch,
        """
reader = interpreter.native_requirement
def wrong(*args, **kwargs):
    req = reader(*args, **kwargs)
    if "awake_step" in req.property_keys:
        return req.model_copy(update=dict(
            condition="false", action="Do not step when awake", timing="1000 ms"))
    return req
interpreter.native_requirement = replay.native_requirement = wrong
""",
    )
    record = acquire.capture(folder, "E01", "function", limit=pin["k"], audit=True)
    assert record["files"] == pin["files"]
    order = record["source"]["order"]
    assert any(a["property"] == "awake_step" and a["value"] is True for a in order["assertions"])
    [coverage] = record["source"]["plan"]["coverage_claims"]
    assert coverage["covered_behavior"] == "Do not step when awake"
    with pytest.raises(ValueError, match="native requirement"):
        measure(pin, record, "audit", refs["E01"])
    with pytest.raises(ValueError, match="native requirement"):
        inspect_audit(record)


@pytest.fixture(scope="module")
def sample(development):
    folder, pins, refs = development

    @cache
    def original(name):
        limit = pins[name]["k"] if name in pins else 20
        record = acquire.capture(folder, name, "function", limit=limit, audit=True)
        inspect_audit(record)
        if name in pins:
            measure(pins[name], record, "audit", refs[name])
        return record

    return lambda name: deepcopy(original(name))


@pytest.mark.parametrize(
    ("name", "changes"),
    [
        ("complete", dict(order_snapshot_id="ORDER-other")),
        ("complete", dict(condition="false")),
        ("complete", dict(timing="1000 ms")),
        ("complete", dict(action="Do not step when awake")),
        ("complete", dict(behavior={"output": "LAMP"})),
        ("M40-r1", dict(composition={"pattern": "COUNT_AND_LIGHT"})),
    ],
)
def test_resealed_requirements_must_match_the_source(sample, name, changes):
    record = sample(name)
    order = record["source"]["order"]
    for layer in (order, record["normalization"]["with"]["contents"]):
        [req] = layer["requirements"]
        req.update(changes)
    _seal_controls(record)
    with pytest.raises(ValueError, match="native requirement"):
        inspect_audit(record)


def test_resealed_snapshot_substitution_before_grading(development, sample):
    _, pins, refs = development
    record = sample("complete")
    source = record["source"]
    order = source["order"]
    for layer in (order, *(p["context"] for p in source["preparation"]["packets"].values())):
        for request in layer["requirements"]:
            request["order_snapshot_id"] = "ORDER-other"
    record["obligations"]["requirements"] = key(order["requirements"])
    _seal_order(record)
    _reseal(record)
    with pytest.raises(ValueError, match="native requirement"):
        measure(pins["complete"], record, "audit", refs["complete"])


@pytest.mark.parametrize(
    ("text", "changes"),
    [
        ("Route tag", dict(disposition="IRRELEVANT")),
        ("trim desk", dict(template_id=None)),
        ("False", dict(kind="CONTEXT")),
        ("Shelf dial", dict(function_id="F-BEACON")),
        ("Beacon keys", dict(baseline_id="MICA-R0")),
        ("F-X", dict(basis="Historical record")),
        ("", dict(disposition="PARSED")),
        ("/", dict(kind="FACT", disposition="PARSED", template_id="native-field-v1")),
        ("  ", dict(disposition="PARSED")),
        ("DIAL-B", dict(disposition="PARSED")),
        ("spare", dict(template_id="native-field-v1")),
        ("FUNCTION F-X REQUIRED", dict(function_id="F-Y")),
        ("功能 F-Y 缺席", dict(kind="FACT")),
        ("BASELINE MICA-R0", dict(baseline_id="MICA-R1")),
        ("Unregistered instruction", dict(template_id="function-demand-v1")),
        ("SET count = 0", dict(baseline_id="MICA-R0")),
        (_COMPOSE, dict(kind="FACT")),
        (_COMPOSE.replace("activate", "emit"), dict(template_id="compose-v1")),
    ],
)
def test_agreeing_arms_cannot_reclassify_an_ordinary_clause(sample, text, changes):
    record = sample("fields")
    order = record["source"]["order"]
    arm = record["normalization"]
    for layer in (order, arm["with"]["contents"], arm["without"]["contents"]):
        clause = next(c for c in layer["clauses"] if c["raw_text"] == text)
        clause.update(changes)
    _seal_controls(record)
    with pytest.raises(ValueError, match="native clause"):
        inspect_audit(record)


@pytest.mark.parametrize(
    ("arm", "text", "changes"),
    [
        ("with", "Reed collar", dict(template_id=None)),
        ("with", "Reed collar", dict(disposition="IRRELEVANT")),
        ("with", "unknown mechanism", dict(kind="FACT")),
        ("with", "0", dict(template_id="native-field-v1")),
        ("without", "DIAL-A", dict(basis="Blank value supplies no clause")),
        ("without", "PETAL", dict(basis="Registered controlled clause")),
        ("without", "Reed collar", dict(basis="No wiring")),
    ],
)
def test_vocabulary_switch_keeps_only_supported_meanings(sample, arm, text, changes):
    record = sample("fields")
    layers = [record["normalization"][arm]["contents"]]
    if arm == "with":
        layers.append(record["source"]["order"])
    for layer in layers:
        [clause] = [c for c in layer["clauses"] if c["raw_text"] == text]
        clause.update(changes)
    _seal_controls(record)
    with pytest.raises(ValueError, match="native clause"):
        inspect_audit(record)


@pytest.mark.parametrize("flag", ["column_hidden", "scope_hidden"])
def test_hidden_native_metadata_cannot_support_visible_assertions(sample, flag):
    record = sample("fields")
    order = record["source"]["order"]
    layers = [order, *record["native_receipts"]]
    layers.extend(arm["contents"] for arm in record["normalization"].values())
    for layer in layers:
        for block in layer["source_blocks"]:
            if block["formatting"]["header"] == "Fitted":
                block["formatting"][flag] = True
    _seal_controls(record)
    with pytest.raises(ValueError, match="native field"):
        inspect_audit(record)
