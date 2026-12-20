"""Keep competing native color declarations out of signed and released evidence."""

from contextlib import closing, contextmanager
from copy import deepcopy
from shutil import copytree

import pytest
from lxml import etree
from openpyxl import load_workbook
from openpyxl.xml.constants import ARC_STYLE, ARC_THEME, DRAWING_NS

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.knowledge.snapshots import compile_knowledge
from tests.http_cases import knowledge_files
from tests.integration.test_native_format import X14, _append, _condition
from tests.integration.test_native_order_markers import (
    NS,
    PINS,
    _cell,
    _edit,
    _rejected,
    _share,
    _stored,
    _unresolved,
)
from tests.integration.test_native_strings import _text
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _blocked, _inputs, _native_sheet

DARK, LIGHT = "FF000000", "FFFFFFFF"
DRAW = f"{{{DRAWING_NS}}}"


@contextmanager
def _paint(sheet, parts, address):
    """Give just one cell a dedicated black font, white fill and original number format."""
    styles = etree.fromstring(parts[ARC_STYLE])
    fonts, fills = styles.find(NS + "fonts"), styles.find(NS + "fills")
    xfs = styles.find(NS + "cellXfs")
    cell = _cell(sheet, address)
    xf = deepcopy(xfs[int(cell.get("s", "0"))])
    xf.set("fontId", _append(fonts, "font"))
    xf.set("fillId", _append(fills, "fill"))
    xf.set("applyFont", "1")
    xf.set("applyFill", "1")
    cell.set("s", str(len(xfs)))
    xfs.append(xf)
    xfs.set("count", str(len(xfs)))
    etree.SubElement(fonts[-1], NS + "color", rgb=DARK)
    pattern = etree.SubElement(fills[-1], NS + "patternFill", patternType="solid")
    etree.SubElement(pattern, NS + "fgColor", rgb=LIGHT)
    yield fonts[-1], pattern
    parts[ARC_STYLE] = etree.tostring(styles)


def _duplicate(sheet, parts, address, mode):
    with _paint(sheet, parts, address) as (font, pattern):
        if mode == "duplicate-font":
            etree.SubElement(font, NS + "color", rgb=LIGHT)
        elif mode == "duplicate-fill":
            etree.SubElement(pattern, NS + "fgColor", rgb=DARK)
        else:
            assert mode == "clear"


@pytest.mark.parametrize("mode", ["duplicate-font", "duplicate-fill", "clear"])
def test_original_style_survives_reader_normalization(tmp_path, mode):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (sheet, parts):
        _duplicate(sheet, parts, "B6", mode)
    with closing(load_workbook(path)) as book:
        cell = book.active["B6"]
        assert cell.value == "DIAL-A"
        assert (cell.font.color.rgb == cell.fill.fgColor.rgb) is (mode != "clear")
    if mode == "clear":
        result = parse(path, "pins")
        assert result.completeness.complete
        assert assertions_by_cell(result)["B6"].value == "DIAL-A"
        _stored(path)
    else:
        result, target = _unresolved(path)
        assert "color" in target.formatting["format_review"]
        assert assertions_by_cell(result)["C6"].value == "Reed collar"


@pytest.mark.parametrize("mode", ["duplicate-font", "duplicate-fill", "clear"])
@pytest.mark.parametrize(
    "title,address", [("Rules", "O2"), ("ConfigAttributes", "G6"), ("AttributeDefinitions", "G2")]
)
def test_knowledge_color_is_checked_at_the_original_cell(tmp_path, title, address, mode):
    folder = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(folder, title) as (sheet, _, parts):
        _duplicate(sheet, parts, address, mode)
    if mode == "clear":
        compile_knowledge(_inputs(folder), directory=folder).validated_snapshot()
    else:
        _blocked(folder, title, address, "color")


@pytest.mark.parametrize("mode", ["duplicate-font", "duplicate-fill"])
@pytest.mark.parametrize("name,index", [("M38-r1/submission", 1), ("M42-r2/parent-decision", 2)])
def test_external_decision_must_have_an_unambiguous_color(tmp_path, mode, name, index):
    path = tmp_path / "choices.xlsx"
    with _edit(path, PINS.parents[1] / f"{name}.xlsx", index) as (sheet, parts):
        _duplicate(sheet, parts, "C2", mode)
    _stored(path, require_visible=False)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        _stored(path)


