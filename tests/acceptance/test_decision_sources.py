"""A self-consistent order must still match the workbooks given to the reader."""

from copy import deepcopy

import pytest

from evals.runners import acquire
from evals.runners.comparison import measure
from evals.runners.decision_sources import read_sources, verify_sources
from evals.runners.freeze import materialize
from evals.runners.references import encode, read_json, scoring_references
from evals.runners.study import inputs, software


def test_current_capture_and_frozen_package_versions_are_not_interchangeable(development):
    from evals.runners.study import registration

    _, records = development
    pins, receipt, reference = records["M38-r1"]
    sealed = registration()["components"]
    assert pins["components"]["package"] == "xlsx-package-v27"
    assert sealed["package"] == "xlsx-package-v25"
    for previous in (sealed, {**sealed, "package": "xlsx-package-v26"}):
        with pytest.raises(ValueError, match="Uncontrolled factor"):
            measure({**pins, "components": previous}, receipt, "hybrid", reference)
        with pytest.raises(ValueError, match="Uncontrolled factor"):
            measure(pins, {**receipt, "components": previous}, "hybrid", reference)


def test_current_capture_rejects_archived_knowledge_with_current_reader(development):
    from evals.runners.study import V01_LIBRARY

    _, records = development
    pins, receipt, reference = records["M38-r1"]
    library = deepcopy(pins["library"])
    library["full"].update(V01_LIBRARY["full"])
    with pytest.raises(ValueError, match="Uncontrolled factor"):
        measure({**pins, "library": library}, receipt, "hybrid", reference)


@pytest.fixture(scope="module")
def development(tmp_path_factory):
    work = tmp_path_factory.mktemp("decision-sources")
    folder = work / "native"
    materialize("development", folder)
    cases = inputs("development", folder, work, software("b" * 40))
    refs = scoring_references("development")
    records = {}
    for name in ("M38-r1", "M42-r2"):
        pins = cases[name]
        receipt = acquire.capture(folder, name, "hybrid", limit=pins["k"], audit=False)
        result = measure(pins, receipt, "hybrid", refs[name])
        assert result["metrics"]["correct_unresolved"] == [1, 1]
        records[name] = pins, receipt, refs[name]
    return folder, records


@pytest.mark.parametrize(
    ("name", "change"),
    [("M38-r1", "drop"), ("M38-r1", "replace"), ("M42-r2", "history")],
)
def test_measure_rejects_a_reader_error_after_rebuilding_the_order(
    development, name, change, monkeypatch, tmp_path
):
    folder, records = development
    pins, original, ref = records[name]
    # Inject a faulty read into the isolated worker before any IDs or checks are built.
    dispatch = tmp_path / "faulty.py"
    dispatch.write_text(
        f"""
import busconfig.orders.native as native
read_table = native._selection_source
def faulty(doc, book):
    table = read_table(doc, book)
    if {change!r} == "drop":
        return table.model_copy(update=dict(rows=table.rows[:1]))
    if {change!r} == "replace":
        first = table.rows[0].model_copy(update=dict(config_revision_id="WAX.1"))
        return table.model_copy(update=dict(rows=(first, *table.rows[1:])))
    edits = dict(parent_order="other", parent_knowledge="old", parent_rules=())
    return table.model_copy(update=edits)
native._selection_source = faulty
"""
        + acquire.DISPATCH.read_text()
    )
    monkeypatch.setattr(acquire, "DISPATCH", dispatch)
    altered = acquire.capture(folder, name, "hybrid", limit=pins["k"], audit=False)
    assert altered["files"] == original["files"] == pins["files"]
    assert altered["order_snapshot_id"] != original["order_snapshot_id"]
    with pytest.raises(ValueError, match="Native decision"):
        measure(pins, altered, "hybrid", ref)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("parent_demand", None),
        ("parent_order", "other"),
        ("parent_knowledge", "different"),
        ("parent_rules", []),
        ("scope", "SUBMITTED"),
        ("sheet", "Submission"),
        ("rows", "reverse"),
        ("rows", "repeat"),
        ("rows", "drop"),
    ],
)
def test_each_historical_field_and_the_order_of_rows_are_bound(development, field, value):
    _, records = development
    pins, receipt, _ = deepcopy(records["M42-r2"])
    [table] = receipt["source"]["order"]["context"]["selection_sources"]
    if field == "rows":
        rows = table["rows"]
        value = {"reverse": rows[::-1], "repeat": rows * 2, "drop": rows[1:]}[value]
    table[field] = value
    with pytest.raises(ValueError, match="Native decision"):
        verify_sources(pins, receipt)


@pytest.mark.parametrize("decision", [True, False])
@pytest.mark.parametrize("field", ["business_revision", "parser_version", "layout_profile"])
def test_workbook_metadata_is_independent_of_reader_reports(development, decision, field):
    _, records = development
    pins, receipt, _ = deepcopy(records["M38-r1"])
    order = receipt["source"]["order"]
    [table] = order["context"]["selection_sources"]
    doc = table["document"] if decision else order["source_documents"][0]
    doc[field] = "different"
    with pytest.raises(ValueError, match="Native document"):
        verify_sources(pins, receipt)


@pytest.mark.parametrize("role", ["logic", "submission", "parent-decision"])
def test_native_revision_is_checked_even_if_the_inventory_disagrees(development, role):
    folder, records = development
    name = "M38-r1" if role == "submission" else "M42-r2"
    files = read_json((folder / "manifest.json").read_bytes())["files"]
    docs = {f["path"]: f["sha256"] for f in files if f["path"].startswith(f"orders/{name}/")}
    pins, receipt, _ = records[name]
    equal_pins = read_json(encode(read_sources(folder, files, docs)))
    assert equal_pins == pins["sources"]
    verify_sources(pins, receipt)
    next(f for f in files if f["path"] in docs and f["role"] == role)["business_revision"] = "other"
    with pytest.raises(ValueError, match="title|revision"):
        read_sources(folder, files, docs)
