"""Bind worksheet table references and locate display changes the scalar reader omits."""

import re
from dataclasses import dataclass

from lxml import etree
from openpyxl.packaging.relationship import get_dependents, get_rels_path
from openpyxl.worksheet.cell_range import CellRange
from openpyxl.worksheet.table import Table
from openpyxl.xml.constants import PKG_REL_NS, REL_NS, SHEET_MAIN_NS

from busconfig.ingest.file_guard import ArchiveGuardError
from busconfig.ingest.xlsx_parts import _document

_NS = f"{{{SHEET_MAIN_NS}}}"
_ID = f"{{{REL_NS}}}id"
_CELL = r"\$?[A-Za-z]{1,3}\$?[1-9][0-9]{0,6}"
_REF = re.compile(rf"{_CELL}(?::{_CELL})?")
_TABLE_CHILDREN = {
    _NS + name for name in ("autoFilter", "sortState", "tableColumns", "tableStyleInfo", "extLst")
}
_COLUMN_CHILDREN = {
    _NS + name for name in ("calculatedColumnFormula", "totalsRowFormula", "xmlColumnPr", "extLst")
}
TABLE_TAGS = ("{*}tableParts", "{*}tablePart")
TABLE_REVIEW = "table style requires review"


def _integer(value):
    if not re.fullmatch(r"[0-9]+", value or ""):
        raise ValueError("invalid table index")
    number = int(value)
    if number > 4294967295:
        raise ValueError("invalid table index")
    return number


@dataclass(frozen=True)
class SheetTables:
    ids: frozenset[str]
    regions: tuple[tuple[CellRange, str], ...]

    def checked_items(self, items):
        """Match every native tablePart once, before the editable reader dereferences it."""
        found = set()
        seen = False
        for item in items:
            if item.tag == _NS + "tablePart":
                key = item.get(_ID)
                if (
                    item.getparent().tag != _NS + "tableParts"
                    or key not in self.ids
                    or key in found
                    or "id" in item.attrib
                    or len(item)
                ):
                    raise ValueError("invalid table part")
                found.add(key)
            elif item.tag == _NS + "tableParts":
                if (
                    seen
                    or item.getparent().tag != _NS + "worksheet"
                    or item.getparent().getparent() is not None
                    or _integer(item.get("count", str(len(found)))) != len(found)
                ):
                    raise ValueError("invalid table collection")
                seen = True
            elif item.tag.endswith(("tablePart", "tableParts")):
                raise ValueError("unsupported table namespace")
            else:
                yield item
        if found != self.ids:
            raise ValueError("missing table reference")


def _bounds(address):
    if not _REF.fullmatch(address or ""):
        raise ValueError("invalid table range")
    region = CellRange(address)
    if region.max_col > 16384:
        raise ValueError("invalid table column")
    return region


def _regions(table, area, columns):
    # defaultTableStyle is the default for new tables. Neither an absent
    # style nor stripe switches alone assign a named style to an existing table.
    header = _integer(table.get("headerRowCount", "1"))
    totals = _integer(table.get("totalsRowCount", "0"))
    if max(header, totals) > 1 or header + totals > area.max_row - area.min_row + 1:
        raise ValueError("invalid table row counts")
    style = table.find(_NS + "tableStyleInfo")
    if style is not None and (len(style) or (style.text or "").strip()):
        raise ValueError("ambiguous table style")
    if (
        (style is not None and style.get("name"))
        or "tableBorderDxfId" in table.attrib
        or table.find(_NS + "extLst/*") is not None
    ):
        yield area, table.get("ref")
        return

    # A band or individual column can still have an explicit differential
    # format or named cell style. Do not extend it to neighbouring evidence.
    first, last = area.min_row, area.max_row
    for band, start, end in (
        ("headerRow", first, first + header - 1),
        ("data", first + header, last - totals),
        ("totalsRow", last - totals + 1, last),
    ):
        if start > end:
            continue
        keys = {band + "DxfId", band + "CellStyle", band + "BorderDxfId"}
        if keys.intersection(table.attrib):
            region = CellRange(
                min_col=area.min_col, max_col=area.max_col, min_row=start, max_row=end
            )
            yield region, region.coord
            continue
        for col, node in enumerate(columns, area.min_col):
            if keys.intersection(node.attrib) or node.find(_NS + "extLst/*") is not None:
                region = CellRange(min_col=col, max_col=col, min_row=start, max_row=end)
                yield region, region.coord


def _check_children(parent, allowed):
    # The editable reader will also accept some attributes as nested elements
    # and keep only the last of two competing definitions.
    seen = set()
    for node in parent:
        if node.tag not in allowed or node.tag in seen:
            raise ValueError("ambiguous table metadata")
        seen.add(node.tag)


