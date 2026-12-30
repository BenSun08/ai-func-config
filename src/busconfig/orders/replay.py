"""Re-derive supported requirements and properties from scoped native spans."""

import re

from busconfig.domain import behavior_evidence
from busconfig.domain.contracts import ValueState, XlsxLocator
from busconfig.domain.invariants import source_block_id
from busconfig.domain.order_sources import SCHEDULE_PARSER, issue, order_id, schedule_marker
from busconfig.domain.serialization import canonical_json
from busconfig.orders import mica_v2
from busconfig.orders.interpreter import _ledger, native_requirement, valid_schedule
from busconfig.orders.mica import COLUMNS, parse_mica, projections, valid_native_identity
from busconfig.orders.templates import REGISTRY_VERSION, parse_clause


def _identity(doc, block):
    loc = block.locator
    if not isinstance(loc, XlsxLocator) or len(loc.cells) != 1:
        return None
    text = re.sub(r"^[A-Z]+", "", loc.cells[0])
    if len(text) > 7 or int(text) > 1048576:
        return None
    return order_id(
        "ROW", doc.document_id, doc.byte_hash, doc.business_revision, loc.sheet, int(text)
    )


def _matches_cell(doc, b, a):
    if not (
        b.block_id == source_block_id(doc, b.locator)
        and a.origin == "NATIVE_DOCUMENT"
        and a.review_state != "REJECTED"
        and a.source_block_ids[0] == b.block_id
        and a.subject_id == _identity(doc, b)
        and a.property == b.formatting.get("header")
        and a.statement_scope == b.formatting.get("statement_scope")
        and a.raw_text == b.raw_text
    ):
        return False
    if doc.parser_version == SCHEDULE_PARSER and (state := schedule_marker(b.raw_text)):
        return a.value_state == state
    if not b.raw_text or b.raw_text.strip() == "/":
        return a.value_state in {ValueState.MISSING, ValueState.NOT_APPLICABLE}
    types = {"s": (str,), "inlineStr": (str,), "n": (int, float), "b": (bool,)}
    return (
        a.value_state == ValueState.KNOWN
        and b.raw_text == str(a.value)
        and type(a.value) in types.get(b.formatting.get("data_type"), ())
    )


