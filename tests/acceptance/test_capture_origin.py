"""Tampering before the archive seal must not create admissible source evidence."""

from copy import deepcopy

import pytest

from evals.runners.acquire import capture
from evals.runners.comparison import measure
from evals.runners.freeze import materialize
from evals.runners.observations import inspect_audit, key, verify_observations
from evals.runners.references import encode, read_json
from synthetic.renderers.review import append_order
from tests.acceptance.test_observed_integrity import _refresh
from tests.acceptance.test_observed_integrity import records as records


def _seal_controls(record):
    for arm in record["normalization"].values():
        contents = arm["contents"]
        arm.update(
            native=key(record["native_receipts"]),
            interpretation=key(contents),
            assertions=len(contents["assertions"]),
        )


@pytest.mark.parametrize("change", ["prepend", "substitute", "omit", "owner", "facts"])
def test_disabled_vocabulary_cannot_import_normalized_assertions(records, change):
    _, record, _ = deepcopy(records["E01"])
    [native] = record["native_receipts"]
    enabled, disabled = (record["normalization"][arm]["contents"] for arm in ("with", "without"))
    raw = native["assertions"]
    ids = {a["assertion_id"] for a in raw}
    derived = [a for a in enabled["assertions"] if a["assertion_id"] not in ids]
    assert (len(raw), len(derived)) == (3, 5)
    if change == "prepend":
        raw[:0] = derived
        disabled["assertions"].extend(derived)
    elif change == "substitute":
        # A one-for-one replacement passes an assertion count check.
        raw[1] = disabled["assertions"][1] = derived[0]
        disabled["clauses"][1]["assertion_ids"] = [derived[0]["assertion_id"]]
    elif change == "omit":
        raw.pop(1)
        disabled["assertions"].pop(1)
        disabled["clauses"][1]["assertion_ids"].clear()
    elif change == "owner":
        disabled["clauses"][1]["function_id"] = "F-LEVEL"
    else:
        disabled["facts"] = record["source"]["order"]["facts"]
    _seal_controls(record)
    with pytest.raises(ValueError):
        inspect_audit(record)


@pytest.mark.parametrize("change", ["blocks", "assertions"])
def test_common_receipts_are_bound_per_document(records, change):
    _, record, _ = deepcopy(records["M32-r1"])
    first, second, _ = record["native_receipts"]
    field = "source_blocks" if change == "blocks" else change
    first[field].append(second[field].pop())
    _seal_controls(record)
    with pytest.raises(ValueError):
        inspect_audit(record)


def _seal_context(record, owner):
    prep = record["source"]["preparation"]
    packet = prep["packets"][owner]
    context, options = packet["context"], packet["candidates"]
    previous = options["context_hash"]
    context["projection_hash"] = key({k: v for k, v in context.items() if k != "projection_hash"})
    current = options["context_hash"] = key(context)
    options["material_hash"] = key({k: v for k, v in options.items() if k != "material_hash"})
    prep["assessments"][current] = prep["assessments"].pop(previous)
    for assessment in packet["assessments"] + prep["assessments"][current]:
        assessment["context_hash"] = current
        record["observed"]["checks"][assessment["config_revision_id"]]["context"] = current
    _refresh(record)


@pytest.mark.parametrize(
    "change",
    [
        "source_documents",
        "source_blocks",
        "assertions",
        "excerpts",
        "extra",
        "duplicate",
        "role",
        "lineage",
        "foreign",
    ],
)
def test_resealed_packet_requires_exact_native_evidence(records, change):
    pins, record, ref = deepcopy(records["complete"])
    owner = "F-LEVEL"
    context = record["source"]["preparation"]["packets"][owner]["context"]
    label = next(e for e in context["excerpts"] if e["clause"]["raw_text"] == "Shelf light")
    if change == "source_documents":
        context[change].clear()
    elif change == "source_blocks":
        context[change] = [b for b in context[change] if b["raw_text"] != "Shelf light"]
    elif change == "assertions":
        context[change] = [a for a in context[change] if a["property"] != "Item"]
    elif change == "excerpts":
        context[change].remove(label)
    elif change == "extra":
        other = next(
            d for d in record["source"]["order"]["source_documents"] if d["role"] == "trim"
        )
        context["source_documents"].append(other)
    elif change == "duplicate":
        context["excerpts"].append(label)
    elif change == "role":
        label["role"] = "REFERENCE"
    elif change == "lineage":
        label["lineage_id"] = key("different origin")
    else:
        context["excerpts"].append(
            dict(
                label,
                clause=next(
                    c for c in record["source"]["order"]["clauses"] if c["raw_text"] == "Route tag"
                ),
            )
        )
    _seal_context(record, owner)
    with pytest.raises(ValueError):
        measure(pins, record, "hybrid", ref)


