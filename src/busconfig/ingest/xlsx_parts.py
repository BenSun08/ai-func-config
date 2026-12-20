"""Bind the workbook reader's part choices to native package declarations."""

from lxml import etree
from openpyxl.packaging.relationship import get_dependents, get_rels_path
from openpyxl.reader.excel import ExcelReader
from openpyxl.xml.constants import (
    ARC_CONTENT_TYPES,
    ARC_ROOT_RELS,
    ARC_STYLE,
    ARC_THEME,
    CHARTSHEET_TYPE,
    CONTYPES_NS,
    DRAWING_NS,
    PKG_REL_NS,
    REL_NS,
    SHARED_STRINGS,
    SHEET_MAIN_NS,
    STYLES_TYPE,
    THEME_TYPE,
    WORKSHEET_TYPE,
    XLSM,
    XLSX,
    XLTM,
    XLTX,
)

from busconfig.domain.contracts import ArchiveLimits
from busconfig.ingest.file_guard import ArchiveGuardError

_NS = f"{{{SHEET_MAIN_NS}}}"
_WORKSHEET = f"{REL_NS}/worksheet"
_CHARTSHEET = f"{REL_NS}/chartsheet"
_PART_TYPES = {
    _WORKSHEET: WORKSHEET_TYPE,
    _CHARTSHEET: CHARTSHEET_TYPE,
    f"{REL_NS}/styles": STYLES_TYPE,
    f"{REL_NS}/theme": THEME_TYPE,
    f"{REL_NS}/sharedStrings": SHARED_STRINGS,
}


def _document(reader, member, root, limits):
    document = etree.fromstring(
        reader.archive.read(member),
        parser=etree.XMLParser(resolve_entities=False, no_network=True, remove_comments=True),
    )
    if document.tag != root:
        raise ArchiveGuardError("INVALID_XLSX", limits, member)
    return document


def _read_package(reader, limits):
    manifest = _document(reader, ARC_CONTENT_TYPES, f"{{{CONTYPES_NS}}}Types", limits)
    reader.read_manifest()
    package = reader.package
    declarations = (*package.Override, *package.Default)
    defaults = {d.Extension.lower(): d.ContentType for d in package.Default}
    overrides = {p.PartName[1:]: p.ContentType for p in package.Override}
    supported = {f"{{{CONTYPES_NS}}}Default", f"{{{CONTYPES_NS}}}Override"}
    if (
        any(node.tag not in supported for node in manifest)
        or len(manifest) != len(declarations)
        or len(overrides) != len(package.Override)
        or len(defaults) != len(package.Default)
        or any(not p.PartName.startswith("/") for p in package.Override)
        or sum(p.ContentType == XLSX for p in declarations) != 1
        or any(p.ContentType in {XLSM, XLTM, XLTX} for p in declarations)
    ):
        raise ArchiveGuardError("INVALID_XLSX", limits, ARC_CONTENT_TYPES)

    # Some authoring tools declare the main type as the XML default. Overrides
    # still take precedence for the other parts in those packages.
    declared = {}
    for path in set(reader.valid_files) | overrides.keys():
        if path == ARC_CONTENT_TYPES:
            continue
        content = overrides.get(path, defaults.get(path.rpartition(".")[2].lower()))
        if content == XLSX or content in _PART_TYPES.values():
            declared[path] = content
    return declared


def _relationships(reader, member, limits):
    root = _document(reader, member, f"{{{PKG_REL_NS}}}Relationships", limits)
    links = get_dependents(reader.archive, member)
    by_id = links.to_dict()
    if (
        not links
        or len(root) != len(by_id)
        or any(
            node.tag != f"{{{PKG_REL_NS}}}Relationship"
            or not node.get("Id")
            or not node.get("Target")
            or not node.get("Type")
            for node in root
        )
    ):
        raise ArchiveGuardError("INVALID_XLSX", limits, member)
    return by_id


