"""Formula expressions cannot attest that adjacent rows share a scope."""

from pathlib import Path

import pytest
from lxml import etree

from busconfig.domain.contracts import ArchiveLimits, ValueState
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import check_stored_workbook
from busconfig.orders.native import mica_layout
from tests.http_cases import create
from tests.integration.test_native_formulas import _write_cell
from tests.integration.test_native_grid import _preview
from tests.integration.test_native_order_markers import NS, _edit
from tests.integration.test_native_profiles_http import scoped_trial
from tests.integration.test_native_strings import _link
from tests.integration.test_scope_anchors import _repin
from tests.integration.test_visibility_upgrade import _run, _upload
from tests.integration.test_workbook_export import produce
from tests.integration.test_xlsx_parser import assertions_by_cell


def _history(tmp_path, *, position="C8", cached="", kind="str", array=False, linked=False):
    docs = scoped_trial(tmp_path)
    path = Path(docs[0].original_path)
    with _edit(path, path) as (sheet, _):
        rows = sheet.find(NS + "sheetData")
        for number, text in [
            (8, None),
            (9, "HISTORI\nCAL_reference"),
            (10, "Earlier signatory"),
            (11, "prior desk"),
        ]:
            row = etree.SubElement(rows, NS + "row", r=str(number))
            if str(number) == position[1:]:
                etree.SubElement(row, NS + "c", r=position)
            if text is not None and position != f"D{number}":
                cell = etree.SubElement(row, NS + "c", r=f"D{number}", t="inlineStr")
                etree.SubElement(etree.SubElement(cell, NS + "is"), NS + "t").text = text
        attrs = {"t": "array", "ref": "C8:C9"} if array else {}
        expression = f'"{cached or ""}"' if kind == "str" else "1-1"
        _write_cell(sheet, position, cached, kind=kind, expression=expression, **attrs)
        if linked:
            _link(sheet, position, "trim!A4")
    docs[0] = _repin(docs[0])
    return docs


@pytest.mark.parametrize(
    "options",
    [
        {},
        dict(cached=None),
        dict(cached=" / "),
        dict(cached="  ", linked=True),
        dict(position="C9", linked=True),
        dict(array=True),
        dict(array=True, cached=None, linked=True),
        dict(cached="0", kind="b"),
        dict(cached="0", kind="n"),
        dict(position="C9", cached="some unverified value"),
        dict(position="D9", cached="HISTORICAL_REFERENCE"),
    ],
)
def test_unsupported_table_cannot_gain_a_current_claim_from_a_formula(tmp_path, options):
    doc = _history(tmp_path, **options)[0]
    raw = Path(doc.original_path).read_bytes()
    profile = mica_layout("trim")
    for version in ("xlsx-structure-v1", doc.parser_version):
        result = _preview(doc.model_copy(update={"parser_version": version}))
        assert not result.completeness.complete
        blocks = {b.locator.cells[0]: b for b in result.source_blocks}
        assert blocks["D11"].raw_text == "prior desk"
        assert blocks["D11"].effective_status == "UNRESOLVED"
        assert blocks["D11"].formatting["statement_scope"] is None
        assert "D11" not in assertions_by_cell(result)
    position = options.get("position", "C8")
    block = blocks[position]
    assert block.formatting["formula_cell"] == position
    assert block.effective_status == "UNRESOLVED"
    if options.get("kind") in ("n", "b"):
        cache = block.formatting["cached_value"]
        assert cache == 0 and type(cache) is (bool if options["kind"] == "b" else int)
        assert assertions_by_cell(result)[position].value_state == ValueState.MISSING
    check_stored_workbook(raw, ArchiveLimits(), require_visible=False, profile=profile)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        check_stored_workbook(raw, ArchiveLimits(), profile=profile)
    assert Path(doc.original_path).read_bytes() == raw


def test_draft_keeps_only_the_original_unresolved_signer(site, release, tmp_path):
    docs = _history(tmp_path)
    repo = site.runner.repo
    repo.install(release)
    create(site, release.snapshot_id)
    _upload(site, docs, "no-join")
    assert not site.get("/orders/TRIAL/imports/IN-1")["complete"]
    view = _run(site, release, 1)
    assert not view["can_approve"]
    rid = view["decision_revision_id"]
    command = dict(
        expected_generation=view["input_generation"],
        payload_hash=view["payload_hash"],
        validation_hash=view["validation_hash"],
        reason="Verify the original sheet boundary",
    )
    response = site.post(f"/decisions/{rid}/approvals", "first", command, 409)
    assert response["code"] == "WORKBOOK_POLICY_CHANGED"
    assert repo.current_approval("TRIAL") is None
    order = repo.evidence(rid).order
    [block] = [
        b for b in order.source_blocks if b.locator.sheet == "trim" and b.locator.cells == ("D11",)
    ]
    assert block.effective_status == "UNRESOLVED"
    assert all(block.block_id not in a.source_block_ids for a in order.assertions)
    tables = produce(repo, repo.revision(rid), tmp_path / "draft.xlsx")
    rows = [r for r in tables[1] if "trim!D11" in str(r["source_locator"])]
    assert [(r["entry_kind"], r["scope"]) for r in rows] == [
        ("SOURCE", "UNRESOLVED"),
        ("CLAUSE", None),
    ]
    assert all(r["excerpt"] == "prior desk" for r in rows)
    assert rows[1]["target"] == "CONTEXT"
    assert rows[1]["outcome"] == "UNRESOLVED"


@pytest.mark.parametrize("linked", [True, False])
def test_ordinary_boolean_without_a_value_element_is_missing(tmp_path, linked):
    doc = scoped_trial(tmp_path)[0]
    path = Path(doc.original_path)
    with _edit(path, path) as (sheet, _):
        _write_cell(sheet, "C4", None, kind="b")
        if linked:
            _link(sheet, "C4", "trim!A4")
    result = _preview(_repin(doc))
    assert result.completeness.complete
    claim = assertions_by_cell(result)["C4"]
    assert claim.value_state == ValueState.MISSING and claim.value is None
    check_stored_workbook(path.read_bytes(), ArchiveLimits(), profile=mica_layout("trim"))