@pytest.mark.parametrize(
    "mode",
    [
        "two-patterns",
        "gradient",
        "constant",
        "indexed-theme",
        "auto-rgb",
        "foreign-color",
        "nested-rgb",
        "font-attribute",
        "fill-alias",
        "fill-attribute",
    ],
)
def test_competing_paint_sources_are_not_resolved_by_precedence(tmp_path, mode):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (sheet, parts), _paint(sheet, parts, "B6") as (font, pattern):
        if mode == "two-patterns":
            duplicate = deepcopy(pattern)
            duplicate[0].set("rgb", DARK)
            pattern.addnext(duplicate)
        elif mode == "gradient":
            etree.SubElement(pattern.getparent(), NS + "gradientFill")
        elif mode == "constant":
            pattern.set("patternType", "darkGray")
            etree.SubElement(pattern, NS + "bgColor", rgb=LIGHT)
            etree.SubElement(pattern, NS + "bgColor", rgb=DARK)
        elif mode == "indexed-theme":
            font[0].attrib.clear()
            font[0].attrib.update({"theme": "1", "indexed": "9"})
        elif mode == "auto-rgb":
            font[0].set("auto", "1")
        elif mode == "nested-rgb":
            etree.SubElement(font[0], NS + "rgb").text = LIGHT
        elif mode == "font-attribute":
            font[:] = []
            font.set("color", LIGHT)
        elif mode == "fill-alias":
            etree.SubElement(pattern, NS + "start_color", rgb=DARK)
        elif mode == "fill-attribute":
            pattern.set("start_color", DARK)
        else:
            etree.SubElement(font, X14 + "color", rgb=LIGHT)
    _, target = _unresolved(path)
    assert "color" in target.formatting["format_review"]


@pytest.mark.parametrize("kind", ["solid", "none", None])
@pytest.mark.parametrize("back", [{"rgb": DARK}, {"indexed": "64"}])
def test_unused_static_paints_do_not_override_a_legible_cell(tmp_path, kind, back):
    path = tmp_path / "static.xlsx"
    with _edit(path) as (sheet, parts), _paint(sheet, parts, "B6") as (_, pattern):
        if kind != "solid":
            pattern[0].set("rgb", DARK)
            if kind is None:
                del pattern.attrib["patternType"]
            else:
                pattern.set("patternType", kind)
        etree.SubElement(pattern, NS + "bgColor", **back)
    result = parse(path, "pins")
    assert result.completeness.complete
    assert assertions_by_cell(result)["B6"].value == "DIAL-A"
    _stored(path)


@pytest.mark.parametrize(
    "kind,field", [("solid", "bgColor"), ("none", "fgColor"), ("none", "bgColor")]
)
@pytest.mark.parametrize("duplicate", [False, True])
def test_static_pattern_requires_unique_paints_even_for_unused_fields(
    tmp_path, kind, field, duplicate
):
    path = tmp_path / "competing.xlsx"
    with _edit(path) as (sheet, parts), _paint(sheet, parts, "B6") as (_, pattern):
        pattern.set("patternType", kind)
        node = (
            pattern[0] if field == "fgColor" else etree.SubElement(pattern, NS + field, rgb=LIGHT)
        )
        if duplicate:
            etree.SubElement(pattern, NS + field, rgb=DARK)
        else:
            node.set("indexed", "0")
    _, block = _unresolved(path)
    assert "color" in block.formatting["format_review"]


@pytest.mark.parametrize("target", ["font", "foreground", "background", "rich"])
@pytest.mark.parametrize("reverse", [False, True])
def test_rgb_and_index_are_ambiguous_in_both_orders(tmp_path, target, reverse):
    path = tmp_path / "channels.xlsx"
    with _edit(path) as (sheet, parts), _paint(sheet, parts, "B6") as (font, pattern):
        if target == "rich":
            node = _rich_tail(_cell(sheet), "DIAL-A")[0]
        elif target == "font":
            node = font[0]
        else:
            font[0].set("rgb", LIGHT)
            pattern[0].set("rgb", DARK)
            node = pattern[0]
            if target == "background":
                pattern.set("patternType", "darkGray")
                node = etree.SubElement(pattern, NS + "bgColor")
        node.attrib.clear()
        attrs = [("indexed", "0"), ("rgb", LIGHT)]
        node.attrib.update(dict(reversed(attrs) if reverse else attrs))
    _, block = _unresolved(path)
    assert "color" in block.formatting["format_review"]


def _rich_tail(cell, text):
    value = cell.find(NS + "is")
    assert value.findtext(NS + "t") == text
    value[:] = []
    for chunk in (text[:-1], text[-1]):
        run = etree.SubElement(value, NS + "r")
        props = etree.SubElement(run, NS + "rPr")
        etree.SubElement(props, NS + "color", theme="1")
        etree.SubElement(run, NS + "t").text = chunk
    return props


