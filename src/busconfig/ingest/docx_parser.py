"""Read structural evidence from a pinned Word function library in native block order."""

from collections import Counter
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.oxml.ns import nsmap, qn
from lxml.etree import XMLSyntaxError

from busconfig.domain.contracts import (
    ArchiveLimits,
    CatalogConfiguration,
    CatalogFunction,
    Completeness,
    DocxLayoutProfile,
    DocxLocator,
    Issue,
    ParsedConfiguration,
    ParseResult,
    SourceBlock,
    SourceDocument,
    TextSpan,
)
from busconfig.domain.invariants import source_block_id
from busconfig.ingest.file_guard import ArchiveGuardError, read_guarded_archive

PARSER_VERSION = "docx-structure-v1"
_W = "{" + nsmap["w"] + "}"
_HEADINGS = {f"Heading{i}": i for i in range(1, 10)}
_TEXT = {"t", "delText", "instrText", "delInstrText"}
_BREAKS = {"tab": "\t", "br": "\n", "cr": "\n"}
# Only ordinary presentation properties may be skipped. A change record, field,
# object, or other unfamiliar descendant makes its enclosing region reviewable.
_PROPERTIES = {
    "pPr": {"pStyle", "pageBreakBefore", "keepNext", "keepLines", "spacing", "jc", "ind"},
    "rPr": {"b", "i", "u", "sz", "rFonts", "lang"},
    "tblPr": {"tblStyle", "tblW", "tblLook", "tblLayout"},
    "tblGrid": {"gridCol"},
    "trPr": {"tblHeader", "trHeight", "cantSplit"},
    "tcPr": {"tcW", "vAlign"},
    "sectPr": {"pgSz", "pgMar", "cols", "docGrid"},
}
_CONTAINER_PROPERTIES = {
    "body": {"sectPr"},
    "tbl": {"tblPr", "tblGrid"},
    "tr": {"trPr"},
    "tc": {"tcPr"},
}


def load_layout_profile(path: Path) -> DocxLayoutProfile:
    return DocxLayoutProfile.model_validate_json(path.read_bytes())


def _tag(node) -> str:
    if not isinstance(node.tag, str):
        return "#markup"
    if node.tag.startswith(_W):
        return node.tag[len(_W) :]
    return node.tag if node.tag.startswith("{") else "{}" + node.tag


def _children(node, path):
    counts = Counter()
    for child in node:
        tag = _tag(child)
        counts[tag] += 1
        name = "w:" + tag if isinstance(child.tag, str) and child.tag.startswith(_W) else tag
        yield child, tag, f"{path}/{name}[{counts[tag]}]", counts[tag] - 1


def _ordinary_properties(node):
    allowed = _PROPERTIES[_tag(node)]
    return all(_tag(child) in allowed and len(child) == 0 for child in node)


def _raw_text(node):
    pieces = []
    for child in node.iter():
        tag = _tag(child)
        if tag in _TEXT:
            pieces.append(child.text or "")
        elif tag in _BREAKS:
            pieces.append(_BREAKS[tag])
    return "".join(pieces)


def _paragraph_problem(node):
    for child in node:
        tag = _tag(child)
        if tag == "pPr" and _ordinary_properties(child):
            continue
        if tag != "r":
            return tag
        for item in child:
            tag = _tag(item)
            if tag == "rPr" and _ordinary_properties(item):
                continue
            if tag not in {"t", *_BREAKS} or len(item):
                return tag
    return None


@dataclass
class _Unit:
    entry: CatalogConfiguration
    function_id: str
    function_heading: SourceBlock
    heading: SourceBlock
    body: list[SourceBlock] = field(default_factory=list)

    def record(self):
        return ParsedConfiguration(
            **self.entry.model_dump(),
            function_id=self.function_id,
            function_heading_id=self.function_heading.block_id,
            configuration_heading_id=self.heading.block_id,
            body_block_ids=tuple(b.block_id for b in self.body),
        )


