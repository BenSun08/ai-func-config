"""The replay bundle is a separate append-only artifact, outside the decision hash."""

from busconfig.domain.contracts import (
    AssessmentPreparation,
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
    decisions = order.context.selection_sources if order.context else ()
    return OrderSnapshot(
        order_id=order_id,
        snapshot_id=order.order_snapshot_id,
        input_generation=generation,
        documents=(*order.source_documents, *(record.document for record in decisions)),
        context={} if context is None else context,
    )


class RevisionEvidence(VersionedModel):
    order: LinkedOrder
    discovery: DiscoveryTrace
    preparation: AssessmentPreparation
    plan: SelectionPlan
    validated_plan_hash: Digest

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
        source = input_snapshot(
            item.order_id, item.input_generation, self.order, context=item.context
        )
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
