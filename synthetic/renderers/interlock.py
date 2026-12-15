"""Development-only gallery exhibit from design §22.2. No hardware or network."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from docx import Document

from busconfig.domain.contracts import (
    AliasRegistry,
    BehaviorSpec,
    CatalogConfiguration,
    CatalogFunction,
    ConfigRevision,
    DocxLayoutProfile,
    InputDomain,
    KnowledgeSnapshot,
    LayoutProfile,
    LinkedOrder,
    OrderContext,
    ParseResult,
    Predicate,
    ReviewedAlias,
    SourceDocument,
    Transition,
)
from busconfig.domain.order_sources import order_id
from busconfig.domain.serialization import canonical_hash
from busconfig.ingest import docx_parser, xlsx_parser
from busconfig.orders.interpreter import interpret_order
from busconfig.orders.linker import resolve_links
from synthetic.renderers.fixtures import order_table, save_native

OWNER = "F-INTERLOCK"
LABEL = "Gallery panel"
DRIVERS = {"I1.1": "OPEN_A", "I2.1": "OPEN_B"}
HEADERS = ("Item", "Control description", "Reset on CLEAR")


@dataclass(frozen=True)
class InterlockFamily:
    directory: Path
    library: ParseResult
    knowledge: KnowledgeSnapshot
    orders: dict[str, LinkedOrder]


def _parse_native(path: Path, revision: str, profile: DocxLayoutProfile | LayoutProfile):
    if isinstance(profile, DocxLayoutProfile):
        version, parse = docx_parser.PARSER_VERSION, docx_parser.parse_docx
    else:
        version, parse = xlsx_parser.PARSER_VERSION, xlsx_parser.parse_xlsx
    digest = "sha256:" + sha256(path.read_bytes()).hexdigest()
    source = SourceDocument(
        document_id=order_id("DOC", revision, profile.profile_id, version, digest),
        business_revision=revision,
        byte_hash=digest,
        original_path=str(path),
        parser_version=version,
        role=profile.role,
        layout_profile=profile.profile_id,
    )
    parsed = parse(source, profile)
    # Keep the byte hash and native provenance stable across temporary directories.
    return parsed.model_copy(
        update={"document": source.model_copy(update={"original_path": path.name})}
    )


def _library(directory):
    heading = f"{OWNER} — {LABEL}"
    document = Document()
    document.add_heading(heading, 1)
    catalog = {}
    descriptions = {}
    for revision, signal in DRIVERS.items():
        catalog[revision] = CatalogConfiguration(
            configuration_id=revision.split(".")[0], config_revision_id=revision, revision="1"
        )
        descriptions[revision] = (
            f"Display WAIT while {signal} is TRUE, otherwise clear WAIT. "
            "Evaluate synchronously at each level without delay."
        )
        document.add_heading(revision, 2)
        document.add_paragraph(descriptions[revision])
    path = directory / "gallery.docx"
    save_native(document, path)
    profile = DocxLayoutProfile(
        profile_id="gallery-library-v1",
        role="function-library",
        function_level=1,
        configuration_level=2,
        effective_content_policy="WORD_FINAL",
        functions={heading: CatalogFunction(function_id=OWNER, configurations=catalog)},
    )
    library = _parse_native(path, "SI-v1", profile)
    if (
        library.issues
        or not library.completeness.complete
        or {u.config_revision_id for u in library.configurations} != DRIVERS.keys()
    ):
        raise ValueError("Incomplete exhibit catalog")
    revisions = []
    for unit in library.configurations:
        (body,) = library.effective_configuration_body(unit.configuration_heading_id)
        revision = unit.config_revision_id
        if body.raw_text != descriptions[revision]:
            raise ValueError("Exhibit interpretation differs from the effective DOCX")
        rule = Transition(
            condition=Predicate(operator="EQ", signal=DRIVERS[revision], value=True),
            output="WAIT",
            value=True,
        )
        revisions.append(
            ConfigRevision(
                function_id=unit.function_id,
                configuration_id=unit.configuration_id,
                config_revision_id=revision,
                revision=unit.revision,
                source_block_ids=(unit.configuration_heading_id, body.block_id),
                behavior=body.raw_text,
                formal_behavior=BehaviorSpec(
                    rules=(rule,), defaults={"WAIT": False}, evidence_ids=(body.block_id,)
                ),
                applicability="always",
                attributes={},
            )
        )
    # A typed synthetic catalog has no attribute sheets, rules or composed functions.
    knowledge = KnowledgeSnapshot(
        snapshot_id=canonical_hash((library.document, profile, revisions)),
        function_ids=(OWNER,),
        config_revisions=tuple(revisions),
        attribute_revision_ids=(),
        rule_revision_ids=(),
        composition_template_revision_ids=(),
    )
    return library, knowledge


def _order(directory, knowledge, case, signals):
    revision = f"Gallery-{case}-r1"
    lines = [f"FUNCTION {OWNER} REQUIRED"]
    lines.extend(f"WHEN {signal} = TRUE THEN SET WAIT = TRUE" for signal in signals)
    profile = LayoutProfile(
        profile_id="gallery-logic-v1",
        role="logic",
        sheet="logic",
        preamble_rows=1,
        required_headers={"CURRENT_ORDER": HEADERS},
    )
    columns = {
        key: {"scope": "CURRENT_ORDER", "header": header}
        for key, header in zip("ABC", HEADERS, strict=True)
    }
    rows = {"panel": {"row": 4, "cells": {"A": LABEL, "B": "\n".join(lines)}}}
    book, _ = order_table(revision, "logic", columns, rows)
    path = directory / f"{revision}.xlsx"
    save_native(book, path)
    parsed = _parse_native(path, revision, profile)
    context = OrderContext(
        order_snapshot_id=order_id("ORDER", parsed.document),
        catalog_function_ids=knowledge.function_ids,
        signal_ids=("OPEN_A", "OPEN_B", "WAIT"),
        behavior_domain=InputDomain(values={"OPEN_A": (False, True), "OPEN_B": (False, True)}),
    )
    alias = ReviewedAlias(
        label=LABEL,
        layout_profile=profile.profile_id,
        location=None,
        entity_id="GALLERY-PANEL",
        function_id=OWNER,
        reviewer="Fictional gallery design desk",
        source_ref="SI-v1",
    )
    return resolve_links(interpret_order([parsed], context), AliasRegistry(aliases=(alias,)))


def render_interlock(directory: Path) -> InterlockFamily:
    """Render the native sources in a fresh directory and return their typed projections."""
    directory.mkdir(parents=True)
    library, knowledge = _library(directory)
    cases = {"A": ("OPEN_A",), "B": ("OPEN_B",), "BOTH": ("OPEN_A", "OPEN_B")}
    orders = {key: _order(directory, knowledge, key, signals) for key, signals in cases.items()}
    return InterlockFamily(directory, library, knowledge, orders)
