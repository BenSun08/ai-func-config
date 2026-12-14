"""The replay bundle is a separate append-only artifact, outside the decision hash."""

from pydantic import Field

from busconfig.domain.contracts import (
    AssessmentPreparation,
    ChangeImpact,
    Digest,
    LinkedOrder,
    OrderSnapshot,
    SelectionPlan,
    VersionedModel,
)
from busconfig.domain.decisions import decision_from_plan
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.persistence.records import Conflict
from busconfig.pipeline import Draft, check_components
from busconfig.retrieval.candidates import DiscoveryTrace


def input_snapshot(order_id: str, generation: int, order: LinkedOrder, *, context=None):
    if order.context is None:
        raise Conflict("EVIDENCE_MISMATCH")
    active = order.context.model_dump(mode="json")
    # Choice commands are scoped to decisions and change without a new input
    # generation. All material context remains pinned to the source snapshot.
    if review := order.context.review:
        if review.facts or review.demands or review.manual:
            inputs = review.model_copy(update={"choices": (), "gaps": ()})
            active["review"] = inputs.model_dump(mode="json")
        else:
            active.pop("review")
    if context is not None and canonical_json(context) != canonical_json(active):
        raise Conflict("EVIDENCE_MISMATCH")
    # The same document can participate in different baseline, dictionary,
    # signal, rule or date contexts. Pin the source-derived ledger as well.
    active["linked_order_v1"] = canonical_hash(order.model_dump(mode="json", exclude={"context"}))
    decisions = order.context.selection_sources
    return OrderSnapshot(
        order_id=order_id,
        snapshot_id=order.order_snapshot_id,
        input_generation=generation,
        documents=(*order.source_documents, *(record.document for record in decisions)),
        context=active,
    )


class RevisionEvidence(VersionedModel):
    order: LinkedOrder
    discovery: DiscoveryTrace
    preparation: AssessmentPreparation
    plan: SelectionPlan
    validated_plan_hash: Digest
    impact: ChangeImpact | None = Field(default=None, exclude_if=lambda v: v is None)

    @classmethod
    def from_draft(cls, draft: Draft):
        draft.check_binding()
        return cls(
            order=draft.order,
            discovery=draft.discovery,
            preparation=draft.preparation,
            plan=draft.plan,
            validated_plan_hash=draft.validated_plan_hash,
        )

    def check(self, item, revision, knowledge):
        payload = revision.payload
        source = input_snapshot(item.order_id, item.input_generation, self.order)
        try:
            check_components(
                self.order,
                self.discovery,
                self.preparation,
                self.plan,
                self.validated_plan_hash,
                revision,
            )
        except ValueError:
            raise Conflict("EVIDENCE_MISMATCH") from None
        expected = decision_from_plan(
            self.order,
            self.plan,
            knowledge,
            input_generation=item.input_generation,
            parent_revision_id=payload.parent_revision_id,
            decision_revision_id=revision.decision_revision_id,
        )
        if (
            canonical_json(source) != canonical_json(item)
            or canonical_hash(knowledge) != self.preparation.knowledge_hash
            or expected.payload_hash != revision.payload_hash
        ):
            raise Conflict("EVIDENCE_MISMATCH")
