"""Re-derive supported requirements and properties from scoped native spans."""

import re

from busconfig.domain.contracts import ValueState, XlsxLocator
from busconfig.domain.order_sources import order_id
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.orders.interpreter import native_requirement
from busconfig.orders.templates import REGISTRY_VERSION, parse_clause


class NativeEvidence:
    def __init__(self, context):
        self.assertions = {a.assertion_id: a for a in context.assertions}
        self.blocks = {b.block_id: b for b in context.source_blocks}
        self.documents = {d.document_id: d for d in context.source_documents}
        self.signals = frozenset(context.signal_ids)
        self.snapshot = context.order_snapshot_id
        self.support = set()
        self.requirements = {}
        self.keys = {}
        self.subjects = {}
        for link in context.links:
            if link.disposition == "ACCEPTED":
                ends = (link.source_entity_id, link.target_entity_id)
                for key in ends:
                    self.subjects[key] = min(*ends, self.subjects.get(key, key))
        self.block_support = set()
        blocked = set()
        for item in context.excerpts:
            c = item.clause
            b = self.blocks[c.source_span.block_id]
            if (
                item.role != "SUPPORT"
                or not c.assertion_ids
                or not self._located(c, b)
                or not all(self._verified(self.assertions[ref], c, b) for ref in c.assertion_ids)
            ):
                blocked.add(b.block_id)
                continue
            self.support.update(c.assertion_ids)
            self.block_support.add(b.block_id)
            self.keys[c.clause_id] = c
            if c.requirement_id and (parsed := parse_clause(c.raw_text, self.signals)):
                if (
                    parsed.kind == "BEHAVIOR" or parsed.kind == "DEMAND" and parsed.value is True
                ) and (parsed.kind == c.kind and parsed.template_id == c.template_id):
                    expected = native_requirement(
                        self.snapshot, c.clause_id, c.subject_id, c.assertion_ids, parsed
                    )
                    self.requirements[expected.requirement_id] = expected
        self.block_support.difference_update(blocked)

    def _located(self, c, b):
        if (
            b.effective_status != "CURRENT"
            or not isinstance(b.locator, XlsxLocator)
            or b.formatting.get("statement_scope") != "CURRENT_ORDER"
            or c.disposition != "PARSED"
            or c.statement_scope != "CURRENT_ORDER"
            or c.clause_id != order_id("CLAUSE", self.snapshot, REGISTRY_VERSION, c.source_span)
        ):
            return False
        doc = self.documents[b.document_id]
        row_text = re.sub(r"^[A-Z]+", "", b.locator.cells[0])
        if len(row_text) > 7 or int(row_text) > 1048576:
            return False
        row = int(row_text)
        native = order_id(
            "ROW", doc.document_id, doc.byte_hash, doc.business_revision, b.locator.sheet, row
        )
        return native == c.subject_id

    def _verified(self, a, c, b):
        if (
            a.origin != "NATIVE_DOCUMENT"
            or a.review_state == "REJECTED"
            or a.statement_scope != "CURRENT_ORDER"
            or a.source_block_ids[0] != b.block_id
            or a.subject_id != c.subject_id
            or a.value_state != ValueState.KNOWN
        ):
            return False
        if c.template_id in {"property-v1", "property-json-v1"}:
            parsed = parse_clause(c.raw_text, self.signals)
            return (
                parsed
                and parsed.kind == "FACT"
                and parsed.template_id == c.template_id
                and parsed.key == a.property
                and a.assertion_id == order_id("ASSERT", c.clause_id)
                and c.raw_text == a.raw_text
                and canonical_json(a.value) == canonical_json(parsed.value)
            )
        doc = self.documents[b.document_id]
        expected = canonical_hash((doc.parser_version, doc.layout_profile, b.block_id))
        kind = b.formatting.get("data_type")
        types = {"s": (str,), "inlineStr": (str,), "n": (int, float), "b": (bool,)}
        return (
            a.assertion_id == "ASSERT-" + expected.removeprefix("sha256:")
            and a.property == b.formatting.get("header")
            and a.raw_text == b.raw_text == str(a.value)
            and type(a.value) in types.get(kind, ())
        )

    def verified(self, requirement):
        return canonical_json(self.requirements.get(requirement.requirement_id)) == canonical_json(
            requirement
        )

    def supports_fact(self, ref, fact):
        a = self.assertions[ref]
        return (
            self.comparable(ref, fact.subject_id)
            and a.property == fact.property
            and canonical_json(a.value) == canonical_json(fact.value)
            and fact.review_state != "REJECTED"
        )

    def comparable(self, ref, subject):
        native = self.assertions[ref].subject_id
        return ref in self.support and self.subjects.get(native, native) == subject
