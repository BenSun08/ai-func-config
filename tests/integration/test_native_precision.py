"""Check precision before a spreadsheet scalar is converted to a Python number."""

import hashlib
import json
from decimal import Decimal
from shutil import copytree

import pytest
from docx import Document

from busconfig.domain.serialization import canonical_hash
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge, load_published_snapshot
from busconfig.orders.native import load_native_order
from synthetic.renderers.fixtures import WORLDS, render
from tests.http_cases import knowledge_files
from tests.integration.test_native_formulas import _write_cell
from tests.integration.test_native_order_markers import _edit, _stored
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs, _native_sheet
from tests.unit.test_knowledge_visibility import _edit as author


@pytest.mark.parametrize(
    "raw", ["2.0000000000000001", "0.1234567890123456789", "1e-400", "1.1e400", "1_2.0"]
)
@pytest.mark.parametrize("expression", [None, "1+1"])
def test_no_rounded_value_or_cache_can_replace_the_source(tmp_path, raw, expression):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (sheet, _):
        _write_cell(sheet, "B6", raw, expression=expression)
    data = path.read_bytes()
    for strict in (True, False):
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path, require_visible=strict)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        parse(path, "pins")
    assert path.read_bytes() == data


@pytest.mark.parametrize("raw", ["0", "9007199254740993", "-5", "0.1", "1.2500e-1", "1e-27"])
def test_numbers_that_round_trip_keep_their_original_type(tmp_path, raw):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (sheet, _):
        _write_cell(sheet, "B6", raw)
    _stored(path)
    parsed = parse(path, "pins")
    assert parsed.completeness.complete
    a = assertions_by_cell(parsed)["B6"]
    assert type(a.value) is (float if "." in raw or "e" in raw else int)
    assert Decimal(str(a.value)) == Decimal(a.raw_text) == Decimal(raw)


def test_distinct_historical_numbers_keep_separate_order_evidence(tmp_path):
    pin = WORLDS.parents[1] / "docs/examples/mica-knowledge/snapshot.json"
    knowledge = load_published_snapshot(
        pin, expected_snapshot_id=json.loads(pin.read_bytes())["snapshot_id"]
    )
    snapshots = set()
    linked = set()
    files = set()
    for previous in (9007199254740992, 9007199254740993):
        base = tmp_path / str(previous)
        source = copytree(WORLDS, base / "input")
        yaml_file = source / "core.yaml"
        text = yaml_file.read_text()
        marker = "B: DIAL-A, C: Reed collar, D: DIAL-B, E: spare input"
        assert text.count(marker) == 1
        yaml_file.write_text(text.replace(marker, marker.replace("DIAL-B", str(previous))))
        manifest = source / "manifest.json"
        data = json.loads(manifest.read_bytes())
        data["sha256"] = hashlib.sha256(yaml_file.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(data))
        render(base / "native", source)
        folder = base / "native/orders/M32-r1"
        order = load_native_order(folder, knowledge)
        assert not order.issues
        [value] = [a for a in order.assertions if a.property == "Prior order connection"]
        assert value.statement_scope == "HISTORICAL_REFERENCE"
        assert type(value.value) is int and value.value == previous
        assert [f.value for f in order.facts if f.property == "binding"] == ["DIAL-A"]
        assert all(f.value != previous for f in order.facts)
        files.add((folder / "pins.xlsx").read_bytes())
        snapshots.add(order.order_snapshot_id)
        linked.add(canonical_hash(order))
    assert len(files) == len(snapshots) == len(linked) == 2


def _decimal_order(tmp_path, raw):
    # Keep the DOCX value at 0.1. Change only the numeric Excel payload.
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    library = bundle / _inputs(bundle).library.original_path
    doc = Document(library)
    native = doc.tables[9].rows[2].cells
    assert native[0].text == "emit_delay_ms" and native[1].text == "0"
    native[1].text = "0.1"
    doc.save(library)
    digest = "sha256:" + hashlib.sha256(library.read_bytes()).hexdigest()
    path = bundle / "knowledge-inputs.json"
    manifest = json.loads(path.read_bytes())
    manifest["library"]["byte_hash"] = digest
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with author(bundle, "AttributeDefinitions") as sheet:
        assert sheet["A4"].value == "emit_delay_ms"
        sheet["B4"] = "DECIMAL"
        attrs = sheet.parent["ConfigAttributes"]
        for i in range(2, 7):
            attrs[f"L{i}"] = digest
        attrs["G6"] = 0.1
    with _native_sheet(bundle, "ConfigAttributes") as (sheet, _, _parts):
        _write_cell(sheet, "G6", raw)
    return bundle


@pytest.mark.parametrize("raw", ["0.10000000000000001", "1e-400", "1.1e400", "0.1_0"])
def test_unrepresentable_number_blocks_the_exact_authoring_cell(tmp_path, raw):
    bundle = _decimal_order(tmp_path, raw)
    draft = _blocked(bundle, "ConfigAttributes", "G6", "numeric")
    assert all("G6" not in a.sheet_locator.cells for a in draft.attributes.assertions)


@pytest.mark.parametrize("raw", ["0.1", "1e-1", "0.2"])
def test_decimal_body_comparison_is_still_required(tmp_path, raw):
    bundle = _decimal_order(tmp_path, raw)
    result = compile_knowledge(_inputs(bundle), directory=bundle)
    if raw == "0.2":
        assert "ATTRIBUTE_BODY_DISAGREEMENT" in {issue.code for issue in result.issues}
    else:
        result.validated_snapshot()


@pytest.mark.parametrize("raw", ["0.10000000000000001", "0.1"])
def test_rounded_excel_agreement_does_not_authorize_a_release(tmp_path, site, raw):
    _decimal_order(tmp_path, raw)
    draft = site.request(
        "POST", "/knowledge/imports", 201, key="review", files=knowledge_files(tmp_path)
    )
    command = dict(
        import_id=draft["import_id"],
        knowledge_snapshot_id=draft["snapshot_id"],
        reason="Review synthetic delay",
    )
    valid = raw == "0.1"
    assert draft["releasable"] is valid
    if not valid:
        issue = next(i for i in draft["issues"] if i["resolution_target"] == "ConfigAttributes!G6")
        assert "精度" in issue["message"] and raw not in issue["message"]
        assert "合并单元格" not in issue["message"]
    site.post("/knowledge/releases", "publish", command, 201 if valid else 409)
    assert bool(site.get("/knowledge/releases")["releases"]) is valid
