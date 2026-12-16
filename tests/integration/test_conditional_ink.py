"""Original backgrounds can survive conditional formatting independently of font changes."""

from contextlib import closing
from shutil import copytree

import pytest
from openpyxl import load_workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.formatting.rule import Rule
from openpyxl.styles import Font, NamedStyle, PatternFill
from openpyxl.styles.differential import DifferentialStyle

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from tests.http_cases import create, knowledge_files
from tests.integration.test_export_api import approve_request
from tests.integration.test_link_policy_intake import _post
from tests.integration.test_native_order_markers import PINS, _stored
from tests.integration.test_native_order_policy import _deny_unreadable_source
from tests.integration.test_native_profiles import LOGIC, workbook
from tests.integration.test_native_profiles_http import scoped_trial
from tests.integration.test_source_behavior_http import BASE
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs
from tests.unit.test_knowledge_visibility import _edit as author

LIGHT = "FFFFFFFF"
DARK = "FF000000"
VISIBLE = {"explicit", "rich", "dark-base", "safe-ink", "original"}


def _overlay(sheet, address, mode):
    cell = sheet[address]
    dark = mode in {"dark-base", "unset", "front-only", "empty", "implicit"}
    cell.font = Font(color=LIGHT if dark else DARK)
    cell.fill = PatternFill("solid", fgColor=DARK if dark else LIGHT)
    if mode == "implicit":
        sheet.conditional_formatting.add(address, Rule(type="notContainsBlanks", stopIfTrue=True))
        return
    if mode == "original":
        return
    if mode == "rich":
        cell.value = CellRichText(cell.value[:-2], TextBlock(InlineFont(b=True), cell.value[-2:]))
    paint = {
        "explicit": PatternFill("solid", fgColor=DARK, bgColor=DARK),
        "rich": PatternFill("solid", fgColor=DARK, bgColor=DARK),
        "front-only": PatternFill(fgColor=LIGHT),
        "bare": PatternFill("solid"),
        "unset": PatternFill(),
        "empty": PatternFill(patternType="none"),
    }.get(mode, PatternFill("solid", fgColor="000000"))
    # A six-digit black is the writer's default. With no other colors,
    # the saved XML has a solid pattern and no paint at all.
    ink = (
        DARK
        if mode in {"front-only", "unset", "empty"}
        else "FF747474"
        if mode == "safe-ink"
        else LIGHT
    )
    change = DifferentialStyle(font=Font(color=ink), fill=paint)
    rule = (
        Rule(type="top10", rank=1, dxf=change)
        if type(cell.value) is int
        else Rule(type="notContainsBlanks", dxf=change)
    )
    sheet.conditional_formatting.add(address, rule)


@pytest.mark.parametrize(
    "mode",
    [
        "omitted",
        "bare",
        "front-only",
        "unset",
        "empty",
        "explicit",
        "dark-base",
        "safe-ink",
        "original",
    ],
)
@pytest.mark.parametrize("value", [0, 2, "北侧点位"])
def test_inherited_paper_at_the_original_cell(tmp_path, mode, value):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book.active
        sheet["B6"].value = value
        _overlay(sheet, "B6", mode)
        _overlay(sheet, "Z50", "omitted")
        book.save(path)
    original = path.read_bytes()
    result = parse(path, "pins")
    [block] = [b for b in result.source_blocks if b.locator.cells == ("B6",)]
    assert block.raw_text == str(value)
    _stored(path, require_visible=False)
    if mode in VISIBLE:
        assert result.completeness.complete
        assert assertions_by_cell(result)["B6"].value == value
        _stored(path)
    else:
        assert not result.completeness.complete
        assert block.effective_status == "UNRESOLVED"
        assert "color" in block.formatting["format_review"]
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
    assert path.read_bytes() == original


@pytest.mark.parametrize("mode", ["omitted", "front-only", "dark-base", "explicit", "safe-ink"])
@pytest.mark.parametrize(("title", "cell"), [("Rules", "O2"), ("ConfigAttributes", "G6")])
def test_review_status_and_zero_use_both_possible_backgrounds(tmp_path, title, cell, mode):
    folder = copytree(ANCHORS, tmp_path / "knowledge")
    with author(folder, title) as sheet:
        _overlay(sheet, cell, mode)
    if mode in VISIBLE:
        compile_knowledge(_inputs(folder), directory=folder).validated_snapshot()
    else:
        _blocked(folder, title, cell, "color")