def replay_issue(order):
    """Replay the whole native ledger before scoping it to individual devices."""
    documents = {d.document_id: d for d in order.source_documents}
    claims = {a.assertion_id: a for a in order.assertions}
    primary = {}
    bad = {
        d.document_id
        for d in documents.values()
        if not valid_native_identity(d, order.source_blocks)
    }
    if not valid_schedule(order):
        bad.add(order.order_snapshot_id)
    for b in order.source_blocks:
        doc = documents[b.document_id]
        if (doc.parser_version == SCHEDULE_PARSER) != (
            b.formatting.get("schedule") == SCHEDULE_PARSER
        ):
            bad.add(b.block_id)
        ref = order_id("ASSERT", doc.parser_version, doc.layout_profile, b.block_id)
        a = claims.pop(ref, None)
        if a:
            primary[b.block_id] = a
        if (
            b.effective_status == "CURRENT"
            and b.formatting.get("statement_scope")
            and (not a or not _matches_cell(doc, b, a))
        ):
            bad.add(b.block_id)
    active = {b.block_id: b for b in order.source_blocks if b.effective_status == "CURRENT"}
    # Reconstruct the profile's controlling cell independently of the
    # assertion. An erased flag and a simultaneous downgrade to MISSING
    # must not agree simply because both edits removed evidence.
    false_flags = {
        (a.subject_id, a.statement_scope, a.property): key
        for key, a in primary.items()
        if key in active and a.value is False
    }
    for key, assertion in primary.items():
        if key not in active:
            continue
        b = active[key]
        field = b.formatting.get("blank_inapplicable_if_false")
        blank = not b.raw_text or b.raw_text.strip() == "/"
        flag = (
            false_flags.get((assertion.subject_id, assertion.statement_scope, field))
            if type(field) is str
            else None
        )
        expected = (flag,) if blank and flag else ()
        explicit_na = (
            documents[b.document_id].parser_version == SCHEDULE_PARSER
            and schedule_marker(b.raw_text) == ValueState.NOT_APPLICABLE
        )
        if assertion.source_block_ids[1:] != expected or (
            assertion.value_state == ValueState.NOT_APPLICABLE
        ) != (bool(expected) or explicit_na):
            bad.add(key)
    extended = order.context.language_profile == "mica-v1" and any(
        doc.layout_profile in mica_v2.HEADERS for doc in documents.values()
    )
    clauses, derived, requirements, blockers = _ledger(
        order,
        order.context,
        frozenset(order.context.signal_ids),
        primary=primary,
        extended=extended,
    )
    if order.context.language_profile == "mica-v1":
        if order.context.link_policy:
            try:
                mica_v2.check_review(order)
            except mica_v2.InvalidReviewedFact:
                bad.update(r.request_hash for r in order.context.review.facts)
        # Linking rechecks derived issues from retained import issues. Also
        # verify the interpretation blockers against the original cells.
        retained = {i.issue_id: i for i in order.issues}
        bad.update(i.issue_id for i in blockers if retained.get(i.issue_id) != i)
    for actual, expected, field in (
        (order.clauses, clauses, "clause_id"),
        (claims.values(), derived, "assertion_id"),
        (order.requirements, requirements, "requirement_id"),
    ):
        left = {getattr(x, field): canonical_json(x) for x in actual}
        right = {getattr(x, field): canonical_json(x) for x in expected}
        bad.update(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
    if bad:
        return issue(
            "SOURCE_REPLAY_MISMATCH",
            order.order_snapshot_id,
            "order-sources",
            bad,
            "Rebuild identity, assertions and requirements from the retained native sources.",
        )


class NativeEvidence:
    def __init__(self, context):
        self.intact = context.projection_hash == context.projection_digest() and not any(
            i.code == "SOURCE_REPLAY_MISMATCH" for i in context.issues
        )
        self.assertions = {a.assertion_id: a for a in context.assertions}
        self.blocks = {b.block_id: b for b in context.source_blocks}
        self.documents = {d.document_id: d for d in context.source_documents}
        self.extended = any(d.layout_profile in mica_v2.HEADERS for d in context.source_documents)
        self.reviewed = {
            r.fact_id: r for r in context.reviewed_facts if r.function_id == context.function_id
        }
        self.signals = frozenset(context.signal_ids)
        self.snapshot = context.order_snapshot_id
        self.support = set()
        self.requirements = {}
        self.subjects = {}
        for link in context.links:
            if link.disposition == "ACCEPTED":
                ends = (link.source_entity_id, link.target_entity_id)
                for key in ends:
                    self.subjects[key] = min(*ends, self.subjects.get(key, key))
        self.block_support = set()
        self.domain_owners = set()
        if not self.intact:
            return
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
            if c.requirement_id and (parsed := self._parse(c, b)):
                if (
                    parsed.kind == "BEHAVIOR" or parsed.kind == "DEMAND" and parsed.value is True
                ) and (parsed.kind == c.kind and parsed.template_id == c.template_id):
                    expected = native_requirement(
                        self.snapshot, c.clause_id, c.subject_id, c.assertion_ids, parsed
                    )
                    self.requirements[expected.requirement_id] = expected
        self.block_support.difference_update(blocked)
        domain = context.behavior_domain
        if domain and domain.evidence_ids:
            clauses = tuple(item.clause for item in context.excerpts)
            self.domain_owners = behavior_evidence.owners(context, clauses, self.subjects, domain)

    def _parse(self, c, b):
        profile = self.documents[b.document_id].layout_profile
        if (c.template_id or "").startswith("mica."):
            parsed = parse_mica(
                profile, b.formatting.get("header"), c.raw_text, b.formatting.get("data_type")
            )
        else:
            parsed = parse_clause(c.raw_text, self.signals)
        if (self.extended or profile in COLUMNS) and not mica_v2.valid_claim(
            parsed, extended=self.extended
        ):
            return None
        return parsed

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
        return c.subject_id is not None and _identity(doc, b) == c.subject_id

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
        if c.projects_values and (c.template_id or "").startswith("mica."):
            parsed = self._parse(c, b)
            if not parsed or parsed.template_id != c.template_id or parsed.kind != c.kind:
                return False
            expected = projections(parsed, c.clause_id, c.subject_id, b.block_id, c.raw_text)
            return tuple(x.assertion_id for x in expected) == c.assertion_ids and any(
                canonical_json(a) == canonical_json(x) for x in expected
            )
        if c.template_id in {"property-v1", "property-json-v1"}:
            parsed = self._parse(c, b)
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
        return a.assertion_id == order_id(
            "ASSERT", doc.parser_version, doc.layout_profile, b.block_id
        ) and _matches_cell(doc, b, a)

    def verified(self, requirement):
        return canonical_json(self.requirements.get(requirement.requirement_id)) == canonical_json(
            requirement
        )

    def supports_review(self, fact):
        edit = self.reviewed.get(fact.fact_id)
        if (
            not self.intact
            or not edit
            or not fact.assertion_ids
            or fact.review_state != "CONFIRMED"
            or fact.resolution_method != edit.request_hash
            or edit.assertion_ids != fact.assertion_ids
            or edit.property != fact.property
            or edit.subject_id != fact.subject_id
            or fact.value_state != ValueState.KNOWN
            or canonical_json(edit.value) != canonical_json(fact.value)
        ):
            return False
        for ref in fact.assertion_ids:
            a = self.assertions[ref]
            if (
                a.statement_scope != "CURRENT_ORDER"
                or a.review_state == "REJECTED"
                or self.subjects.get(a.subject_id, a.subject_id) != fact.subject_id
                or any(self.blocks[b].effective_status != "CURRENT" for b in a.source_block_ids)
            ):
                return False
        return True

    def supports_fact(self, ref, fact):
        if fact.fact_id in self.reviewed:
            return ref in fact.assertion_ids and self.supports_review(fact)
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
