"""A displayed hyperlink can replace the saved ink of a native decision field."""

from contextlib import closing
from shutil import copytree

import pytest
from openpyxl import load_workbook
from openpyxl.formatting.rule import Rule
from openpyxl.styles import Font, PatternFill
from openpyxl.styles.differential import DifferentialStyle
from openpyxl.worksheet.hyperlink import Hyperlink

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from tests.http_cases import create, knowledge_files
from tests.integration.test_export_api import approve_request
from tests.integration.test_link_policy_intake import _post
from tests.integration.test_native_order_markers import PINS, _edit, _stored
from tests.integration.test_native_order_policy import _deny_unreadable_source
from tests.integration.test_native_profiles import LOGIC, workbook
from tests.integration.test_native_profiles_http import scoped_trial
from tests.integration.test_source_behavior_http import BASE
from tests.integration.test_xlsx_parser import parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs
from tests.unit.test_knowledge_visibility import _edit as author


def _mark(sheet, position, mode):
    if mode in {"styled_table", "unstyled_table"}:
        from tests.integration.test_native_tables import _table

        address = "A1:P2" if sheet.title == "Rules" else "A3:D4"
        style = "TableStyleDark1" if mode == "styled_table" else None
        _table(sheet, address, header=True, style=style)
        return
    cell = sheet[position]
    pale = mode in {"light", "conditional"}
    cell.fill = PatternFill("solid", fgColor="FFFFFFFF" if pale else "FF000080")
    cell.font = Font(color="FF000000" if pale else "FFFFFFFF")
    if mode == "conditional":
        change = DifferentialStyle(
            fill=PatternFill("solid", fgColor="FF000080", bgColor="FF000080"),
            font=Font(color="FFFFFFFF"),
        )
        sheet.conditional_formatting.add(position, Rule(type="notContainsBlanks", dxf=change))
    if mode == "external":
        cell.hyperlink = "https://example.invalid/fixture"
    elif mode != "plain":
        cell.hyperlink = Hyperlink(ref=position, location=sheet.title + "!A1")


@pytest.mark.parametrize("mode", ["plain", "light", "internal", "external", "conditional"])
def test_check_possible_link_colors_on_the_original_background(tmp_path, mode):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        _mark(book.active, "B6", mode)
        book.save(path)
    result = parse(path, "pins")
    [block] = [b for b in result.source_blocks if b.locator.cells == ("B6",)]
    assert block.raw_text == "DIAL-A"
    _stored(path, require_visible=False)
    if mode in {"plain", "light"}:
        assert result.completeness.complete
        _stored(path)
    else:
        assert not result.completeness.complete
        assert block.effective_status == "UNRESOLVED"
        assert "color" in block.formatting["format_review"]
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


@pytest.mark.parametrize(("ref", "position"), [("B1", "A1"), ("A1:E1", "A1"), ("A6:B6", "B6")])
def test_link_ink_follows_merged_title_and_range_targets(tmp_path, ref, position):
    from tests.integration.test_native_strings import _link

    base = tmp_path / "base.xlsx"
    with closing(load_workbook(PINS)) as book:
        _mark(book.active, position, "plain")
        book.save(base)
    assert parse(base, "pins").completeness.complete
    path = tmp_path / "pins.xlsx"
    with _edit(path, base) as (sheet, _):
        _link(sheet, ref, "pins!A1")
    result = parse(path, "pins")
    assert not result.completeness.complete
    _stored(path, require_visible=False)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


@pytest.mark.parametrize("blank", [True, False])
def test_link_colors_require_actual_ink_even_on_a_dark_cell(tmp_path, blank):
    from busconfig.domain.contracts import ValueState
    from tests.integration.test_native_strings import _link
    from tests.integration.test_xlsx_parser import assertions_by_cell

    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        _mark(book.active, "B6", "plain")
        if blank:
            book.active["B6"].value = None
        book.save(path)
    with _edit(path, path) as (sheet, _):
        _link(sheet, "B6", "DIAL-B")
    result = parse(path, "pins")
    if blank:
        assert result.completeness.complete
        missing = assertions_by_cell(result)["B6"]
        assert missing.raw_text == "" and missing.value_state == ValueState.MISSING
        _stored(path)
    else:
        assert not result.completeness.complete
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)


