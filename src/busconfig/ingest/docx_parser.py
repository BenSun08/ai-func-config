"""Read structural evidence from a pinned Word function library in native block order."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import nsmap, qn
from lxml.etree import XMLSyntaxError

from busconfig.domain.contracts import (
    ArchiveLimits,
    CatalogConfiguration,
    CatalogFunction,
    Completeness,
    DocxLayoutProfile,
    DocxLocator,
    DocxStructureCounts,
    Issue,
    ParsedConfiguration,
    ParseResult,
    SourceBlock,
    SourceDocument,
    TextSpan,
)
from busconfig.domain.invariants import source_block_id
from busconfig.ingest.docx_headings import LEVELS, configuration_conflicts, validate_heading_tree
from busconfig.ingest.file_guard import ArchiveGuardError, read_guarded_archive
from busconfig.ingest.passive_ooxml import check_passive

_STRUCTURE_VERSION = "docx-structure-v1"
PARSER_VERSION = "docx-effective-v2"
_W = "{" + nsmap["w"] + "}"
_HEADINGS = {f"Heading{i}": i for i in LEVELS}
_TEXT = {"t", "delText", "instrText", "delInstrText"}
_AMBIGUOUS_FORMAT = {"strike", "dstrike", "vanish", "webHidden", "specVanish", "color"}
_BREAKS = {"tab": "\t", "br": "\n", "cr": "\n"}
_EMBEDDED = {"drawing", "pict", "object", "altChunk", "txbxContent"}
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


def _inactive_mark(node):
    return node.get(qn("w:val")) in {"false", "0", "off"}


def _run_problem(run, deleted=False, effective=False):
    local_format = None
    for item in run:
        tag = _tag(item)
        if tag == "rPr":
            for prop in item:
                name = _tag(prop)
                if name in _PROPERTIES[tag] and not len(prop):
                    continue
                if (
                    effective
                    and name in {"strike", "dstrike"}
                    and not len(prop)
                    and _inactive_mark(prop)
                ):
                    continue
                if effective and name in _AMBIGUOUS_FORMAT and not len(prop):
                    local_format = name
                    continue
                return name if effective else tag
        elif tag not in {"delText" if deleted else "t", *_BREAKS} or len(item):
            return tag
    return local_format


def _paragraph_style(node) -> tuple[str | None, str | None]:
    """Read an optional style without giving one competing declaration priority."""
    properties = node.findall(qn("w:pPr"))
    if len(properties) > 1:
        return None, "Multiple w:pPr elements require paragraph boundary review."
    if not properties:
        return None, None
    styles = properties[0].findall(qn("w:pStyle"))
    if len(styles) > 1:
        return None, "Multiple w:pStyle elements require paragraph boundary review."
    if not styles:
        return None, None
    style = styles[0]
    value = style.get(qn("w:val"))
    if not value or not value.strip() or len(style) or (style.text or "").strip():
        return None, "Malformed w:pStyle requires paragraph boundary review."
    return value, None


def _paragraph_problem(node, deleted=False, effective=False):
    local_format = None
    for child in node:
        tag = _tag(child)
        if tag == "pPr" and _ordinary_properties(child):
            continue
        if tag != "r":
            return tag
        problem = _run_problem(child, deleted, effective)
        if effective and problem in _AMBIGUOUS_FORMAT:
            # Finish scanning: a later range marker may reach another configuration.
            local_format = problem
            continue
        if problem:
            return problem
    return local_format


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


def _has_body(blocks):
    return any(
        b.raw_text.strip()
        for b in blocks
        if b.formatting["kind"] in {"paragraph", "run"} and b.effective_status != "DELETED"
    )


class _Reader:
    def __init__(self, source: SourceDocument, profile: DocxLayoutProfile | None):
        self.source = source
        self.profile = profile
        self.effective_version = source.parser_version == PARSER_VERSION
        self.policy = profile.effective_content_policy if profile else "WORD_FINAL"
        if not self.effective_version:
            self.policy = None
        self.headings: list[tuple[int, str]] = []
        self.function: tuple[CatalogFunction, SourceBlock] | None = None
        self.unit: _Unit | None = None
        self.units: list[_Unit] = []
        self.blocks: list[SourceBlock] = []
        self.issues: list[Issue] = []
        self.unsupported: set[str] = set()
        self.mandatory_found = True
        self.styles = defaultdict(list)
        self.default_paragraph_styles = set()

    def index_outline_styles(self, document):
        try:
            part = document.part.part_related_by(RT.STYLES)
        except (KeyError, ValueError):
            return  # The regular style review handles unavailable or ambiguous parts.
        root = getattr(part, "element", None)
        if root is None or _tag(root) != "styles":
            return
        for style in root.findall(qn("w:style")):
            key = style.get(qn("w:styleId"))
            self.styles[key].append(style)
            if style.get(qn("w:type")) == "paragraph" and style.get(qn("w:default")) in {
                "1",
                "true",
                "on",
            }:
                self.default_paragraph_styles.add(key)
        defaults = root.findall(f"{qn('w:docDefaults')}/{qn('w:pPrDefault')}")
        self.styles[None].extend(defaults)

    def style_outline_levels(self, style_id):
        pending = [style_id] if style_id else list(self.default_paragraph_styles)
        pending.append(None)
        seen = set()
        levels = set()
        while pending:
            key = pending.pop()
            if key in seen:
                continue
            seen.add(key)
            for style in self.styles[key]:
                levels.update(
                    marker.get(qn("w:val"))
                    for marker in style.findall(f"{qn('w:pPr')}/{qn('w:outlineLvl')}")
                )
                pending.extend(marker.get(qn("w:val")) for marker in style.findall(qn("w:basedOn")))
        return levels

    def uncertain_outline(self, node, style_id, heading_level):
        if node.find(".//" + qn("w:outlineLvl")) is not None:
            return True
        levels = self.style_outline_levels(style_id)
        expected = str(heading_level - 1) if heading_level is not None else "9"
        return bool(levels - {expected})

    def issue(self, message, block=None, code="PARSE_INCOMPLETE", scope=None, *, target=None):
        region = target or (block.locator.xml_path if block is not None else "document body")
        self.unsupported.add(region)
        self.issues.append(
            Issue(
                issue_id=f"ISSUE-{self.source.document_id}-{len(self.issues)}",
                code=code,
                scope=scope or self.source.document_id,
                evidence_ids=(block.block_id,) if block is not None else (),
                resolution_target=region,
                message=message,
            )
        )

    def block(
        self,
        kind,
        text,
        path,
        tables=(),
        cell=None,
        *,
        revision=None,
        problem=None,
        paragraph_path=None,
        heading_level=None,
    ):
        locator = DocxLocator(
            heading_path=tuple(label for _, label in self.headings),
            block_index=len(self.blocks),
            xml_path=path,
            table_path=tables,
            cell=cell,
            text_span=None if kind == "table" else TextSpan(start=0, end=len(text)),
        )
        formatting = {"kind": kind}
        if heading_level is not None:
            formatting["heading_level"] = heading_level
        if paragraph_path is not None:
            formatting["paragraph_path"] = paragraph_path
        status = "CURRENT"
        if revision is not None:
            formatting["revision_kind"] = _tag(revision)
            for name in ("id", "author", "date"):
                value = revision.get(qn(f"w:{name}"))
                if value is not None:
                    formatting[f"revision_{name}"] = value
            if _tag(revision) == "del":
                status = "DELETED"
        if not self.policy or problem or kind == "unsupported":
            status = "UNRESOLVED"
        block = SourceBlock(
            block_id=source_block_id(self.source, locator),
            document_id=self.source.document_id,
            document_hash=self.source.byte_hash,
            locator=locator,
            raw_text=text,
            formatting=formatting,
            effective_status=status,
        )
        self.blocks.append(block)
        if self.unit is not None:
            self.unit.body.append(block)
        if problem:
            self.revision_issue(problem, block)
        return block

    def revision_issue(self, problem, block):
        scope = self.unit.heading.block_id if self.unit and problem in _AMBIGUOUS_FORMAT else None
        self.issue(f"Unsupported Word content ({problem}).", block, "REVISION_UNRESOLVED", scope)

    def boundary(self, level):
        self.headings = [(n, label) for n, label in self.headings if n < level]
        if self.profile is None:
            return
        if level <= self.profile.configuration_level:
            self.unit = None
        if level <= self.profile.function_level:
            self.function = None

    def heading(self, level, text, path, problem):
        self.boundary(level)
        self.headings.append((level, text))
        block = self.block(
            "heading", text, path, heading_level=level if self.profile is None else None
        )
        if problem:
            self.issue(f"Unsupported heading content ({problem}) requires boundary review.", block)
        elif self.profile is None:
            # The chapter compiler resolves ownership from the full native tree.
            return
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

    def paragraph(self, node, path, tables, cell, *, revision=None):
        style_id, style_problem = _paragraph_style(node)
        inline = (
            self.effective_version
            and revision is None
            and any(_tag(n) in {"ins", "del"} for n in node)
        )
        if style_problem:
            # A competing or malformed style can hide a function boundary.
            # Cell paragraphs never open or close a section. Keep the original
            # revision evidence even when its paragraph cannot be classified.
            if not tables:
                self.boundary(1)
            first = len(self.blocks)
            if inline:
                self.inline_paragraph(node, path, tables, cell)
            else:
                self.block("paragraph", _raw_text(node), path, tables, cell, revision=revision)
            self.issue(style_problem, self.blocks[first], target=path)
            return

        if revision is not None:
            outline = self.uncertain_outline(node, style_id, None)
            if style_id not in {None, "Normal"} or outline:
                if outline and not tables:
                    self.boundary(1)
                self.unsupported_block(node, path, tables, cell, body=not tables, revision=revision)
                return
            self.block(
                "paragraph",
                _raw_text(node),
                path,
                tables,
                cell,
                revision=revision,
                problem=_paragraph_problem(node, deleted=_tag(revision) == "del", effective=True),
            )
            return

        text = _raw_text(node)
        level = _HEADINGS.get(style_id)
        problem = _paragraph_problem(node, effective=self.effective_version)
        if not tables and self.uncertain_outline(node, style_id, level):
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
        elif inline:
            self.inline_paragraph(node, path, tables, cell)
            return
        block = self.block("paragraph", text, path, tables, cell)
        if self.effective_version and problem in _AMBIGUOUS_FORMAT:
            self.revision_issue(problem, block)
        elif problem:
            self.issue(f"Unsupported paragraph content ({problem}).", block)

    def inline_paragraph(self, node, path, tables, cell):
        for child, tag, here, _ in _children(node, path):
            if tag == "pPr" and _ordinary_properties(child):
                continue
            if tag in {"ins", "del"}:
                self.revision(child, here, tables, cell, paragraph_path=path)
            else:
                self.block(
                    "run" if tag == "r" else "unsupported",
                    _raw_text(child),
                    here,
                    tables,
                    cell,
                    paragraph_path=path,
                    problem=_run_problem(child, effective=True) if tag == "r" else tag,
                )

    def revision(self, wrapper, path, tables, cell, *, paragraph_path=None):
        """Keep revision boundaries and evidence even when a wrapper cannot be resolved."""
        inline = paragraph_path is not None
        expected = "r" if inline else "p"
        if not len(wrapper) or any(_tag(child) != expected for child in wrapper):
            self.unsupported_block(
                wrapper, path, tables, cell, body=not inline and not tables, revision=wrapper
            )
            return
        for child, _, here, _ in _children(wrapper, path):
            if not inline:
                self.paragraph(child, here, tables, cell, revision=wrapper)
                continue
            self.block(
                "run",
                _raw_text(child),
                here,
                tables,
                cell,
                revision=wrapper,
                problem=_run_problem(child, deleted=_tag(wrapper) == "del", effective=True),
                paragraph_path=paragraph_path,
            )

    def unsupported_block(self, child, path, tables, cell, *, body, revision=None):
        # A wrapper can contain an uncertain heading. Close the affected scope.
        if body:
            for marker in child.iter(qn("w:pStyle"), qn("w:outlineLvl")):
                self.boundary(_HEADINGS.get(marker.get(qn("w:val")), 1))
        block = self.block("unsupported", _raw_text(child), path, tables, cell, revision=revision)
        self.issue(f"Unsupported Word element or properties ({_tag(child)}).", block)

    def walk(self, node, path, tables=(), cell=None, row=None):
        parent = _tag(node)
        for child, tag, here, index in _children(node, path):
            if tag in _CONTAINER_PROPERTIES[parent] and _ordinary_properties(child):
                continue
            if parent in {"body", "tc"} and tag == "p":
                self.paragraph(child, here, tables, cell)
            elif self.effective_version and parent in {"body", "tc"} and tag in {"ins", "del"}:
                self.revision(child, here, tables, cell)
            elif parent in {"body", "tc"} and tag == "tbl":
                nested = (*tables, index)
                self.block("table", "", here, nested, cell)
                self.walk(child, here, nested)
            elif parent == "tbl" and tag == "tr":
                self.walk(child, here, tables, row=index)
            elif parent == "tr" and tag == "tc":
                self.walk(child, here, tables, cell=(row, index))
            else:
                self.unsupported_block(child, here, tables, cell, body=parent == "body")

    def local_word_part(self, document, relation, tag):
        try:
            part = document.part.part_related_by(relation)
        except KeyError:
            return None
        except ValueError:
            self.issue(
                f"Cannot resolve a unique local Word {tag} part.", code="REVISION_UNRESOLVED"
            )
            return None
        root = getattr(part, "element", None)
        if root is None or _tag(root) != tag:
            self.issue(f"Unsupported Word {tag} part.", code="REVISION_UNRESOLVED")
            return None
        return part

    def review_styles(self, document, body):
        """Check document defaults and applied style chains for inherited revision marks."""
        part = self.local_word_part(document, RT.STYLES, "styles")
        if part is None:
            return
        root = part.element
        styles = defaultdict(list)
        pending = {
            s.get(qn("w:val")) for s in body.iter(qn("w:pStyle"), qn("w:rStyle"), qn("w:tblStyle"))
        }
        table_style = qn("w:tblPr") + "/" + qn("w:tblStyle")
        if any(table.find(table_style) is None for table in body.iter(qn("w:tbl"))):
            settings = self.local_word_part(document, RT.SETTINGS, "settings")
            if settings is not None:
                pending.update(
                    s.get(qn("w:val")) for s in settings.element.findall(qn("w:defaultTableStyle"))
                )
        for style in root.findall(qn("w:style")):
            key = style.get(qn("w:styleId"))
            styles[key].append(style)
            if style.get(qn("w:default")) in {"1", "true", "on"}:
                pending.add(key)
        regions = list(root.findall(qn("w:docDefaults")))
        seen = set()
        while pending:
            key = pending.pop()
            if key in seen or key not in styles:
                continue
            seen.add(key)
            for style in styles[key]:
                regions.append(style)
                pending.update(base.get(qn("w:val")) for base in style.findall(qn("w:basedOn")))
        for region in sorted(regions, key=lambda n: n.get(qn("w:styleId")) or ""):
            if _tag(region) == "style" and len(styles[region.get(qn("w:styleId"))]) > 1:
                path = f"{part.partname}#{root.getroottree().getpath(region)}"
                block = self.block("unsupported", "", path)
                self.issue("Applied style has multiple definitions.", block, "REVISION_UNRESOLVED")
                continue
            for marker in region.iter():
                tag = _tag(marker)
                if (
                    (tag in _AMBIGUOUS_FORMAT - {"color"} and not _inactive_mark(marker))
                    or tag.endswith("PrChange")
                    or tag in {"ins", "del"}
                ):
                    path = f"{part.partname}#{root.getroottree().getpath(marker)}"
                    block = self.block("unsupported", _raw_text(marker), path)
                    self.issue(
                        f"Applied style contains unresolved Word formatting ({tag}).",
                        block,
                        "REVISION_UNRESOLVED",
                    )

    def review_identities(self):
        entries = [(unit.entry, unit.function_id) for unit in self.units]
        for index, reason in configuration_conflicts(entries):
            heading = self.units[index].heading
            self.issue(reason, heading, "DUPLICATE_CONFIG_ID", heading.block_id)

    def count_structure(self, body):
        # Count physical headings independently of catalog lookup and unit construction.
        # Table cells and inline objects are not section boundaries, even if styled.
        def physical_headings(level):
            # Even an invalid paragraph with two equal styles is one physical heading.
            return len(
                body.xpath(
                    ".//w:p[not(ancestor::w:tbl or ancestor::w:p or ancestor::w:txbxContent)]"
                    f"[w:pPr/w:pStyle/@w:val='Heading{level}']"
                )
            )

        counts = DocxStructureCounts(
            source_function_headings=physical_headings(self.profile.function_level),
            source_configuration_headings=physical_headings(self.profile.configuration_level),
            extracted_configuration_units=len(self.units),
        )
        if counts.source_configuration_headings != counts.extracted_configuration_units:
            self.issue(
                f"Found {counts.source_configuration_headings} source configuration headings "
                f"and extracted {counts.extracted_configuration_units} configuration units.",
                code="CONFIGURATION_COUNT_MISMATCH",
            )
            self.mandatory_found = False

        return counts

    def review_embedded_content(self, body, body_path):
        # Most libraries only need the native tag scan. Locate opaque objects in
        # the same path vocabulary as the owning blocks when any are present.
        if next(body.iter(*(_W + tag for tag in _EMBEDDED)), None) is None:
            return
        by_path = {b.locator.xml_path: b for b in self.blocks}

        def inspect(node, path, owner):
            for child, tag, here, _ in _children(node, path):
                enclosing = by_path.get(here, owner)
                if tag in _EMBEDDED:
                    self.issue(
                        f"Embedded Word content ({tag}) requires native review.",
                        enclosing,
                        "UNSUPPORTED_EMBEDDED_CONTENT",
                        target=here,
                    )
                elif len(child):
                    inspect(child, here, enclosing)

        inspect(body, body_path, None)

    def result(self, limits, counts):
        if self.effective_version and self.policy is None:
            self.issue(
                "The source profile must declare an effective-content policy.",
                code="REVISION_POLICY_MISSING",
            )
        if not self.units:
            self.issue("No mapped configuration heading under a mapped function.")
            self.mandatory_found = False
        for unit in self.units:
            if not _has_body(unit.body):
                self.issue(
                    "Configuration has no nonblank body paragraph.",
                    unit.heading,
                    scope=unit.heading.block_id if self.effective_version else None,
                )
                self.mandatory_found = False
        paths = [b.locator.xml_path for b in self.blocks]
        blocks = self.blocks
        if self.policy and self.issues:
            # A lost boundary (e.g. a deleted row) can affect neighboring blocks.
            scopes = {issue.scope for issue in self.issues}
            affected = {
                b.block_id
                for u in self.units
                if u.heading.block_id in scopes
                for b in (u.heading, *u.body)
            }
            blocks = [
                b.model_copy(update={"effective_status": "UNRESOLVED"})
                if b.effective_status == "CURRENT"
                and (self.source.document_id in scopes or b.block_id in affected)
                else b
                for b in blocks
            ]
        return ParseResult(
            document=self.source,
            source_blocks=tuple(blocks),
            effective_content_policy=self.policy,
            assertions=(),
            configurations=tuple(unit.record() for unit in self.units),
            issues=tuple(self.issues),
            archive_limits=limits,
            completeness=Completeness(
                complete=not self.issues,
                supported_regions=tuple(p for p in paths if p not in self.unsupported),
                unsupported_regions=tuple(sorted(self.unsupported)),
                mandatory_sections_found=self.mandatory_found,
                docx_structure=counts if self.effective_version else None,
                mapped_columns=(),
                unmapped_columns=(),
            ),
        )


_BODY = "#/w:document/w:body/"
_POSITION = re.compile(r"w:(tbl|tr|tc|p|ins|del|r)\[([1-9][0-9]{0,9})\]")


class _BodyOrder:
    """Track open XML ancestors and each parent's last ordinal per child tag."""

    def __init__(self):
        self.annotations = {}
        self.previous = []
        self.children = [{}]

    def close(self, depth=0):
        # The reader splits a paragraph into runs only for inline revisions.
        for level, (tag, _) in enumerate(self.previous[depth:], depth + 1):
            children = self.children[level]
            if tag == "p" and children and not {"ins", "del"}.intersection(children):
                raise ValueError("Split DOCX paragraph without an inline revision")
        del self.children[depth + 1 :]

    def visit(self, nodes, formatting):
        shared = 0
        for before, after in zip(self.previous, nodes, strict=False):
            if before != after:
                break
            shared += 1
        if shared == len(nodes) or (
            self.previous and shared == len(self.previous) and self.previous[-1][0] != "tbl"
        ):
            raise ValueError("A DOCX paragraph cannot be both whole and split into runs")

        # A revision may wrap several siblings. Its attributes belong to
        # that one wrapper even if a different revision reuses the same ID.
        notes = {k: v for k, v in formatting.items() if k.startswith("revision_")}
        if len(nodes) > 1 and nodes[-2][0] in {"ins", "del"}:
            if (
                notes.keys() - {"revision_kind", "revision_id", "revision_author", "revision_date"}
                or any(type(v) is not str for v in notes.values())
                or (shared >= len(nodes) - 1 and notes != self.annotations)
            ):
                raise ValueError("Inconsistent DOCX revision metadata")
            self.annotations = notes
        elif notes:
            raise ValueError("Unexpected DOCX revision metadata")

        # Only a table emits its own marker before any descendants.
        # Once we leave a subtree we may never re-enter it.
        self.close(shared)
        for depth in range(shared, len(nodes)):
            tag, index = nodes[depth]
            if tag == "tbl" and depth != len(nodes) - 1:
                raise ValueError("Missing DOCX table marker")
            prior = self.children[-1].get(tag, -1)
            # Empty rows and cells may have no descendant blocks. Every other
            # supported element has a marker, text block or revision content.
            if index <= prior or (tag not in {"tr", "tc"} and index != prior + 1):
                raise ValueError("DOCX source order contradicts sibling positions")
            self.children[-1][tag] = index
            self.children.append({})
        self.previous = nodes