def _columns(table, area):
    _check_children(table, _TABLE_CHILDREN)
    for node in table:
        if "ref" in node.attrib and not area.issuperset(_bounds(node.get("ref"))):
            raise ValueError("range outside table")
    columns = table.find(_NS + "tableColumns")
    width = area.max_col - area.min_col + 1
    if (
        columns is None
        or len(columns) != width
        or _integer(columns.get("count", str(width))) != width
    ):
        raise ValueError("table columns disagree with range")
    ids, names = set(), set()
    for column in columns:
        key = _integer(column.get("id"))
        name = column.get("name", "").casefold()
        if column.tag != _NS + "tableColumn" or not key or key in ids or not name or name in names:
            raise ValueError("ambiguous table column")
        _check_children(column, _COLUMN_CHILDREN)
        ids.add(key)
        names.add(name)
    return columns


def _disjoint(areas):
    # Each column has already consumed a metadata entry. Never enumerate table rows.
    last = {}
    for area in sorted(areas, key=lambda r: r.min_row):
        for col in range(area.min_col, area.max_col + 1):
            if last.get(col, 0) >= area.min_row:
                raise ValueError("overlapping tables")
            last[col] = area.max_row


def _table_links(reader, member, limits):
    if member not in reader.valid_files:
        return
    native = _document(reader, member, f"{{{PKG_REL_NS}}}Relationships", limits)
    # Empty relationship lists and unrelated links, including ordinary external
    # hyperlinks, do not introduce any tables. Never follow a URI.
    if not any(node.get("Type") == Table._rel_type for node in native):
        return
    links = get_dependents(reader.archive, member).to_dict()
    if len(native) != len(links):
        raise ValueError("ambiguous table relationship")
    for node in native:
        if node.get("Type") != Table._rel_type:
            continue
        key, target = node.get("Id"), node.get("Target")
        link = links.get(key)
        if (
            node.tag != f"{{{PKG_REL_NS}}}Relationship"
            or not key
            or not target
            or target.startswith("//")
            or any(char in target for char in ":?#%\\")
            or link is None
            or link.Type != Table._rel_type
            or link.TargetMode not in (None, "Internal")
        ):
            raise ValueError("invalid table relationship")
        yield key, link.target


def _read_table(archive, target, budget, limits):
    # Count actual XML nodes as they arrive. A declared count is not a work bound.
    with archive.open(target) as stream:
        nodes = etree.iterparse(
            stream,
            events=("start",),
            resolve_entities=False,
            no_network=True,
            remove_comments=True,
            remove_pis=True,
        )
        for _ in nodes:
            budget -= 1
            if budget < 0:
                raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", limits, target)
        return nodes.root, budget


def workbook_tables(reader, limits):
    """Resolve internal parts once per package, including relative and relocated targets."""
    defaults = {d.Extension.lower(): d.ContentType for d in reader.package.Default}
    overrides = {d.PartName[1:]: d.ContentType for d in reader.package.Override}
    declared = {
        name
        for name in set(reader.valid_files) | overrides.keys()
        if overrides.get(name, defaults.get(name.rpartition(".")[2].lower())) == Table.mime_type
    }
    budget = limits.max_worksheet_cells
    ids, names = set(), set()
    sheets = {}
    for sheet in reader.wb.worksheets:
        source = get_rels_path(sheet._worksheet_path)
        references, areas, regions = set(), [], []
        for key, target in _table_links(reader, source, limits):
            if target not in declared or target not in reader.valid_files:
                raise ValueError("invalid table target")
            declared.remove(target)
            references.add(key)
            table, budget = _read_table(reader.archive, target, budget, limits)
            number = _integer(table.get("id"))
            name = table.get("displayName", "").casefold()
            aliases = {name, table.get("name", name).casefold()}
            if (
                table.tag != _NS + "table"
                or not number
                or number in ids
                or "" in aliases
                or aliases & names
            ):
                raise ValueError("ambiguous table identity")
            ids.add(number)
            names.update(aliases)
            area = _bounds(table.get("ref"))
            columns = _columns(table, area)
            # Rehearse the editable reader's metadata projection in strict
            # readback too. It uppercases the coordinate but must not retarget it.
            if Table.from_tree(table).ref != table.get("ref").upper():
                raise ValueError("table range changed during decoding")
            areas.append(area)
            for change in _regions(table, area, columns):
                budget -= 1
                if budget < 0:
                    raise ArchiveGuardError("XLSX_WORKSHEET_LIMIT", limits, target)
                regions.append(change)
        _disjoint(areas)
        sheets[sheet.title] = SheetTables(frozenset(references), tuple(regions))
    if declared:
        raise ValueError("unbound table part")
    return sheets
