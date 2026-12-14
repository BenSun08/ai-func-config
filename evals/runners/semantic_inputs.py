"""Regenerate the same order bytes for every M2 arm. No reference answers here."""

import hashlib
from dataclasses import dataclass

from busconfig.domain.contracts import (
    AliasRegistry,
    LayoutProfile,
    LinkedOrder,
    OrderContext,
    ParseResult,
    SourceDocument,
)
from busconfig.domain.order_sources import order_id
from busconfig.domain.serialization import canonical_hash
from busconfig.ingest.xlsx_parser import PARSER_VERSION, parse_xlsx
from busconfig.knowledge.snapshots import KnowledgeInputs, compile_knowledge
from busconfig.orders.interpreter import interpret_order
from busconfig.orders.linker import resolve_links
from busconfig.orders.native import load_native_order, mica_layout, read_order_sources
from synthetic.renderers.assistance import EXTRA, NOTE_HEADERS, POSITION_HEADERS, render_extra
from synthetic.renderers.demo import render_demo


@dataclass(frozen=True)
class DevelopmentOrder:
    name: str
    family: str
    stage: str
    parsed: tuple[ParseResult, ...]
    order: LinkedOrder

    @property
    def input_hash(self):
        return canonical_hash(self.order)


def _read(folder, doc, layout):
    source = doc.model_copy(update={"original_path": str(folder / (doc.role + ".xlsx"))})
    return parse_xlsx(source, layout).model_copy(update={"document": doc})


def _context_order(folder, revision):
    parts = []
    for path in sorted(folder.glob("*.xlsx")):
        role = path.stem
        fields = NOTE_HEADERS if role == "logic" else POSITION_HEADERS
        profile = LayoutProfile(
            profile_id=f"prose-{role}-v1",
            role=role,
            sheet=role,
            preamble_rows=1,
            required_headers={"CURRENT_ORDER": fields},
        )
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        source = SourceDocument(
            document_id=order_id("DOC", role, revision, digest),
            business_revision=revision,
            byte_hash="sha256:" + digest,
            role=role,
            original_path=path.name,
            layout_profile=profile.profile_id,
            parser_version=PARSER_VERSION,
        )
        parts.append(_read(folder, source, profile))
    parts.sort(key=lambda p: p.document.document_id)
    return parts


def development_inputs(folder):
    bundle = folder / "native"
    render_demo(bundle)
    library = bundle / "knowledge"
    knowledge = compile_knowledge(
        KnowledgeInputs.model_validate_json((library / "knowledge-inputs.json").read_bytes()),
        directory=library,
    ).validated_snapshot()
    extra = folder / "prose"
    render_extra(extra, bundle / "orders/E01/logic.xlsx")
    cases = []
    for name, family in [
        ("E01", "shelf-dial"),
        ("complete", "shelf-dial"),
        ("M39-r1", "route-tag"),
        ("M35-r1", "paired-beacons"),
        ("tail", "shelf-dial"),
    ]:
        path = bundle / "orders" / name
        if name == "tail":
            path = extra / "tail"
            new = path / "logic.xlsx"
            (doc,) = cases[0].order.source_documents
            digest = hashlib.sha256(new.read_bytes()).hexdigest()
            data = doc.model_copy(
                update={
                    "original_path": str(new),
                    "byte_hash": "sha256:" + digest,
                    "document_id": order_id("DOC", "logic", doc.business_revision, digest),
                }
            )
            order = read_order_sources([data], knowledge)
        else:
            order = load_native_order(path, knowledge)
        parsed = tuple(_read(path, d, mica_layout(d.role)) for d in order.source_documents)
        cases.append(DevelopmentOrder(name, family, "compare", parsed, order))
    for name, (revision, _, _) in EXTRA.items():
        parts = _context_order(extra / revision, revision)
        context = OrderContext(
            order_snapshot_id=order_id("ORDER", [p.document for p in parts]),
            catalog_function_ids=knowledge.function_ids,
        )
        order = resolve_links(interpret_order(parts, context), AliasRegistry())
        stage, family = ("link", "route-tag") if len(parts) > 1 else ("extract", "shelf-dial")
        cases.append(DevelopmentOrder(name, family, stage, tuple(parts), order))
    return knowledge, tuple(cases)