@pytest.mark.parametrize("storage", ["inline", "shared"])
@pytest.mark.parametrize("mode", ["duplicate", "properties", "channels", "clear"])
def test_each_rich_run_has_its_own_unique_color(tmp_path, storage, mode):
    path = tmp_path / "rich.xlsx"
    with _edit(path) as (sheet, parts):
        cell = _cell(sheet)
        props = _rich_tail(cell, "DIAL-A")
        if mode == "duplicate":
            etree.SubElement(props, NS + "color", rgb="FF123456")
        elif mode == "properties":
            props.addnext(deepcopy(props))
        elif mode == "channels":
            props[0].set("indexed", "9")
        if storage == "shared":
            _share(parts, cell)
    if mode == "clear":
        # Orders also review rich text for semantics independently of its color.
        _stored(path)
        [target] = [b for b in parse(path, "pins").source_blocks if b.locator.cells == ("B6",)]
        assert target.raw_text == "DIAL-A"
        assert target.formatting["format_review"] == "effective text requires formatting review"
    else:
        _, target = _unresolved(path)
        assert "color" in target.formatting["format_review"]


@pytest.mark.parametrize("shared", [False, True])
def test_conflicting_run_at_end_of_review_status_cannot_authorize_a_rule(tmp_path, shared):
    folder = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(folder, "Rules") as (sheet, _, parts):
        cell = _cell(sheet, "O2")
        assert cell.findtext(NS + "v") == "CONFIRMED"
        _text(cell, parts, "shared" if shared else "inline", "CONFIRME", "D")
        if shared:
            pool = etree.fromstring(parts["xl/sharedStrings.xml"])
            run = pool[-1][-1]
        else:
            run = cell.find(NS + "is")[-1]
        props = etree.Element(NS + "rPr")
        etree.SubElement(props, NS + "color", theme="1", indexed="9")
        run.insert(0, props)
        if shared:
            parts["xl/sharedStrings.xml"] = etree.tostring(pool)
    _blocked(folder, "Rules", "O2", "color")


@pytest.mark.parametrize("extension", [False, True])
@pytest.mark.parametrize("mode", ["color", "font", "fill", "clear"])
def test_conditional_style_checked_on_the_bounded_range(tmp_path, extension, mode):
    path = tmp_path / "conditional.xlsx"
    with _edit(path) as (sheet, parts):
        if extension:
            _condition(sheet, "x14-format", "B6")
            dxf = sheet.find(".//" + X14 + "dxf")
            dxf[:] = []
        else:
            styles = etree.fromstring(parts[ARC_STYLE])
            dxfs = etree.SubElement(styles, NS + "dxfs", count="1")
            dxf = etree.SubElement(dxfs, NS + "dxf")
            area = etree.SubElement(sheet, NS + "conditionalFormatting", sqref="B6")
            rule = etree.SubElement(area, NS + "cfRule", type="expression", priority="1", dxfId="0")
            etree.SubElement(rule, NS + "formula").text = "TRUE()"
        font = etree.SubElement(dxf, NS + "font")
        etree.SubElement(font, NS + "color", rgb=DARK)
        if mode == "color":
            etree.SubElement(font, NS + "color", rgb=LIGHT)
        elif mode == "font":
            etree.SubElement(etree.SubElement(dxf, NS + "font"), NS + "color", rgb=LIGHT)
        elif mode == "fill":
            fill = etree.SubElement(dxf, NS + "fill")
            for rgb in (LIGHT, DARK):
                pattern = etree.SubElement(fill, NS + "patternFill", patternType="solid")
                etree.SubElement(pattern, NS + "fgColor", rgb=rgb)
        if not extension:
            parts[ARC_STYLE] = etree.tostring(styles)
    if mode == "clear":
        assert parse(path, "pins").completeness.complete
        _stored(path)
    else:
        _, target = _unresolved(path)
        assert "conditional" in target.formatting["format_review"]


@pytest.mark.parametrize("mode", ["slot", "color", "system", "transform", "unused"])
def test_ambiguous_theme_color_only_affects_cells_that_use_it(tmp_path, mode):
    path = tmp_path / "theme.xlsx"
    with _edit(path) as (sheet, parts), _paint(sheet, parts, "B6") as (font, _):
        if mode != "unused":
            font[0].attrib.clear()
            font[0].set("theme", "4")
        theme = etree.fromstring(parts[ARC_THEME])
        slot = theme.find(f".//{DRAW}clrScheme/{DRAW}accent1")
        slot[0].set("val", "000000")
        if mode == "slot":
            other = deepcopy(slot)
            other[0].set("val", "FFFFFF")
            slot.addnext(other)
        elif mode == "system":
            etree.SubElement(slot, DRAW + "sysClr", val="window", lastClr="FFFFFF")
        elif mode == "transform":
            etree.SubElement(slot[0], DRAW + "tint", val="0")
        else:
            etree.SubElement(slot, DRAW + "srgbClr", val="FFFFFF")
        parts[ARC_THEME] = etree.tostring(theme)
    if mode == "unused":
        assert parse(path, "pins").completeness.complete
        _stored(path)
    else:
        _unresolved(path)


