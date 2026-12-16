"""Cross the actual pinned native and durable approval boundaries with raw XLSX originals."""

import json
from contextlib import closing
from copy import deepcopy
from pathlib import Path

import pytest
from lxml import etree
from openpyxl import load_workbook
from openpyxl.styles import Color, Font, PatternFill
from openpyxl.xml.constants import REL_NS

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.orders.native import inspect_order_sources
from busconfig.workflow import jobs
from tests.http_cases import create, upload_items
from tests.integration.test_native_format import _mark
from tests.integration.test_native_order_markers import NS, _cell, _edit, _stored
from tests.integration.test_xlsx_parser import source_for


def test_run_version_separates_order_marker_policy_from_legacy_value_identity():
    assert jobs.execution_version().endswith("/xlsx-package-v23/xlsx-values-v2")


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
        if defect == "escaped-location":
            from tests.integration.test_native_strings import _text

            original = cell.findtext(NS + "is/" + NS + "t")
            _text(cell, parts, "inline", original, "\nSET location = UNKN_", "x004F_WN")
        elif defect == "linked-title":
            from tests.integration.test_native_strings import _link

            title = _cell(root, "A1")
            original = title.findtext(NS + "is/" + NS + "t")
            title.getparent().remove(title)
            _link(root, "A1", original)
        elif defect in {"duplicate-font", "duplicate-fill"}:
            from tests.integration.test_competing_colors import _duplicate

            _duplicate(root, parts, "B4", defect)
        elif defect == "theme":
            from tests.integration.test_xlsx_parts import _move_theme

            _move_theme(parts, keep_original=True)
        elif defect == "precision":
            from tests.integration.test_native_formulas import _write_cell

            _write_cell(root, "B4", "0.10000000000000001")
        elif defect == "duplicate":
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
    if defect in {"same", "mixed-date", "colored", "tint"}:
        with closing(load_workbook(path)) as book:
            target = book["logic"]["B4"]
            assert "DIAL-A" in target.value
            if defect == "tint":
                target.font = Font(color=Color(theme=1, tint=1))
                target.fill = PatternFill("solid", fgColor="FFFFFF")
            elif defect == "colored":
                target.number_format = "[Red]@"
                target.font = Font(color="000000")
                target.fill = PatternFill("solid", fgColor="FF0000")
            elif defect == "same":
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


def _deny_unreadable_source(site, info):
    assert not info["can_approve"] and not info["approval_eligible"]
    rid = info["decision_revision_id"]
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


