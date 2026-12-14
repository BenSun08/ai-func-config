"""Restricted order-side proposals. Never insert model data into the resolved ledger."""

from typing import Literal

from busconfig.domain.contracts import (
    AliasRegistry,
    DomainModel,
    LinkProposalSet,
    OrderContext,
    OrderExtractionProposal,
    OrderInterpretation,
    ParseResult,
    Requirement,
    SourceAssertion,
    SourceSpan,
    TextSpan,
    ValueState,
)
from busconfig.domain.order_linking import derive_links
from busconfig.domain.order_sources import LABEL_FIELDS, is_function_id, issue, order_id
from busconfig.domain.serialization import canonical_hash
from busconfig.models.client import ModelClient, ModelFailure
from busconfig.models.contracts import prompt, query, require_coverage
from busconfig.orders.interpreter import interpret_order

Intent = Literal["REQUIRE", "EXCLUDE", "CONTROL", "ATTRIBUTE", "UNPARSED"]


class _Reading(DomainModel):
    ref: str
    quote: str
    intent: Intent
    function_id: str
    alternatives: tuple[Intent, ...]


class _Extract(DomainModel):
    items: tuple[_Reading, ...]


class _Pair(DomainModel):
    pair: str
    evidence: tuple[str, ...]


class _Links(DomainModel):
    proposed: tuple[_Pair, ...]
    alternatives: tuple[_Pair, ...]


EXTRACT = prompt("order_extract", _Extract)
LINK = prompt("link_proposal", _Links)


def _note(code, scope, evidence):
    return issue(
        code,
        scope,
        "human-review",
        evidence,
        "Check the original order and resolve the interpretation independently.",
    )


def _targets(order):
    blocks = {b.block_id: b for b in order.source_blocks}
    documents = {d.document_id: d for d in order.source_documents}
    primary = {a.assertion_id: a for a in order.assertions}
    eligible = {}
    fields = {}
    for a in order.assertions:
        if (
            a.statement_scope == "CURRENT_ORDER"
            and a.review_state != "REJECTED"
            and a.origin == "NATIVE_DOCUMENT"
            and a.property
            in (*LABEL_FIELDS, "Location", "Component ID", "Function ID", "Current connection")
            and all(blocks[b].effective_status == "CURRENT" for b in a.source_block_ids)
        ):
            fields.setdefault(a.subject_id, {})[a.property] = a.value
    records = []
    for c in order.clauses:
        b = blocks[c.source_span.block_id]
        if (
            c.statement_scope != "CURRENT_ORDER"
            or b.effective_status != "CURRENT"
            or c.disposition != "UNRESOLVED"
            or not c.raw_text.strip()
            or len(c.assertion_ids) != 1
            or not c.subject_id
        ):
            continue
        native = primary[c.assertion_ids[0]]
        if (
            native.origin != "NATIVE_DOCUMENT"
            or native.review_state == "REJECTED"
            or native.value_state != ValueState.KNOWN
            or type(native.value) is not str
        ):
            continue
        scope = fields.get(c.subject_id, {})
        pins = {
            v
            for k, v in scope.items()
            if k in (*LABEL_FIELDS, "Function ID") and type(v) is str and is_function_id(v)
        }
        ref = f"S{len(records) + 1}"
        eligible[ref] = (c, pins)
        doc = documents[b.document_id]
        records.append(
            {
                "ref": ref,
                "document": doc.document_id,
                "revision": doc.business_revision,
                "scope": c.statement_scope,
                "locator": b.locator,
                "row": scope,
                "text": c.raw_text,
                "source_text": b.raw_text,
                "span": c.source_span.text_span,
                "field": native.property,
            }
        )
    return eligible, records