@pytest.mark.parametrize("mode", ["root", "palette", "entry", "table", "index", "reference"])
def test_competing_style_indexes_cannot_supply_a_native_color(tmp_path, mode):
    path = tmp_path / "indexes.xlsx"
    with _edit(path) as (sheet, parts), _paint(sheet, parts, "B6") as (font, pattern):
        styles = font.getroottree().getroot()
        if mode == "root":
            styles.tag = NS + "fonts"
        elif mode in {"palette", "entry"}:
            font[0].attrib.clear()
            font[0].set("indexed", "0")
            palette = styles.find(f"{NS}colors/{NS}indexedColors")
            if mode == "palette":
                other = deepcopy(palette)
                other[0].set("rgb", LIGHT)
                palette.addprevious(other)
            else:
                palette[0].set("rgb", LIGHT)
                etree.SubElement(palette[0], NS + "rgb").text = DARK
        elif mode == "table":
            other = deepcopy(font.getparent())
            other.tag = X14 + "fonts"
            other[-1][0].set("rgb", LIGHT)
            font.getparent().addnext(other)
        elif mode == "index":
            other = deepcopy(pattern.getparent())
            other.tag = X14 + "fill"
            other[0][0].set("rgb", DARK)
            pattern.getparent().addprevious(other)
        else:
            etree.SubElement(styles.find(NS + "cellXfs")[-1], NS + "fontId").text = "2"
    _rejected(path)


@pytest.mark.parametrize("mode", ["duplicate-font", "duplicate-fill"])
def test_service_refuses_release_of_an_obscured_status(tmp_path, site, mode):
    folder = copytree(ANCHORS, tmp_path / "knowledge")
    with _native_sheet(folder, "Rules") as (sheet, _, parts):
        _duplicate(sheet, parts, "O2", mode)
    draft = site.request(
        "POST", "/knowledge/imports", 201, key="draft", files=knowledge_files(tmp_path)
    )
    assert not draft["releasable"]
    assert any(i["resolution_target"] == "Rules!O2" for i in draft["issues"])
    command = dict(
        import_id=draft["import_id"],
        knowledge_snapshot_id=draft["snapshot_id"],
        reason="Check original review status",
    )
    site.post("/knowledge/releases", "release", command, 409)
    [entry] = site.get("/knowledge/imports")["imports"]
    assert entry["released_import_id"] is None


@pytest.mark.parametrize(
    "mode", ["duplicate-font", "duplicate-fill", "clear", "xf-font", "xf-fill", "xf-dark"]
)
def test_service_checks_the_original_location_before_signature(tmp_path, site, release, mode):
    from pathlib import Path

    from tests.http_cases import create
    from tests.integration.test_export_api import approve_request
    from tests.integration.test_link_policy_intake import _post
    from tests.integration.test_native_order_policy import _deny_unreadable_source
    from tests.integration.test_native_profiles_http import scoped_trial

    docs = scoped_trial(tmp_path)
    path = Path(docs[1].original_path)
    with _edit(path, path) as (sheet, parts):
        if mode.startswith("xf-"):
            from tests.integration.test_xf_visibility import _saved_style

            _saved_style(sheet, parts, "D4", mode.removeprefix("xf-"))
        else:
            _duplicate(sheet, parts, "D4", mode)
    site.runner.repo.install(release)
    create(site, release.snapshot_id)
    _post(site, docs, "source", generation=0)
    preview = site.get("/orders/TRIAL/imports/IN-1")
    run = site.post(
        "/orders/TRIAL/runs",
        "check",
        dict(
            expected_generation=1,
            expected_decision_revision_id=None,
            knowledge_snapshot_id=release.snapshot_id,
        ),
        202,
    )
    result = site.drain(run["run_id"])
    revision = result["result_revision_id"]
    info = site.get("/decisions/" + revision)
    order = site.runner.repo.evidence(revision).order
    [location] = [
        b for b in order.source_blocks if b.locator.sheet == "logic" and b.locator.cells == ("D4",)
    ]
    assert location.raw_text == "roof"
    if mode in {"clear", "xf-dark"}:
        assert preview["complete"] and result["status"] == "SUCCEEDED"
        assert approve_request(site, info)["validation_hash"] == info["validation_hash"]
    else:
        assert not preview["complete"] and result["status"] == "WAITING_REVIEW"
        assert "PARSE_INCOMPLETE" in {i["code"] for i in preview["issues"]}
        assert location.effective_status == "UNRESOLVED"
        _deny_unreadable_source(site, info)