@pytest.mark.parametrize(
    ("mode", "visible"),
    [
        ("stop", False),
        ("plain", False),
        ("named", False),
        ("mixed", False),
        ("expression", False),
        ("normal-ink", False),
        ("normal-fill", False),
        ("normal-format", False),
        ("normal-strike", False),
        ("light", True),
        ("normal-visible", True),
        ("bold", True),
        ("clear", True),
        ("outside", True),
    ],
)
@pytest.mark.parametrize("value", ["北侧点位", 0, 2])
def test_default_format_of_a_condition_without_a_dxf(tmp_path, mode, visible, value):
    path = tmp_path / "pins.xlsx"
    with closing(load_workbook(PINS)) as book:
        sheet = book["pins"]
        normal = book._named_styles["Normal"]
        light = mode in {"light", "normal-fill", "normal-format", "normal-strike", "normal-visible"}
        paper = LIGHT if light else DARK
        ink = DARK if light else LIGHT
        if mode == "normal-ink":
            paper = "FF0000FF"
            normal.font = Font(color=paper)
        elif mode == "normal-visible":
            normal.font = Font(color="FF0000FF")
        elif mode == "normal-fill":
            normal.fill = PatternFill("solid", fgColor=DARK)
        elif mode == "normal-format":
            normal.number_format = ";;;"
        elif mode == "normal-strike":
            normal.font = Font(strike=True, color=DARK)
        cell = sheet["B6"]
        cell.value = value
        if mode == "named":
            cell.style = NamedStyle(
                name="Night", font=Font(color=ink), fill=PatternFill("solid", fgColor=paper)
            )
        else:
            cell.font = Font(color=ink)
            cell.fill = PatternFill("solid", fgColor=paper)
        settings = (
            dict(type="top10", rank=1) if type(value) is int else dict(type="notContainsBlanks")
        )
        if mode == "expression":
            settings = dict(type="expression", formula=["1=1"])
        if mode in {"bold", "clear", "mixed"}:
            font = Font(bold=True) if mode == "bold" else Font(color=ink)
            sheet.conditional_formatting.add(
                "B6", Rule(**settings, dxf=DifferentialStyle(font=font))
            )
        if mode not in {"bold", "clear"}:
            sheet.conditional_formatting.add(
                "Z50" if mode == "outside" else "B6", Rule(**settings, stopIfTrue=mode != "plain")
            )
        book.save(path)
    original = path.read_bytes()
    result = parse(path, "pins")
    [block] = [b for b in result.source_blocks if b.locator.cells == ("B6",)]
    assert block.raw_text == str(value)
    _stored(path, require_visible=False)
    if visible:
        assert result.completeness.complete
        assert assertions_by_cell(result)["B6"].value == value
        _stored(path)
    else:
        assert not result.completeness.complete
        assert block.effective_status == "UNRESOLVED"
        assert "conditional" in block.formatting["format_review"]
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
    assert path.read_bytes() == original


@pytest.mark.parametrize("mode", ["omitted", "front-only", "explicit", "implicit"])
def test_original_paper_checked_at_order_signature(tmp_path, site, release, mode):
    trim = scoped_trial(tmp_path)[0]
    row = LOGIC | {"Control description": BASE, "Location": "roof"}
    logic = workbook(tmp_path, "logic", row, edit=lambda s: _overlay(s, "D4", mode))
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    _post(site, [trim, logic], "load", 0)
    preview = site.get("/orders/TRIAL/imports/IN-1")
    assert preview["complete"] is (mode in VISIBLE)
    cmd = dict(
        expected_generation=1,
        expected_decision_revision_id=None,
        knowledge_snapshot_id=release.snapshot_id,
    )
    initial = site.post("/orders/TRIAL/runs", "run", cmd, 202)
    run = site.drain(initial["run_id"])
    info = site.get("/decisions/" + run["result_revision_id"])
    if mode in VISIBLE:
        assert approve_request(site, info)["validation_hash"] == info["validation_hash"]
    else:
        assert run["status"] == "WAITING_REVIEW"
        _deny_unreadable_source(site, info)
        source = site.runner.repo.evidence(info["decision_revision_id"]).order
        [block] = [
            b
            for b in source.source_blocks
            if b.locator.sheet == "logic" and b.locator.cells == ("D4",)
        ]
        assert block.effective_status == "UNRESOLVED" and block.raw_text == "roof"


@pytest.mark.parametrize("mode", ["omitted", "explicit", "rich", "implicit"])
def test_original_paper_checked_at_knowledge_release(tmp_path, site, mode):
    folder = copytree(ANCHORS, tmp_path / "knowledge")
    with author(folder, "Rules") as sheet:
        _overlay(sheet, "O2", mode)
    draft = site.request(
        "POST", "/knowledge/imports", 201, key="import", files=knowledge_files(tmp_path)
    )
    visible = mode in VISIBLE
    assert draft["releasable"] is visible
    request = dict(
        import_id=draft["import_id"],
        knowledge_snapshot_id=draft["snapshot_id"],
        reason="Check review status",
    )
    site.post("/knowledge/releases", "release", request, 201 if visible else 409)
    [entry] = site.get("/knowledge/imports")["imports"]
    assert (entry["released_import_id"] == draft["import_id"]) is visible


@pytest.mark.parametrize(
    "relative,title",
    [
        ("M38-r1/submission.xlsx", "Submission"),
        ("M42-r2/parent-decision.xlsx", "Selections"),
    ],
)
@pytest.mark.parametrize("mode", ["omitted", "front-only", "explicit", "implicit"])
def test_signed_choices_keep_their_original_paper(tmp_path, relative, title, mode):
    path = tmp_path / "selection.xlsx"
    with closing(load_workbook(PINS.parents[1] / relative)) as book:
        _overlay(book[title], "C2", mode)
        book.save(path)
    _stored(path, require_visible=False)
    if mode == "explicit":
        _stored(path)
    else:
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path)