def _native_position(path, order, formatting):
    """Decode the paths emitted by _Reader.walk without resolving a document."""
    part, marker, tail = path.partition(_BODY)
    if not marker or not part.startswith("/") or "#" in part:
        raise ValueError("Invalid DOCX body location")
    nodes = []
    for segment in tail.split("/"):
        match = _POSITION.fullmatch(segment)
        if not match:
            raise ValueError("Invalid DOCX paragraph or table position")
        nodes.append((match[1], int(match[2]) - 1))

    order.visit(nodes, formatting)
    tables = []
    cell = None
    pos = 0
    while nodes[pos][0] == "tbl":
        tables.append(nodes[pos][1])
        if pos + 1 == len(nodes):
            return part, tuple(tables), cell, "table", None, None
        if pos + 3 >= len(nodes) or (nodes[pos + 1][0], nodes[pos + 2][0]) != ("tr", "tc"):
            raise ValueError("Invalid DOCX table cell")
        cell = (nodes[pos + 1][1], nodes[pos + 2][1])
        pos += 3

    names = [tag for tag, _ in nodes[pos:]]
    revision = None
    if names[0] in {"ins", "del"}:
        revision = names.pop(0)
        if names != ["p"]:
            raise ValueError("Invalid DOCX paragraph revision")
    if names == ["p"]:
        return part, tuple(tables), cell, "paragraph", revision, None
    if len(names) == 3 and names[1] in {"ins", "del"}:
        revision = names.pop(1)
    if names != ["p", "r"]:
        raise ValueError("Invalid DOCX run position")
    paragraph = path.rsplit("/", 2 if revision else 1)[0]
    return part, tuple(tables), cell, "run", revision, paragraph


