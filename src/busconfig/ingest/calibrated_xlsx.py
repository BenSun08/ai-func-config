"""Bounded original cells and drawing anchors, before assigning any business semantics."""

from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO

from lxml import etree
from openpyxl import load_workbook
from openpyxl.cell.rich_text import CellRichText
from openpyxl.packaging.relationship import get_dependents, get_rels_path
from openpyxl.utils import coordinate_to_tuple, get_column_letter
from openpyxl.worksheet._reader import WorkSheetParser
from openpyxl.worksheet.formula import ArrayFormula, DataTableFormula
from openpyxl.xml.constants import DRAWING_NS, REL_NS, SHEET_DRAWING_NS, SHEET_MAIN_NS

from busconfig.domain.contracts import ArchiveLimits
from busconfig.ingest.file_guard import ArchiveGuardError, read_guarded_archive
from busconfig.ingest.passive_ooxml import check_passive
from busconfig.ingest.xlsx_native import OrderSheet
from busconfig.ingest.xlsx_parser import _decode_errors, _order_sheets

_XDR = f"{{{SHEET_DRAWING_NS}}}"
_XL = f"{{{SHEET_MAIN_NS}}}"
type Position = tuple[int, int]


def address(row, column):
    return f"{get_column_letter(column)}{row}"


@dataclass(frozen=True)
class Cell:
    value: object = None
    kind: str = "n"

    @property
    def text(self):
        if isinstance(self.value, ArrayFormula):
            return self.value.text or ""
        if isinstance(self.value, DataTableFormula) or self.value is None:
            return ""
        return str(self.value)


@dataclass
class Grid:
    sheet: str
    ignored: list[str]
    cells: dict[Position, Cell]
    merges: dict[Position, tuple[Position, str]]
    markers: OrderSheet
    formulas: dict[Position, str]
    images: dict[Position, list[dict]]
    caches: set[Position]

    def cell(self, pos):
        return self.cells.get(pos, Cell())

    def problem(self, pos):
        row, col = pos
        cell = self.cell(pos)
        if row in self.markers.hidden_rows or col in self.markers.hidden_columns:
            return "hidden"
        if pos in self.formulas or pos in self.caches or cell.kind == "f":
            return "formula"
        if pos in self.markers.marked:
            return self.markers.marked[pos]
        if isinstance(cell.value, CellRichText):
            return "rich text"
        if cell.kind in {"e", "d"}:
            return "unsupported scalar"
        if pos in self.images:
            return "image"
        return None


def _related(entries, relation, expected):
    link = entries.get(relation)
    if not link or link.Type != f"{REL_NS}/{expected}":
        raise ValueError("Invalid drawing reference")
    return link.target


def _corner(anchor, tag):
    [marker] = anchor.findall(_XDR + tag)
    [row] = marker.findall(_XDR + "row")
    [col] = marker.findall(_XDR + "col")
    position = int(row.text) + 1, int(col.text) + 1
    if not 1 <= position[0] <= 1048576 or not 1 <= position[1] <= 16384:
        raise ValueError("Invalid image anchor")
    return position


def _images(archive, sheet, drawing, limits):
    # Never invoke an image codec or let the workbook reader discard an unsupported shape.
    links = get_dependents(archive, get_rels_path(sheet)).to_dict()
    path = _related(links, drawing, "drawing")
    pictures = get_dependents(archive, get_rels_path(path)).to_dict()
    root = etree.fromstring(archive.read(path), etree.XMLParser(resolve_entities=False))
    if root.tag != _XDR + "wsDr" or not 1 <= len(root) <= 2048:
        raise ValueError("Missing drawing contents")
    hashes = {}
    positions = {}
    remaining = limits.max_worksheet_cells
    for anchor in root:
        if anchor.tag not in {_XDR + "oneCellAnchor", _XDR + "twoCellAnchor"}:
            raise ValueError("An image needs a cell anchor")
        start = _corner(anchor, "from")
        placement = {"anchor": address(*start)}
        end = start
        if anchor.tag == _XDR + "twoCellAnchor":
            end = _corner(anchor, "to")
            placement["range"] = f"{address(*start)}:{address(*end)}"
        elif anchor.findall(_XDR + "to"):
            raise ValueError("Conflicting drawing anchors")
        # Include both boundary cells conservatively. Count repeated coverage
        # before allocating any entries, even for many overlapping pictures.
        height, width = end[0] - start[0] + 1, end[1] - start[1] + 1
        if height <= 0 or width <= 0 or height * width > remaining:
            raise ValueError("Invalid drawing extent")
        remaining -= height * width
        [picture] = anchor.findall(_XDR + "pic")
        [blip] = picture.iter(f"{{{DRAWING_NS}}}blip")
        relation = blip.get(f"{{{REL_NS}}}embed")
        image = _related(pictures, relation, "image")
        if image not in hashes:
            hashes[image] = "sha256:" + sha256(archive.read(image)).hexdigest()
        placement["digest"] = hashes[image]
        for row in range(start[0], end[0] + 1):
            for col in range(start[1], end[1] + 1):
                positions.setdefault((row, col), []).append(placement)
    return positions


def _grid(book, sheet, ignored, markers, formulas, limits):
    if sheet.sheet_state != "visible" or markers.linked or markers.table_regions:
        raise ValueError("Unsupported worksheet")
    cells, merges = {}, {}
    # Use the same parser as the editable reader, without dimensions, image decoding,
    # hyperlink hydration or the loss of merged followers.
    with sheet._get_source() as stream:
        parser = WorkSheetParser(
            stream,
            sheet._shared_strings,
            epoch=book.epoch,
            date_formats=book._date_formats,
            timedelta_formats=book._timedelta_formats,
            rich_text=True,
        )
        for number, row in parser.parse():
            for item in row:
                if item["value"] is not None:
                    cells[number, item["column"]] = Cell(item["value"], item["data_type"])
        if parser.merged_cells:
            for region in parser.merged_cells.mergeCell:
                for pos in region.cells:
                    merges[pos] = ((region.min_row, region.min_col), str(region))

    caches, images = set(), {}
    with sheet._get_source() as stream:
        for _, item in etree.iterparse(stream, resolve_entities=False, no_network=True):
            if item.tag == _XL + "drawing":
                if images or item.getparent().getparent() is not None:
                    raise ValueError("Ambiguous drawing")
                images = _images(
                    book._archive, sheet._worksheet_path, item.get(f"{{{REL_NS}}}id"), limits
                )
            if item.tag == _XL + "c" and item.get("t") == "str":
                # The scalar reader recasts this cached result as ordinary text.
                caches.add(coordinate_to_tuple(item.get("r")))
            item.clear()
            while item.getprevious() is not None:
                del item.getparent()[0]
    return Grid(sheet.title, ignored, cells, merges, markers, formulas, images, caches)


def read_grid(source, *, limits=ArchiveLimits()):
    data = read_guarded_archive(source, limits)
    check_passive(data, limits)
    with _decode_errors(limits):
        markers, owners = _order_sheets(data, limits, dense_rows=True)
        with closing(
            load_workbook(BytesIO(data), read_only=True, keep_links=False, rich_text=True)
        ) as book:
            ignored = [name for name in book.sheetnames if name == "填表说明"]
            names = [name for name in book.sheetnames if name not in ignored]
            if len(names) != 1 or names[0] not in markers:
                raise ArchiveGuardError("NATIVE_WORKSHEETS", limits)
            name = names[0]
            return _grid(book, book[name], ignored, markers[name], owners[name], limits)
