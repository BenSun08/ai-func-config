"""Cross the actual pinned native and durable approval boundaries with raw XLSX originals."""

import json
from contextlib import closing
from copy import deepcopy

import pytest
from lxml import etree
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.xml.constants import REL_NS

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.orders.native import inspect_order_sources
from busconfig.workflow import jobs
from tests.http_cases import create, upload_items
from tests.integration.test_native_format import _mark
from tests.integration.test_native_order_markers import NS, _cell, _edit, _stored
from tests.integration.test_xlsx_parser import source_for


def test_run_version_separates_order_marker_policy_from_legacy_value_identity():
    assert jobs.execution_version().endswith("/xlsx-package-v5/xlsx-values-v2")


def test_error_typed_revision_cannot_pin_an_order_even_if_the_text_matches(tmp_path, release):
    path = tmp_path / "title.xlsx"
    with _edit(path) as (sheet, _):
        cell = _cell(sheet, "A1")
        value = cell.find(NS + "is")
        cell.remove(value)
        cell.set("t", "e")
        etree.SubElement(cell, NS + "v").text = value.findtext(NS + "t")
    doc = source_for(path, "pins")
    with pytest.raises(ValueError):
        inspect_order_sources((doc,), release)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


def altered_form(bundle, tmp_path, defect):
    folder, role, number = {
        "submission": ("M38-r1", "submission", 1),
        "history": ("M42-r2", "parent-decision", 2),
    }.get(defect, ("complete", "logic", 1))
    form = upload_items(bundle, folder)
    path = tmp_path / "sample.xlsx"
    with _edit(path, bundle / "orders" / folder / f"{role}.xlsx", number) as (root, parts):
        cell = _cell(root, "B2" if role != "logic" else "B4")
        if defect == "duplicate":
            cell.addnext(deepcopy(cell))
            cell.find(f"{NS}is/{NS}t").text = "Unresolved control"
        elif defect == "missing-sheet":
            book = etree.fromstring(parts["xl/workbook.xml"])
            sheets = book.find(NS + "sheets")
            other = deepcopy(sheets[0])
            other.set("name", "supplement")
            other.set("sheetId", "20")
            other.set(f"{{{REL_NS}}}id", "rId20")
            sheets.append(other)
            key = "xl/_rels/workbook.xml.rels"
            rels = etree.fromstring(parts[key])
            etree.SubElement(
                rels,
                rels[0].tag,
                Type=f"{REL_NS}/worksheet",
                Id="rId20",
                Target="worksheets/missing.xml",
            )
            parts[key] = etree.tostring(rels)
            parts["xl/workbook.xml"] = etree.tostring(book)
        elif defect == "no-master":
            cell[:] = []
            cell.set("t", "n")
            etree.SubElement(cell, NS + "f", t="shared", si="2")
            etree.SubElement(cell, NS + "v").text = "1"
        elif defect in {"hide", "literal", "double-strike", "x14-strike"}:
            _mark(root, parts, "strike" if defect == "double-strike" else defect, "B4")
        elif defect == "strike":
            block = etree.SubElement(root, NS + "conditionalFormatting", sqref="B4")
            rule = etree.SubElement(block, NS + "cfRule", type="expression", priority="1")
            etree.SubElement(rule, NS + "formula").text = "1=1"
            etree.SubElement(
                etree.SubElement(etree.SubElement(rule, NS + "dxf"), NS + "font"), NS + "strike"
            )
        elif defect in {"submission", "history", "hidden"}:
            cell.getparent().set("ht", "0")
    if defect in {"same", "mixed-date"}:
        with closing(load_workbook(path)) as book:
            target = book["logic"]["B4"]
            assert "DIAL-A" in target.value
            if defect == "same":
                target.font = Font(color="282828")
                target.fill = PatternFill("solid", fgColor="282828")
            else:
                target.number_format = "yy/mm/dd@"
            book.save(path)
    i = next(i for i, (key, _) in enumerate(form["files"]) if key == role)
    form["files"][i] = (role, (role + ".xlsx", path.read_bytes()))
    if role != "logic":
        meta = json.loads(form["data"]["metadata"])
        form["data"]["metadata"] = json.dumps({**meta, "order_revision": folder})
    return form


@pytest.mark.parametrize(
    "defect", ["submission", "history", "duplicate", "missing-sheet", "no-master"]
)
def test_unreadable_selection_or_ambiguous_value_cannot_advance_the_generation(
    site, native_bundle, release, tmp_path, defect
):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    path = "/orders/TRIAL/documents"
    bad = altered_form(native_bundle, tmp_path, defect)
    assert site.request("POST", path, 422, key="incoming", **bad)["code"] == "INVALID_DOCUMENT"
    assert site.get("/orders/TRIAL")["input_generation"] == 0
    clean = upload_items(
        native_bundle, {"submission": "M38-r1", "history": "M42-r2"}.get(defect, "complete")
    )
    clean.update(data=bad["data"])
    assert site.request("POST", path, 201, key="incoming", **clean)["input_generation"] == 1


@pytest.mark.parametrize(
    "defect",
    ["hidden", "strike", "hide", "literal", "double-strike", "x14-strike", "same", "mixed-date"],
)
def test_obscured_source_is_retained_only_as_a_blocked_draft(
    site, native_bundle, release, tmp_path, defect
):
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    parts = altered_form(native_bundle, tmp_path, defect)
    path = "/orders/TRIAL/documents"
    receipt = site.request("POST", path, 201, key="incoming", **parts)
    old = site.get("/orders/TRIAL/imports/IN-1")
    assert not old["complete"]
    assert "PARSE_INCOMPLETE" in {i["code"] for i in old["issues"]}
    cmd = dict(
        expected_generation=1,
        expected_decision_revision_id=None,
        knowledge_snapshot_id=release.snapshot_id,
    )
    run = site.post("/orders/TRIAL/runs", "blocked", cmd, 202)
    result = site.drain(run["run_id"])
    assert result["status"] == "WAITING_REVIEW", result.get("error_code")
    rid = result["result_revision_id"]
    info = site.get("/decisions/" + rid)
    assert not info["can_approve"] and not info["approval_eligible"]
    evidence = site.runner.repo.evidence(rid).order
    [target] = [
        b
        for b in evidence.source_blocks
        if b.locator.sheet == "logic" and b.locator.cells == ("B4",)
    ]
    assert "DIAL-A" in target.raw_text and target.effective_status == "UNRESOLVED"
    assert (
        site.post(
            "/decisions/" + rid + "/approvals",
            "denied",
            dict(
                expected_generation=1,
                payload_hash=info["payload_hash"],
                validation_hash=info["validation_hash"],
                reason="Synthetic review",
            ),
            409,
        )["code"]
        == "WORKBOOK_POLICY_CHANGED"
    )
    assert site.get("/orders/TRIAL")["current_approval"] is None
    clean = upload_items(native_bundle, "complete", generation=1, revision=rid)
    site.request("POST", path, 201, key="corrected", **clean)
    assert site.request("POST", path, 201, key="incoming", **parts) == receipt
    assert site.get("/orders/TRIAL/imports/IN-1") == old
    cmd.update(expected_generation=2, expected_decision_revision_id=rid)
    corrected = site.post("/orders/TRIAL/runs", "check", cmd, 202)
    done = site.drain(corrected["run_id"])
    assert done["status"] == "SUCCEEDED"
    assert site.get("/decisions/" + done["result_revision_id"])["can_approve"]