def validate_effective_docx_blocks(
    library: ParseResult, profile: DocxLayoutProfile | None = None
) -> None:
    """Require a complete library's block metadata to agree with its physical locations."""
    _check_blocks(library, profile, prior_v2=False)


def verify_recorded_v2_blocks(library: ParseResult, profile: DocxLayoutProfile) -> None:
    """Compare a stored report with the old active spelling and the full native outline."""
    _check_blocks(library, profile, prior_v2=True)


def _check_blocks(library, profile, *, prior_v2):
    paths = library.completeness.supported_regions
    if len(paths) != len(library.source_blocks) or len(set(paths)) != len(paths):
        raise ValueError("Missing or repeated DOCX block locations")
    root = None
    headings = ()
    order = _BodyOrder()
    for index, block in enumerate(library.source_blocks):
        loc = block.locator
        if (
            not isinstance(loc, DocxLocator)
            or paths[index] != loc.xml_path
            or loc.block_index != index
        ):
            raise ValueError("DOCX block order differs from the source inventory")
        part, tables, cell, kind, revision, paragraph = _native_position(
            loc.xml_path, order, block.formatting
        )
        if root is None:
            root = part
        if (
            kind == "paragraph"
            and not tables
            and not revision
            and block.formatting.get("kind") == "heading"
        ):
            kind = "heading"
            ancestors = loc.heading_path[:-1]
            if (
                not loc.heading_path
                or len(loc.heading_path) > len(_HEADINGS)
                or ancestors != headings[: len(ancestors)]
                or loc.heading_path[-1] != block.raw_text
            ):
                raise ValueError("Invalid DOCX heading")
            headings = loc.heading_path
        span = loc.text_span
        if (
            root != part
            or tables != loc.table_path
            or cell != loc.cell
            or loc.heading_path != headings
            or kind != block.formatting.get("kind")
            or revision != block.formatting.get("revision_kind")
            or paragraph != block.formatting.get("paragraph_path")
            or block.effective_status != ("DELETED" if revision == "del" else "CURRENT")
            or (kind == "table" and (block.raw_text or span is not None))
            or (kind != "table" and (span is None or span.start or span.end != len(block.raw_text)))
        ):
            raise ValueError("DOCX paragraph or table evidence differs from its native locator")
    order.close()
    validate_heading_tree(library, profile, prior_v2=prior_v2)
    by_id = {b.block_id: b for b in library.source_blocks}
    for unit in library.configurations:
        if not _has_body(by_id[key] for key in unit.body_block_ids):
            raise ValueError("DOCX configuration has no nonblank body paragraph")


