"""Read the same workbook parts as declared by the package and the native sheet list."""

from contextlib import closing
from copy import deepcopy
from shutil import copytree

import pytest
from lxml import etree
from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.xml.constants import (
    ARC_CONTENT_TYPES,
    ARC_ROOT_RELS,
    ARC_SHARED_STRINGS,
    ARC_STYLE,
    ARC_WORKBOOK,
    ARC_WORKBOOK_RELS,
    CHARTSHEET_TYPE,
    REL_NS,
    XLSX,
)

from busconfig.domain.contracts import ArchiveLimits
from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parser import check_worksheet_work
from busconfig.knowledge.snapshots import compile_knowledge
from tests.integration.test_native_format import _style
from tests.integration.test_native_order_markers import NS, PINS, _cell, _edit, _share, _stored
from tests.integration.test_xlsx_parser import assertions_by_cell, parse
from tests.unit.test_knowledge_visibility import ANCHORS, _inputs, _native_sheet


def _relation(rels, name):
    return next(r for r in rels if r.get("Type") == f"{REL_NS}/{name}")


def _override(types, part):
    return next(t for t in types if t.get("PartName") == f"/{part}")


def _reject(path):
    original = path.read_bytes()
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
        parse(path, "pins")
    for strict in (True, False):
        with pytest.raises(ArchiveGuardError, match="INVALID_XLSX"):
            _stored(path, require_visible=strict)
    limits = ArchiveLimits(max_worksheet_cells=1000)
    with pytest.raises(ArchiveGuardError, match="INVALID_XLSX") as rejected:
        check_worksheet_work(original, limits, dense_rows=True)
    assert rejected.value.limits == limits
    assert path.read_bytes() == original


@pytest.mark.parametrize("kind", ["sharedStrings", "styles"])
def test_relationship_and_decoder_must_not_disagree_on_current_endpoint(tmp_path, kind):
    path = tmp_path / "pins.xlsx"
    with _edit(path) as (sheet, parts):
        cell = _cell(sheet)
        if kind == "sharedStrings":
            _share(parts, cell)
            other = parts[ARC_SHARED_STRINGS].replace(b"DIAL-A", b"DIAL-B")
        else:
            cell.set("s", _style(parts, "literal"))
            other = parts[ARC_STYLE]
            styles = etree.fromstring(other)
            styles.find(NS + "numFmts")[-1].set("formatCode", "0;0;0;@")
            parts[ARC_STYLE] = etree.tostring(styles)
        rels = etree.fromstring(parts[ARC_WORKBOOK_RELS])
        _relation(rels, kind).set("Target", "display.xml")
        parts[ARC_WORKBOOK_RELS] = etree.tostring(rels)
        parts["xl/display.xml"] = other
    _reject(path)


@pytest.mark.parametrize(
    "case",
    [
        "wrong-main",
        "two-mains",
        "missing-main",
        "conflicting-main-type",
        "wrong-worksheet-type",
        "chartsheet-label",
        "duplicate-worksheet",
        "unlisted-worksheet",
        "unused-worksheet-link",
        "missing-styles",
        "wrong-styles-type",
        "relocated-styles",
        "duplicate-styles",
        "duplicate-strings",
        "two-string-targets",
        "missing-string-link",
        "unreadable-strings",
        "external-styles",
    ],
)
def test_all_native_views_require_one_matching_part_per_role(tmp_path, case):
    path = tmp_path / "parts.xlsx"
    with _edit(path) as (sheet, parts):
        _share(parts, _cell(sheet))
        types = etree.fromstring(parts[ARC_CONTENT_TYPES])
        root = etree.fromstring(parts[ARC_ROOT_RELS])
        main = _relation(root, "officeDocument")
        rels = etree.fromstring(parts[ARC_WORKBOOK_RELS])
        worksheet = _relation(rels, "worksheet")
        content = _override(types, "xl/worksheets/sheet1.xml")
        styles = _relation(rels, "styles")
        strings = _relation(rels, "sharedStrings")
        if case == "wrong-main":
            main.set("Target", "xl/another.xml")
        elif case == "two-mains":
            root.append(deepcopy(main))
            root[-1].set("Id", "another")
        elif case == "missing-main":
            root.remove(main)
        elif case == "conflicting-main-type":
            types.append(deepcopy(_override(types, ARC_WORKBOOK)))
            types[-1].set("ContentType", "application/xml")
        elif case == "wrong-worksheet-type":
            content.set("ContentType", CHARTSHEET_TYPE)
        elif case == "chartsheet-label":
            worksheet.set("Type", f"{REL_NS}/chartsheet")
            content.set("ContentType", CHARTSHEET_TYPE)
        elif case == "duplicate-worksheet":
            rels.append(deepcopy(worksheet))
            rels[-1].set("Id", "another")
        elif case in {"unlisted-worksheet", "unused-worksheet-link"}:
            types.append(deepcopy(content))
            types[-1].set("PartName", "/xl/worksheets/another.xml")
            parts["xl/worksheets/another.xml"] = parts["xl/worksheets/sheet1.xml"]
            if case == "unused-worksheet-link":
                rels.append(deepcopy(worksheet))
                rels[-1].set("Id", "another")
                rels[-1].set("Target", "/xl/worksheets/another.xml")
        elif case == "missing-styles":
            rels.remove(styles)
        elif case == "wrong-styles-type":
            _override(types, ARC_STYLE).set("ContentType", "application/xml")
        elif case == "relocated-styles":
            styles.set("Target", "other.xml")
            _override(types, ARC_STYLE).set("PartName", "/xl/other.xml")
            parts["xl/other.xml"] = parts.pop(ARC_STYLE)
        elif case == "duplicate-styles":
            types.append(deepcopy(_override(types, ARC_STYLE)))
        elif case == "duplicate-strings":
            types.append(deepcopy(_override(types, ARC_SHARED_STRINGS)))
            types[-1].set("PartName", "/xl/alternate.xml")
            parts["xl/alternate.xml"] = parts[ARC_SHARED_STRINGS].replace(b"DIAL-A", b"DIAL-B")
        elif case == "two-string-targets":
            rels.append(deepcopy(strings))
            rels[-1].set("Id", "another")
        elif case == "missing-string-link":
            rels.remove(strings)
        elif case == "unreadable-strings":
            table = etree.fromstring(parts[ARC_SHARED_STRINGS])
            table.tag = NS + "wrongTable"
            parts[ARC_SHARED_STRINGS] = etree.tostring(table)
        elif case == "external-styles":
            styles.set("TargetMode", "External")
        parts[ARC_CONTENT_TYPES] = etree.tostring(types)
        parts[ARC_ROOT_RELS] = etree.tostring(root)
        parts[ARC_WORKBOOK_RELS] = etree.tostring(rels)
    _reject(path)