class _Reader:
    def __init__(self, source: SourceDocument, profile: DocxLayoutProfile):
        self.source = source
        self.profile = profile
        self.headings: list[tuple[int, str]] = []
        self.function: tuple[CatalogFunction, SourceBlock] | None = None
        self.unit: _Unit | None = None
        self.units: list[_Unit] = []
        self.blocks: list[SourceBlock] = []
        self.issues: list[Issue] = []
        self.unsupported: set[str] = set()
        self.mandatory_found = True

    def issue(self, message, block=None):
        region = block.locator.xml_path if block is not None else "document body"
        self.unsupported.add(region)
        self.issues.append(
            Issue(
                issue_id=f"ISSUE-{self.source.document_id}-{len(self.issues)}",
                code="PARSE_INCOMPLETE",
                scope=self.source.document_id,
                evidence_ids=(block.block_id,) if block is not None else (),
                resolution_target=region,
                message=message,
            )
        )

    def block(self, kind, text, path, tables=(), cell=None):
        locator = DocxLocator(
            heading_path=tuple(label for _, label in self.headings),
            block_index=len(self.blocks),
            xml_path=path,
            table_path=tables,
            cell=cell,
            text_span=None if kind == "table" else TextSpan(start=0, end=len(text)),
        )
        block = SourceBlock(
            block_id=source_block_id(self.source, locator),
            document_id=self.source.document_id,
            document_hash=self.source.byte_hash,
            locator=locator,
            raw_text=text,
            formatting={"kind": kind},
            effective_status="UNRESOLVED",
        )
        self.blocks.append(block)
        if self.unit is not None:
            self.unit.body.append(block)
        return block

    def boundary(self, level):
        self.headings = [(n, label) for n, label in self.headings if n < level]
        if level <= self.profile.configuration_level:
            self.unit = None
        if level <= self.profile.function_level:
            self.function = None

    def heading(self, level, text, path, problem):
        self.boundary(level)
        self.headings.append((level, text))
        block = self.block("heading", text, path)
        if problem:
            self.issue(f"Unsupported heading content ({problem}) requires boundary review.", block)
        elif level == self.profile.function_level:
            function = self.profile.functions.get(text)
            if function is None:
                self.issue("Function heading has no catalog mapping.", block)
            else:
                self.function = (function, block)
        elif level == self.profile.configuration_level:
            entry = self.function[0].configurations.get(text) if self.function else None
            if entry is None:
                self.issue("Configuration heading has no mapping under this function.", block)
                self.mandatory_found = False
            else:
                function, parent = self.function
                self.unit = _Unit(entry, function.function_id, parent, block)
                self.units.append(self.unit)

    def paragraph(self, node, path, tables, cell):
        text = _raw_text(node)
        style = node.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
        style_id = style.get(qn("w:val")) if style is not None else None
        level = _HEADINGS.get(style_id)
        problem = _paragraph_problem(node)
        if not tables and node.find(".//" + qn("w:outlineLvl")) is not None:
            self.boundary(1)
            block = self.block("unsupported", text, path)
            self.issue("Explicit outline level requires a reviewed heading mapping.", block)
            return
        if level and not tables:
            self.heading(level, text, path, problem)
            return
        if style_id not in {None, "Normal", "Title", "Subtitle"}:
            problem = f"paragraph style {style_id}"
            if not tables:
                self.boundary(1)
        block = self.block("paragraph", text, path, tables, cell)
        if problem:
            self.issue(f"Unsupported paragraph content ({problem}).", block)

    def walk(self, node, path, tables=(), cell=None, row=None):
        parent = _tag(node)
        for child, tag, here, index in _children(node, path):
            if tag in _CONTAINER_PROPERTIES[parent] and _ordinary_properties(child):
                continue
            if parent in {"body", "tc"} and tag == "p":
                self.paragraph(child, here, tables, cell)
            elif parent in {"body", "tc"} and tag == "tbl":
                nested = (*tables, index)
                self.block("table", "", here, nested, cell)
                self.walk(child, here, nested)
            elif parent == "tbl" and tag == "tr":
                self.walk(child, here, tables, row=index)
            elif parent == "tr" and tag == "tc":
                self.walk(child, here, tables, cell=(row, index))
            else:
                # A wrapper can hide a new heading. Never extend a previous
                # configuration through a boundary whose ownership is uncertain.
                if parent == "body":
                    for marker in child.iter(qn("w:pStyle"), qn("w:outlineLvl")):
                        self.boundary(_HEADINGS.get(marker.get(qn("w:val")), 1))
                block = self.block("unsupported", _raw_text(child), here, tables, cell)
                self.issue(f"Unsupported Word element or properties ({tag}).", block)

    def result(self, limits):
        if not self.units:
            self.issue("No mapped configuration heading under a mapped function.")
            self.mandatory_found = False
        for unit in self.units:
            if not any(
                b.raw_text.strip() for b in unit.body if b.formatting["kind"] == "paragraph"
            ):
                self.issue("Configuration has no nonblank body paragraph.", unit.heading)
                self.mandatory_found = False
        paths = [b.locator.xml_path for b in self.blocks]
        return ParseResult(
            document=self.source,
            source_blocks=tuple(self.blocks),
            assertions=(),
            configurations=tuple(unit.record() for unit in self.units),
            issues=tuple(self.issues),
            archive_limits=limits,
            completeness=Completeness(
                complete=not self.issues,
                supported_regions=tuple(p for p in paths if p not in self.unsupported),
                unsupported_regions=tuple(sorted(self.unsupported)),
                mandatory_sections_found=self.mandatory_found,
                mapped_columns=(),
                unmapped_columns=(),
            ),
        )


def parse_docx(
    source: SourceDocument, profile: DocxLayoutProfile, *, limits: ArchiveLimits = ArchiveLimits()
) -> ParseResult:
    if (source.layout_profile, source.role) != (profile.profile_id, profile.role):
        raise ValueError("Declared source role and layout must match the supplied profile")
    if source.parser_version != PARSER_VERSION:
        raise ValueError(f"Unsupported DOCX parser version {source.parser_version!r}")
    data = read_guarded_archive(source, limits)
    try:
        document = Document(BytesIO(data))
        root = document.part.element
        (body,) = root.findall(qn("w:body"))
    except (KeyError, ValueError, AttributeError, XMLSyntaxError, RecursionError) as exc:
        raise ArchiveGuardError("INVALID_DOCX", limits) from exc
    reader = _Reader(source, profile)
    root_path = f"{document.part.partname}#/w:document"
    for child, tag, path, _ in _children(root, root_path):
        if child is body:
            reader.walk(body, f"{root_path}/w:body")
            reader.boundary(1)
        else:
            block = reader.block("unsupported", _raw_text(child), path)
            reader.issue(f"Unsupported main document content ({tag}).", block)
    return reader.result(limits)