def _project(order, targets, readings):
    require_coverage([r.ref for r in readings.items], targets, "INVALID_SOURCE_REFERENCE")
    assertions, requirements, spans, alternatives, issues = [], [], [], [], []
    scope = order.order_snapshot_id
    for item in readings.items:
        clause, pins = targets[item.ref]
        if item.quote != clause.raw_text:
            raise ModelFailure("INVALID_SOURCE_SPAN")
        if (
            len(set(item.alternatives)) != len(item.alternatives)
            or item.intent in item.alternatives
        ):
            raise ModelFailure("DUPLICATE_PROPOSAL")
        alternatives.extend(f"{clause.clause_id} {a}" for a in item.alternatives)
        span = clause.source_span
        spans.append(span)
        refs = (clause.clause_id, span.block_id)
        if item.intent == "UNPARSED":
            if item.function_id:
                raise ModelFailure("INVALID_FUNCTION_ID")
            issues.append(_note("UNPARSED_REQUIREMENT", scope, refs))
            continue
        if item.function_id not in order.context.catalog_function_ids:
            raise ModelFailure("INVALID_FUNCTION_ID")
        if pins and pins != {item.function_id}:
            raise ModelFailure("SOURCE_FUNCTION_MISMATCH")
        # Keep the reading as an interpretation, never a KNOWN fact or reviewed absence.
        assertion_id = order_id("PROPOSAL", scope, span, item)
        action = f"{item.intent} {item.function_id}"
        assertions.append(
            SourceAssertion(
                assertion_id=assertion_id,
                subject_id=clause.subject_id,
                property=action,
                source_block_ids=(span.block_id,),
                statement_scope="CURRENT_ORDER",
                value_state=ValueState.MISSING,
                raw_text=clause.raw_text,
                origin="MODEL_PROPOSAL",
            )
        )
        if item.intent in {"REQUIRE", "CONTROL"}:
            requirements.append(
                Requirement(
                    requirement_id=order_id("PROPOSED-REQ", assertion_id),
                    order_snapshot_id=scope,
                    scope=clause.subject_id,
                    condition="UNRESOLVED",
                    action=action,
                    timing=None,
                    source_assertion_ids=(assertion_id,),
                    extraction_status="PROPOSED",
                )
            )
        issues.append(_note("MODEL_REVIEW_REQUIRED", scope, refs))
    return OrderExtractionProposal(
        assertions=tuple(assertions),
        requirements=tuple(requirements),
        source_spans=tuple(spans),
        alternatives=tuple(alternatives),
        issues=tuple(issues),
    )


def propose_order_interpretation(
    parsed: list[ParseResult],
    context: OrderContext,
    client: ModelClient,
) -> OrderExtractionProposal:
    """Only current, unresolved native text is eligible. Keep all source-side blockers."""
    empty = OrderExtractionProposal(
        assertions=(), requirements=(), source_spans=(), alternatives=(), issues=()
    )
    scope = context.order_snapshot_id
    if any(
        p.configurations or p.document.role not in {"logic", "pins", "switches", "trim"}
        for p in parsed
    ):
        return empty.model_copy(update={"issues": (_note("NOT_ORDER_SOURCE", scope, ()),)})
    order = interpret_order(parsed, context)
    targets, records = _targets(order)
    if not records:
        return empty.model_copy(update={"issues": order.issues})
    payload = {
        "snapshot": scope,
        "functions": context.catalog_function_ids,
        "signals": context.signal_ids,
        "clauses": records,
    }
    coverage = tuple(c.clause_id for c, _ in targets.values())
    try:
        result = query(
            client,
            EXTRACT,
            payload,
            lambda d: _project(order, targets, d),
            coverage=coverage,
            packet_hash=canonical_hash(payload),
        )
    except ModelFailure as failure:
        result = empty.model_copy(update={"issues": (_note(failure.code, scope, coverage),)})
    return result.model_copy(update={"issues": order.issues + result.issues})