@pytest.mark.parametrize("change", ["links", "reference", "annotation", "alias", "facts"])
def test_unselected_and_reference_sources_remain_in_scope(records, change):
    pins, record, ref = deepcopy(records["M32-r1"])
    context = record["source"]["preparation"]["packets"]["F-LEVEL"]["context"]
    if change == "links":
        context["links"].pop()
    elif change == "reference":
        entry = next(
            e for e in context["excerpts"] if e["clause"]["statement_scope"] == "PLANNED_USE"
        )
        entry["role"] = "SUPPORT"
    elif change == "annotation":
        entry = next(e for e in context["excerpts"] if e["clause"]["raw_text"] == "Reed collar")
        assert entry["role"] == "SUPPORT" and entry["clause"]["kind"] == "CONTEXT"
        context["excerpts"].remove(entry)
    elif change == "alias":
        context["identity_sources"].clear()
    else:
        context["facts"].remove(
            next(f for f in context["facts"] if f["property"] == "Switch model")
        )
    _seal_context(record, "F-LEVEL")
    with pytest.raises(ValueError):
        measure(pins, record, "audit", ref)


@pytest.mark.parametrize("change", ["add", "clear", "repeat", "reverse"])
def test_composition_scope_requires_the_allocated_source_pair(records, change):
    name = "complete" if change == "add" else "M40-r1"
    pins, record, ref = deepcopy(records[name])
    edges = record["observed"]["assemblies"]
    if change == "add":
        edges.append(["logic/logic/A4", "logic/logic/A4"])
    else:
        assert edges == [["pins/pins/A4", "logic/logic/A7"]]
        if change == "clear":
            edges.clear()
        elif change == "repeat":
            edges.extend(edges)
        else:
            edges[0].reverse()
    with pytest.raises(ValueError):
        measure(pins, record, "hybrid", ref)


def test_native_control_keeps_ordinary_properties_and_a_named_unknown(tmp_path):
    folder = tmp_path / "native"
    materialize("development", folder)
    path = folder / "manifest.json"
    inventory = read_json(path.read_bytes())
    append_order(
        folder,
        "native",
        {
            "logic": [
                {"A": "F-X", "B": "FUNCTION F-X REQUIRED\nSET count = 0\nSET ready = FALSE"},
                {"A": "Shelf light", "B": "FUNCTION F-LEVEL REQUIRED", "C": False},
            ]
        },
        inventory["files"],
    )
    path.write_bytes(encode(inventory))
    record = capture(folder, "native", "function", limit=20, audit=True)
    verify_observations(record)
    inspect_audit(record)
    off = record["normalization"]["without"]["contents"]
    values = {a["property"]: a["value"] for a in off["assertions"]}
    assert values["ready"] is False and type(values["count"]) is int and values["count"] == 0
    assert values["Reset on CLEAR"] is False and "resets_on_clear" not in values
    assert "F-X" in record["trace"]["explorations"]


@pytest.fixture(scope="module")
def decisions(tmp_path_factory):
    folder = tmp_path_factory.mktemp("decision-origin") / "native"
    materialize("development", folder)
    result = {}
    for case in ("M42-r2", "M38-r1"):
        receipt = capture(folder, case, "hybrid", limit=20, audit=False)
        verify_observations(receipt)
        result[case] = receipt
    return result


def _seal_order(receipt):
    source = receipt["source"]
    prep = source["preparation"]
    hash_ = receipt["order_hash"] = key(source["order"])
    for record in (receipt["trace"], prep, source["plan"]):
        record["order_content_hash"] = hash_
    for owner, packet in prep["packets"].items():
        packet["context"]["order_content_hash"] = hash_
        _seal_context(receipt, owner)
    _refresh(receipt)


@pytest.mark.parametrize("case", ["M42-r2", "M38-r1"])
@pytest.mark.parametrize(
    "change", ["scope", "sheet", "role", "parser_version", "byte_hash", "business_revision", "row"]
)
def test_selection_origin_stays_bound_after_order_rehash(decisions, case, change):
    record = deepcopy(decisions[case])
    order = record["source"]["order"]
    [table] = order["context"]["selection_sources"]
    [other] = decisions["M38-r1" if case == "M42-r2" else "M42-r2"]["source"]["order"]["context"][
        "selection_sources"
    ]
    if change in {"scope", "sheet"}:
        table[change] = other[change]
    elif change == "row":
        table["rows"].pop()
    elif change == "parser_version":
        table["document"][change] = "another-version"
    else:
        table["document"][change] = other["document"][change]
    _seal_order(record)
    with pytest.raises(ValueError):
        verify_observations(record)