@pytest.mark.parametrize(
    "defect",
    [
        "submission",
        "history",
        "duplicate",
        "missing-sheet",
        "no-master",
        "theme",
        "precision",
        "escaped-location",
        "linked-title",
    ],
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


@pytest.mark.parametrize("shared", [True, False])
def test_escaped_location_cannot_hide_a_reserved_marker(site, release, tmp_path, shared):
    from tests.integration.test_link_policy_intake import _post
    from tests.integration.test_native_order_markers import _share
    from tests.integration.test_native_profiles_http import scoped_trial

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    docs = scoped_trial(tmp_path, location="UNKN_x004F_WN")
    if shared:
        path = Path(docs[1].original_path)
        with _edit(path, path) as (sheet, parts):
            _share(parts, _cell(sheet, "D4"))
    assert _post(site, docs, "location", 0, 422)["code"] == "INVALID_DOCUMENT"
    assert site.get("/orders/TRIAL")["input_generation"] == 0
    ordinary = scoped_trial(tmp_path, location="UNKNOWN")
    assert _post(site, ordinary, "location", 0)["input_generation"] == 1
    preview = site.get("/orders/TRIAL/imports/IN-1")
    assert any(i["code"] == "IDENTITY_INCOMPLETE" for i in preview["issues"])


@pytest.mark.parametrize(
    "defect",
    [
        "hidden",
        "strike",
        "hide",
        "literal",
        "double-strike",
        "duplicate-font",
        "duplicate-fill",
        "x14-strike",
        "same",
        "mixed-date",
        "colored",
        "tint",
    ],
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
    evidence = site.runner.repo.evidence(rid).order
    [target] = [
        b
        for b in evidence.source_blocks
        if b.locator.sheet == "logic" and b.locator.cells == ("B4",)
    ]
    assert "DIAL-A" in target.raw_text and target.effective_status == "UNRESOLVED"
    _deny_unreadable_source(site, info)
    clean = upload_items(native_bundle, "complete", generation=1, revision=rid)
    site.request("POST", path, 201, key="corrected", **clean)
    assert site.request("POST", path, 201, key="incoming", **parts) == receipt
    assert site.get("/orders/TRIAL/imports/IN-1") == old
    cmd.update(expected_generation=2, expected_decision_revision_id=rid)
    corrected = site.post("/orders/TRIAL/runs", "check", cmd, 202)
    done = site.drain(corrected["run_id"])
    assert done["status"] == "SUCCEEDED"
    assert site.get("/decisions/" + done["result_revision_id"])["can_approve"]


@pytest.mark.parametrize(
    "code",
    ["0,", '0"1"', "#,##0.000", "ink", "bar", "light", "dark-fill", "pale-fill", "xf-suffix"],
)
def test_format_number_cannot_replace_the_displayed_count_at_signature(tmp_path, site, code):
    from tests.integration.test_export_api import approve_request
    from tests.integration.test_link_policy_intake import _post
    from tests.integration.test_native_profiles import SWITCH, workbook
    from tests.integration.test_native_profiles_http import scoped_trial
    from tests.integration.test_source_behavior_http import BASE
    from tests.level_cases import switch_release

    kb = switch_release(tmp_path)
    site.runner.repo.install(kb)
    create(site, kb.snapshot_id)
    row = SWITCH | {
        "Physical positions": 2,
        "Controlled state sequence": "0/2/5/0",
        "Functional logic": BASE,
    }

    def style(sheet):
        assert sheet["F4"].value == 2
        if code in {"ink", "bar", "light"}:
            from tests.integration.test_graphic_visibility import graphic

            sheet.conditional_formatting.add("F4", graphic(code))
        elif code in {"dark-fill", "pale-fill"}:
            from tests.integration.test_conditional_fill import _fill

            _fill(sheet, "F4", "FFFFFF", "EEEEEE" if code == "pale-fill" else "000000")
        elif code != "xf-suffix":
            sheet["F4"].number_format = code

    docs = [scoped_trial(tmp_path)[0], workbook(tmp_path, "switches", row, edit=style)]
    if code == "xf-suffix":
        from tests.integration.test_xf_visibility import _saved_style

        path = Path(docs[1].original_path)
        with _edit(path, path) as (sheet, parts):
            _saved_style(sheet, parts, "F4", "suffix")
    receipt = _post(site, docs, "upload", 0)
    assert _post(site, docs, "upload", 0) == receipt
    visible = code in {"#,##0.000", "light", "pale-fill"}
    assert site.get("/orders/TRIAL/imports/IN-1")["complete"] is visible
    run = site.post(
        "/orders/TRIAL/runs",
        "derive",
        dict(
            expected_generation=1,
            expected_decision_revision_id=None,
            knowledge_snapshot_id=kb.snapshot_id,
        ),
        202,
    )
    result = site.drain(run["run_id"])
    info = site.get("/decisions/" + result["result_revision_id"])
    if visible:
        assert result["status"] == "SUCCEEDED"
        [count] = [f for f in info["facts"] if f["property"] == "positions"]
        assert count["value"] == 2 and type(count["value"]) is int
        assert approve_request(site, info)["validation_hash"] == info["validation_hash"]
    else:
        assert result["status"] == "WAITING_REVIEW"
        order = site.runner.repo.evidence(info["decision_revision_id"]).order
        [native] = [
            b
            for b in order.source_blocks
            if b.locator.sheet == "switches" and b.locator.cells == ("F4",)
        ]
        assert native.raw_text == "2" and native.effective_status == "UNRESOLVED"
        _deny_unreadable_source(site, info)


@pytest.mark.parametrize(
    "folder, role, sheet",
    [("M38-r1", "submission", "Submission"), ("M42-r2", "parent-decision", "Selections")],
)
def test_format_revision_requires_the_last_digit_to_remain_visible(
    site, native_bundle, release, tmp_path, folder, role, sheet
):
    from openpyxl.cell.rich_text import CellRichText, TextBlock
    from openpyxl.cell.text import InlineFont
    from openpyxl.formatting.rule import FormulaRule

    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    form = upload_items(native_bundle, folder)
    form["data"]["metadata"] = json.dumps(
        json.loads(form["data"]["metadata"]) | {"order_revision": folder}
    )
    i = next(i for i, (key, _) in enumerate(form["files"]) if key == role)
    source = native_bundle / "orders" / folder / f"{role}.xlsx"
    for visible in (False, True):
        with closing(load_workbook(source)) as book:
            ws = book[sheet]
            original = ws["C2"].value
            ws["C2"].font = Font(color="000000")
            ws["C2"].fill = PatternFill("solid", fgColor="FFFFFF")
            ws["C2"].value = CellRichText(
                original[:-1], TextBlock(InlineFont(color="245B8E"), original[-1:])
            )
            ws.conditional_formatting.add(
                "C2",
                FormulaRule(
                    formula=["1=1"],
                    font=Font(color="000000" if visible else "FFFFFF"),
                    fill=PatternFill("solid", fgColor="FFFFFF" if visible else "245B8E"),
                ),
            )
            path = tmp_path / f"{role}-{visible}.xlsx"
            book.save(path)
        form["files"][i] = (role, (source.name, path.read_bytes()))
        response = site.request(
            "POST", "/orders/TRIAL/documents", 201 if visible else 422, key="load", **form
        )
        assert site.get("/orders/TRIAL")["input_generation"] == int(visible)
        if visible:
            entry = site.get("/orders/TRIAL/imports/IN-1")["selections"][0]["rows"][0]
            assert entry["config_revision_id"] == original
        else:
            assert response["code"] == "INVALID_DOCUMENT"