@pytest.mark.parametrize(
    "case", ["sharedStrings", "styles", "duplicate-name", "duplicate-target", "wrong-type"]
)
@pytest.mark.parametrize("title", ["Rules", "ConfigAttributes"])
def test_authoring_cannot_publish_from_competing_native_parts(tmp_path, case, title):
    bundle = copytree(ANCHORS, tmp_path / "input")
    with _native_sheet(bundle, title) as (_, ns, parts):
        if case in {"sharedStrings", "styles"}:
            rels = etree.fromstring(parts[ARC_WORKBOOK_RELS])
            _relation(rels, case).set("Target", "/xl/another.xml")
            parts["xl/another.xml"] = parts[f"xl/{case}.xml"]
            parts[ARC_WORKBOOK_RELS] = etree.tostring(rels)
        elif case == "wrong-type":
            types = etree.fromstring(parts[ARC_CONTENT_TYPES])
            _override(types, "xl/worksheets/sheet2.xml").set("ContentType", CHARTSHEET_TYPE)
            parts[ARC_CONTENT_TYPES] = etree.tostring(types)
        else:
            workbook = etree.fromstring(parts[ARC_WORKBOOK])
            display, source = workbook.find(ns + "sheets")[:2]
            key = "name" if case == "duplicate-name" else f"{{{REL_NS}}}id"
            display.set(key, source.get(key))
            parts[ARC_WORKBOOK] = etree.tostring(workbook)
    result = compile_knowledge(_inputs(bundle), directory=bundle)
    assert any(i.code == "INVALID_XLSX" and i.severity == "BLOCKING" for i in result.issues)
    with pytest.raises(ValueError, match="KNOWLEDGE_PUBLICATION_BLOCKED"):
        result.validated_snapshot()


def test_default_workbook_and_consistently_relocated_strings_are_readable(tmp_path):
    path = tmp_path / "relocated.xlsx"
    with _edit(path) as (sheet, parts):
        _share(parts, _cell(sheet))
        types = etree.fromstring(parts[ARC_CONTENT_TYPES])
        types.remove(_override(types, ARC_WORKBOOK))
        next(d for d in types if d.get("Extension") == "xml").set("ContentType", XLSX)
        _override(types, ARC_SHARED_STRINGS).set("PartName", "/xl/strings.xml")
        parts[ARC_CONTENT_TYPES] = etree.tostring(types)
        rels = etree.fromstring(parts[ARC_WORKBOOK_RELS])
        _relation(rels, "sharedStrings").set("Target", "/xl/strings.xml")
        _relation(rels, "worksheet").set("Target", "worksheets/sheet1.xml")
        parts[ARC_WORKBOOK_RELS] = etree.tostring(rels)
        parts["xl/strings.xml"] = parts.pop(ARC_SHARED_STRINGS)
    result = parse(path, "pins")
    assert result.completeness.complete
    assert assertions_by_cell(result)["B6"].value == "DIAL-A"
    _stored(path)
    check_worksheet_work(path.read_bytes(), ArchiveLimits(), dense_rows=True)


def test_optional_tables_can_be_absent_together(tmp_path):
    path = tmp_path / "plain.xlsx"
    with closing(Workbook()) as book:
        book.active["A1"] = "No style or shared string references"
        book.save(path)
    with _edit(path, path) as (_, parts):
        types = etree.fromstring(parts[ARC_CONTENT_TYPES])
        types.remove(_override(types, ARC_STYLE))
        parts[ARC_CONTENT_TYPES] = etree.tostring(types)
        rels = etree.fromstring(parts[ARC_WORKBOOK_RELS])
        rels.remove(_relation(rels, "styles"))
        parts[ARC_WORKBOOK_RELS] = etree.tostring(rels)
        del parts[ARC_STYLE]
    _stored(path)
    check_worksheet_work(path.read_bytes(), ArchiveLimits(), dense_rows=True)


def test_real_chart_sheet_is_preserved_as_unmapped(tmp_path):
    path = tmp_path / "chart.xlsx"
    with closing(load_workbook(PINS)) as book:
        chart = BarChart()
        chart.add_data(Reference(book.active, min_col=1, min_row=6, max_row=7))
        book.create_chartsheet("Overview").add_chart(chart)
        book.save(path)
    result = parse(path, "pins")
    assert "Overview" in result.completeness.unsupported_regions
    assert assertions_by_cell(result)["B6"].value == "DIAL-A"
    _stored(path)
    check_worksheet_work(path.read_bytes(), ArchiveLimits(), dense_rows=True)