def _link_choices(order, aliases):
    links = derive_links(order, aliases, ())["links"]
    allowed = {
        f"P{i}": link
        for i, link in enumerate((x for x in links if x.disposition == "UNCERTAIN"), 1)
    }
    if not allowed:
        return {}, {}, {}, {}
    # Keep current prose with its entity. A mention of front/rear may be the
    # only useful distinction, even if no template could parse that clause.
    active = {b.block_id for b in order.source_blocks if b.effective_status == "CURRENT"}
    clues = {}
    for a in order.assertions:
        if (
            a.origin == "NATIVE_DOCUMENT"
            and a.property in {"Control description", "Loom note"}
            and a.statement_scope == "CURRENT_ORDER"
            and a.review_state != "REJECTED"
            and a.value_state == ValueState.KNOWN
            and active.issuperset(a.source_block_ids)
        ):
            clues.setdefault(a.subject_id, set()).update(a.source_block_ids)
    for key, link in allowed.items():
        evidence = set(link.evidence_ids)
        evidence.update(clues.get(link.source_entity_id, ()))
        evidence.update(clues.get(link.target_entity_id, ()))
        allowed[key] = link.model_copy(update={"evidence_ids": tuple(sorted(evidence))})
    cited = {e for link in allowed.values() for e in link.evidence_ids}
    refs = {ref: f"B{i}" for i, ref in enumerate(sorted(cited), 1)}
    blocks = {b.block_id: b for b in order.source_blocks if b.block_id in cited}
    subjects = {
        s for link in allowed.values() for s in (link.source_entity_id, link.target_entity_id)
    }
    names = {s: f"D{i}" for i, s in enumerate(sorted(subjects), 1)}
    observations = []
    revisions = {d.document_id: d.business_revision for d in order.source_documents}
    for a in order.assertions:
        block = blocks.get(a.source_block_ids[0])
        if (
            not block
            or a.subject_id not in subjects
            or a.statement_scope != "CURRENT_ORDER"
            or a.origin != "NATIVE_DOCUMENT"
        ):
            continue
        observations.append(
            {
                "device": names[a.subject_id],
                "ref": refs[block.block_id],
                "field": a.property,
                "text": block.raw_text,
                "locator": block.locator,
                "document": block.document_id,
                "revision": revisions[block.document_id],
                "scope": a.statement_scope,
            }
        )
    reviewed = [
        {
            "ref": refs[a.source_ref],
            "label": a.label,
            "profile": a.layout_profile,
            "location": a.location,
            "entity": a.entity_id,
            "function": a.function_id,
        }
        for a in aliases.aliases
        if a.source_ref in refs
    ]
    reviewed.extend(
        {
            "ref": refs[p.source_ref],
            "subject": p.subject,
            "profile": p.layout_profile,
            "function": p.function_id,
        }
        for p in aliases.completeness_policies
        if p.source_ref in refs
    )
    pairs = [
        {
            "pair": key,
            "left": names[link.source_entity_id],
            "right": names[link.target_entity_id],
            "evidence": [refs[e] for e in link.evidence_ids],
            "basis": link.method,
        }
        for key, link in allowed.items()
    ]
    payload = {
        "snapshot": order.order_snapshot_id,
        "pairs": pairs,
        "observations": observations,
        "reviewed_aliases": reviewed,
    }
    return allowed, refs, blocks, payload


def _validate_links(order, allowed, refs, blocks, data):
    all_choices = data.proposed + data.alternatives
    require_coverage([c.pair for c in all_choices], allowed, "INVALID_LINK_ID")
    used = set()
    for choice in all_choices:
        link = allowed[choice.pair]
        if tuple(sorted(choice.evidence)) != tuple(sorted(refs[e] for e in link.evidence_ids)):
            raise ModelFailure("INVALID_SOURCE_REFERENCE")
        if choice in data.proposed:
            pair = {link.source_entity_id, link.target_entity_id}
            if pair & used or link.method != "INSUFFICIENT_SCOPE":
                raise ModelFailure("COMPETING_LINKS")
            used.update(pair)
    spans = tuple(
        SourceSpan(block_id=key, text_span=TextSpan(start=0, end=len(block.raw_text)))
        for key, block in sorted(blocks.items())
    )

    def project(items):
        return tuple(allowed[c.pair].model_copy(update={"method": "MODEL_PROPOSAL"}) for c in items)

    return LinkProposalSet(
        proposed_links=project(data.proposed),
        alternatives=project(data.alternatives),
        source_spans=spans,
        issues=(_note("AMBIGUOUS_JOIN", order.order_snapshot_id, tuple(refs)),),
    )


def propose_links(
    order: OrderInterpretation, aliases: AliasRegistry, client: ModelClient
) -> LinkProposalSet:
    """Offer scoped alternatives without promoting any of them into the order."""
    empty = LinkProposalSet(proposed_links=(), source_spans=(), alternatives=(), issues=())
    allowed, refs, blocks, payload = _link_choices(order, aliases)
    if not allowed:
        return empty
    try:
        return query(
            client,
            LINK,
            payload,
            lambda d: _validate_links(order, allowed, refs, blocks, d),
            coverage=tuple(link.link_id for link in allowed.values()),
        )
    except ModelFailure as failure:
        return empty.model_copy(
            update={"issues": (_note(failure.code, order.order_snapshot_id, tuple(refs)),)}
        )