def _open_document(data, limits):
    try:
        document = Document(BytesIO(data))
        root = document.part.element
        (body,) = root.findall(qn("w:body"))
    except (KeyError, ValueError, AttributeError, XMLSyntaxError, RecursionError) as exc:
        raise ArchiveGuardError("INVALID_DOCX", limits) from exc
    return document, root, body


def _walk_document(reader, document, root, body):
    reader.index_outline_styles(document)
    root_path = f"{document.part.partname}#/w:document"
    for child, tag, path, _ in _children(root, root_path):
        if child is body:
            reader.walk(body, f"{root_path}/w:body")
            reader.boundary(1)
        else:
            block = reader.block("unsupported", _raw_text(child), path)
            reader.issue(f"Unsupported main document content ({tag}).", block)
    if reader.policy:
        reader.review_styles(document, body)


def read_chapter_blocks(source: SourceDocument, *, limits: ArchiveLimits = ArchiveLimits()):
    """Read effective Word evidence before assigning system-local chapter identities."""
    if (source.role, source.parser_version) != ("library", PARSER_VERSION):
        raise ValueError("Expected a Word library with effective content")
    data = read_guarded_archive(source, limits)
    check_passive(data, limits)
    reader = _Reader(source, None)
    try:
        document, root, body = _open_document(data, limits)
        _walk_document(reader, document, root, body)
        reader.review_embedded_content(body, f"{document.part.partname}#/w:document/w:body")
    except ArchiveGuardError:
        raise
    except (
        KeyError,
        ValueError,
        TypeError,
        IndexError,
        AttributeError,
        XMLSyntaxError,
        RecursionError,
        OverflowError,
    ) as exc:
        raise ArchiveGuardError("INVALID_DOCX", limits) from exc
    return reader.blocks, reader.issues


def parse_docx(
    source: SourceDocument, profile: DocxLayoutProfile, *, limits: ArchiveLimits = ArchiveLimits()
) -> ParseResult:
    if (source.layout_profile, source.role) != (profile.profile_id, profile.role):
        raise ValueError("Declared source role and layout must match the supplied profile")
    if source.parser_version not in {_STRUCTURE_VERSION, PARSER_VERSION}:
        raise ValueError(f"Unsupported DOCX parser version {source.parser_version!r}")
    if source.parser_version == _STRUCTURE_VERSION and profile.effective_content_policy is not None:
        raise ValueError("The structural DOCX parser cannot apply an effective-content policy")
    data = read_guarded_archive(source, limits)
    document, root, body = _open_document(data, limits)
    reader = _Reader(source, profile)
    _walk_document(reader, document, root, body)
    reader.review_identities()
    counts = reader.count_structure(body)
    reader.review_embedded_content(body, f"{document.part.partname}#/w:document/w:body")
    return reader.result(limits, counts)
