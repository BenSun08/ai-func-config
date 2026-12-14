"""Immutable decision content. Validation, timing and run traces stay separate."""

from uuid import NAMESPACE_URL, uuid5

from busconfig.domain.contracts import (
    DecisionPayload,
    DecisionRevision,
    KnowledgeSnapshot,
    LinkedOrder,
    SelectionPlan,
)
from busconfig.domain.serialization import canonical_hash


def decision_from_plan(
    order: LinkedOrder,
    plan: SelectionPlan,
    knowledge: KnowledgeSnapshot,
    *,
    input_generation: int = 0,
    parent_revision_id: str | None = None,
    decision_revision_id: str | None = None,
) -> DecisionRevision:
    references = {a.assertion_id for a in order.assertions}
    references.update(b.block_id for b in order.source_blocks)
    references.update(
        r.requirement_id for r in (*order.requirements, *plan.active_derived_requirements)
    )
    references.update(link.link_id for link in order.links)
    references.update(ref for d in order.demand_evidence for ref in d.evidence_ids)
    references.update(ref for e in plan.dependency_edges for ref in e.evidence_ids)
    references.update(ref for c in plan.coverage_claims for ref in c.result.evidence_ids)
    if order.context:
        references.update(t.document.document_id for t in order.context.selection_sources)
    if order.context and order.context.review:
        references.add(canonical_hash(order.context.review))
        references.update(c.request_hash for c in order.context.review.active_records())
    payload = DecisionPayload(
        order_snapshot_id=order.order_snapshot_id,
        knowledge_snapshot_id=knowledge.snapshot_id,
        input_generation=input_generation,
        parent_revision_id=parent_revision_id,
        selections=plan.selections,
        facts=order.facts,
        assessments=plan.assessments,
        issues=plan.issues,
        evidence_ids=tuple(references),
    )
    return DecisionRevision(
        decision_revision_id=decision_revision_id
        or str(uuid5(NAMESPACE_URL, canonical_hash(payload))),
        payload=payload,
    )