def test_unresolved_visited_ink_affects_only_a_link(tmp_path):
    import lxml.etree as xml

    with closing(load_workbook(PINS)) as book:
        _mark(book.active, "B6", "light")
        book.save(tmp_path / "link.xlsx")
    for name, source in (("linked", tmp_path / "link.xlsx"), ("plain", PINS)):
        path = tmp_path / (name + ".xlsx")
        with _edit(path, source) as (_, parts):
            key = "xl/theme/theme1.xml"
            theme = xml.fromstring(parts[key])
            node = theme.find(".//{*}clrScheme/{*}folHlink")
            node.getparent().remove(node)
            parts[key] = xml.tostring(theme)
        assert parse(path, "pins").completeness.complete is (name == "plain")


@pytest.mark.parametrize("slot", ["hlink", "folHlink"])
def test_link_colors_come_from_the_workbook_theme(tmp_path, slot):
    import lxml.etree as xml

    ordinary = tmp_path / "ordinary.xlsx"
    with closing(load_workbook(PINS)) as book:
        _mark(book.active, "B6", "light")
        book.save(ordinary)
    path = tmp_path / "pins.xlsx"
    with _edit(path, ordinary) as (_, parts):
        name = "xl/theme/theme1.xml"
        root = xml.fromstring(parts[name])
        node = root.find(f".//{{*}}clrScheme/{{*}}{slot}/{{*}}srgbClr")
        node.set("val", "FFFFFF")
        parts[name] = xml.tostring(root)
    assert not parse(path, "pins").completeness.complete
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


@pytest.mark.parametrize("mode", ["plain", "light", "internal", "external", "conditional"])
@pytest.mark.parametrize(("title", "address"), [("Rules", "O2"), ("ConfigAttributes", "G6")])
def test_knowledge_keeps_the_authority_cell_visible(tmp_path, title, address, mode):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with author(bundle, title) as sheet:
        _mark(sheet, address, mode)
    if mode in {"light", "plain"}:
        compile_knowledge(_inputs(bundle), directory=bundle).validated_snapshot()
    else:
        _blocked(bundle, title, address, "color")


_MODES = ["plain", "light", "internal", "styled_table", "unstyled_table"]


@pytest.mark.parametrize("mode", _MODES)
def test_signature_requires_a_legible_source_location(tmp_path, release, site, mode):
    trim = scoped_trial(tmp_path)[0]
    row = LOGIC | {"Control description": BASE, "Location": "roof"}
    doc = workbook(tmp_path, "logic", row, edit=lambda sheet: _mark(sheet, "D4", mode))
    docs = [trim, doc]
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    _post(site, docs, "load", 0)
    preview = site.get("/orders/TRIAL/imports/IN-1")
    command = dict(
        expected_generation=1,
        expected_decision_revision_id=None,
        knowledge_snapshot_id=release.snapshot_id,
    )
    initial = site.post("/orders/TRIAL/runs", "run", command, 202)
    run = site.drain(initial["run_id"])
    rid = run["result_revision_id"]
    info = site.get("/decisions/" + rid)
    if mode in {"internal", "styled_table"}:
        assert not preview["complete"] and run["status"] == "WAITING_REVIEW"
        _deny_unreadable_source(site, info)
        original = site.runner.repo.evidence(rid).order
        [block] = [
            b
            for b in original.source_blocks
            if b.locator.sheet == "logic" and b.locator.cells == ("D4",)
        ]
        assert block.effective_status == "UNRESOLVED" and block.raw_text == "roof"
        _post(site, scoped_trial(tmp_path), "refresh", 1, parent=rid)
        command.update(expected_generation=2, expected_decision_revision_id=rid)
        again = site.post("/orders/TRIAL/runs", "again", command, 202)
        info = site.get("/decisions/" + site.drain(again["run_id"])["result_revision_id"])
        assert site.get("/orders/TRIAL/imports/IN-1") == preview
    assert approve_request(site, info)["validation_hash"] == info["validation_hash"]


@pytest.mark.parametrize("mode", _MODES)
def test_publish_checks_the_review_status_at_its_original_cell(tmp_path, site, mode):
    bundle = copytree(ANCHORS, tmp_path / "knowledge")
    with author(bundle, "Rules") as sheet:
        _mark(sheet, "O2", mode)
    draft = site.request(
        "POST", "/knowledge/imports", 201, key="draft", files=knowledge_files(tmp_path)
    )
    visible = mode not in {"internal", "styled_table"}
    assert draft["releasable"] is visible
    command = dict(
        import_id=draft["import_id"],
        knowledge_snapshot_id=draft["snapshot_id"],
        reason="Read the original review status",
    )
    site.post("/knowledge/releases", "publish", command, 201 if visible else 409)
    [entry] = site.get("/knowledge/imports")["imports"]
    assert (entry["released_import_id"] == draft["import_id"]) is visible