def _check_root(reader, path, tag, limits, namespace=SHEET_MAIN_NS):
    # Only the root is needed here. Leave large string and style tables streamed.
    with reader.archive.open(path) as stream:
        events = etree.iterparse(stream, events=("start",), resolve_entities=False, no_network=True)
        _, root = next(events, (None, None))
        if root is None or root.tag != f"{{{namespace}}}{tag}":
            raise ArchiveGuardError("INVALID_XLSX", limits, path)


def _workbook_links(reader, workbook, limits):
    root = _relationships(reader, ARC_ROOT_RELS, limits)
    mains = [r for r in root.values() if r.Type == f"{REL_NS}/officeDocument"]
    if (
        len(mains) != 1
        or mains[0].target != workbook
        or mains[0].TargetMode not in (None, "Internal")
    ):
        raise ArchiveGuardError("INVALID_XLSX", limits, ARC_ROOT_RELS)

    member = get_rels_path(workbook)
    links = _relationships(reader, member, limits)
    related = {workbook: XLSX}
    for link in links.values():
        if link.Type not in _PART_TYPES:
            continue
        if link.TargetMode not in (None, "Internal") or link.target in related:
            raise ArchiveGuardError("INVALID_XLSX", limits, member)
        related[link.target] = _PART_TYPES[link.Type]
    return links, related


def worksheet_parts(reader: ExcelReader, limits: ArchiveLimits):
    """Require matching manifest, relationship and reader inventories for both import paths."""
    declared = _read_package(reader, limits)
    reader.read_workbook()
    workbook = reader.parser.workbook_part_name
    links, related = _workbook_links(reader, workbook, limits)
    if declared != related:
        raise ArchiveGuardError("INVALID_XLSX", limits, ARC_CONTENT_TYPES)

    # The reader uses fixed paths for styles and theme and the first matching
    # Override for strings. A relationship alone cannot redirect any of them.
    selected = {workbook: XLSX}
    if ARC_THEME in reader.valid_files:
        selected[ARC_THEME] = THEME_TYPE
        _check_root(reader, ARC_THEME, "theme", limits, DRAWING_NS)
    if ARC_STYLE in reader.valid_files:
        selected[ARC_STYLE] = STYLES_TYPE
        _check_root(reader, ARC_STYLE, "styleSheet", limits)
    if strings := reader.package.find(SHARED_STRINGS):
        target = strings.PartName[1:]
        selected[target] = SHARED_STRINGS
        _check_root(reader, target, "sst", limits)

    document = _document(reader, workbook, _NS + "workbook", limits)
    tables = document.findall(_NS + "sheets")
    sheets = reader.parser.sheets
    if len(tables) != 1 or not sheets or len(tables[0]) != len(sheets):
        raise ArchiveGuardError("INVALID_XLSX", limits, workbook)
    names, numbers = set(), set()
    worksheets = []
    for native, sheet in zip(tables[0], sheets, strict=True):
        link = links.get(sheet.id)
        if (
            native.tag != _NS + "sheet"
            or native.get(f"{{{REL_NS}}}id") != sheet.id
            or not sheet.name
            or sheet.name.lower() in names
            or sheet.sheetId in numbers
            or link is None
            or link.Type not in {_WORKSHEET, _CHARTSHEET}
        ):
            raise ArchiveGuardError("INVALID_XLSX", limits, workbook)
        target = link.target
        if target in selected or target not in reader.valid_files:
            raise ArchiveGuardError("INVALID_XLSX", limits, target)
        names.add(sheet.name.lower())
        numbers.add(sheet.sheetId)
        selected[target] = _PART_TYPES[link.Type]
        if link.Type == _WORKSHEET:
            worksheets.append((sheet, target))
        else:
            _check_root(reader, target, "chartsheet", limits)
            if get_rels_path(target) not in reader.valid_files:
                raise ArchiveGuardError("INVALID_XLSX", limits, target)

    if selected != related:
        raise ArchiveGuardError("INVALID_XLSX", limits, get_rels_path(workbook))
    return worksheets
