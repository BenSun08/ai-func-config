"""Prepare compact references without truncating a clause, exception or candidate."""

from busconfig.domain.contracts import EvidencePacket
from busconfig.domain.serialization import canonical_hash
from busconfig.models.client import ModelFailure
from busconfig.retrieval.candidates import replay_exclusion
from busconfig.validation.candidate import check_candidate


def _check(context, candidate):
    try:
        return check_candidate(context, candidate)
    except ValueError:
        raise ModelFailure("UNVERIFIED_COMPARISON") from None


def _verify_exclusion(context, exclusion):
    if not replay_exclusion(context, exclusion):
        raise ModelFailure("UNVERIFIED_COMPARISON")
    # A retrieval record alone cannot remove a revision from semantic review.
    # Require independent proof of the same contradiction for every recorded field.
    checks = _check(context, exclusion.candidate).checks
    for comparison in exclusion.comparisons:
        if not any(
            check.proven_failure
            and check.method == "EXACT_FIELD"
            and check.operands
            and check.operands.target == comparison.target
            and set(comparison.evidence_ids).issubset(check.evidence_ids)
            and canonical_hash(check.operands.order_value) == canonical_hash(comparison.order_value)
            and canonical_hash(check.operands.candidate_value)
            == canonical_hash(comparison.candidate_value)
            for check in checks
        ):
            raise ModelFailure("UNVERIFIED_COMPARISON")


def _active(packet):
    context = packet.context
    revisions = {c.config_revision_id: c for c in packet.candidates.candidates}
    checked = {a.config_revision_id: a for a in packet.assessments}
    if (
        not revisions
        or not context.requirements
        or not packet.candidates.search.complete
        or set(revisions) != set(checked)
        or packet.obligations
        or context.allocation_hash
        or not context.order_content_hash
        or not context.family_hash
    ):
        # Cross-function allocation needs its own connected validator. A single
        # advisory comparison can't stand in for the other participants.
        raise ModelFailure("INCOMPLETE_COMPARISON")
    if (
        context.projection_hash != context.projection_digest()
        or not packet.candidates.context_hash == context.context_hash
    ):
        raise ModelFailure("UNVERIFIED_COMPARISON")
    for excluded in packet.candidates.exclusions:
        _verify_exclusion(context, excluded)
    sources = {s.config_revision_id: s for s in packet.candidates.sources}
    for key, c in revisions.items():
        if c.function_id != context.function_id or not c.definition_ids or key not in sources:
            raise ModelFailure("INCOMPLETE_COMPARISON")
        regenerated = _check(context, c)
        if canonical_hash(regenerated) != canonical_hash(checked[key]):
            raise ModelFailure("UNVERIFIED_COMPARISON")
    return revisions, checked, sources


def _order(context, requirements):
    """R and O are packet-local handles. Native IDs remain in the lookup and output."""
    group_ids = {}
    records = []
    for i, (key, r) in enumerate(requirements.items(), 1):
        excerpts = [e for e in context.excerpts if e.clause.requirement_id == r.requirement_id]
        if (
            not excerpts
            or not r.source_assertion_ids
            or any(e.clause.statement_scope != "CURRENT_ORDER" for e in excerpts)
        ):
            raise ModelFailure("INCOMPLETE_COMPARISON")
        group = f"O{i}"
        group_ids[key] = (
            group,
            tuple(
                sorted(
                    {
                        r.requirement_id,
                        *r.source_assertion_ids,
                        *(e.clause.source_span.block_id for e in excerpts),
                        *(e.clause.clause_id for e in excerpts),
                    }
                )
            ),
        )
        records.append(
            {
                "requirement": key,
                "group": group,
                "action": r.action,
                "condition": r.condition,
                "timing": r.timing,
                "behavior": r.behavior,
                "properties": r.property_keys,
                "source": [e.clause.raw_text for e in excerpts],
                "status": r.extraction_status,
            }
        )
    return group_ids, records


def _definition(c, s, group, assessment, requirements):
    conditions = [s.function_heading, *s.function_preamble]
    clauses = [s.configuration_heading, *s.body]
    blocks = conditions + clauses
    if not c.definition_ids.issubset(b.block_id for b in blocks) or any(
        b.effective_status != "CURRENT" for b in blocks
    ):
        raise ModelFailure("INCOMPLETE_COMPARISON")
    reverse = {r.requirement_id: key for key, r in requirements.items()}
    return {
        "group": group,
        "revision": c.config_revision_id,
        "version": s.document.business_revision,
        "parent": [b.raw_text for b in conditions],
        "clauses": [b.raw_text for b in clauses],
        "applicability": c.applicability,
        "behavior": c.behavior,
        "formal": c.formal_behavior,
        "ports": c.ports,
        "resources": c.resources,
        "attributes": {
            key: [v.value_state, v.value, v.review_state] for key, v in c.attributes.items()
        },
        "eligible": assessment.eligible,
        "checks": [
            {
                "requirements": [reverse[r] for r in check.requirement_ids],
                "role": check.decision_role,
                "outcome": check.outcome,
                "comparator": check.comparator,
                "values": check.operands,
                "counterexample": check.counterexample,
                "reason": check.reason,
                "applies": check.applicable,
            }
            for check in assessment.checks
        ],
    }


class Frame:
    """The shared context and full allowed list stay identical across split parts."""

    def __init__(self, packet: EvidencePacket):
        self.packet_hash = canonical_hash(packet)
        self.function = packet.context.function_id
        self.revisions, self.checked, sources = _active(packet)
        context = packet.context
        self.evidence = context
        self.requirements = {f"R{i}": r for i, r in enumerate(context.requirements, 1)}
        self.order_groups, records = _order(context, self.requirements)
        self.definition_groups = {key: f"D{i}" for i, key in enumerate(self.revisions, 1)}
        self.views = {
            key: _definition(
                c, sources[key], self.definition_groups[key], self.checked[key], self.requirements
            )
            for key, c in self.revisions.items()
        }
        documents = {d.document_id: d.business_revision for d in context.source_documents}
        self.context = {
            "function_id": self.function,
            "allowed": tuple(self.revisions),
            "requirements": records,
            "order": [
                {
                    "document": b.document_id,
                    "version": documents[b.document_id],
                    "locator": b.locator,
                    "scope": b.formatting.get("statement_scope"),
                    "field": b.formatting.get("header"),
                    "effective": b.effective_status,
                    "text": b.raw_text,
                }
                for b in context.source_blocks
            ],
            "observations": [
                [f.subject_id, f.property, f.value_state, f.value, f.review_state]
                for f in context.facts
            ],
            "questions": context.unanswered_questions,
            "bindings": context.bindings,
            "rules": packet.rules,
            "behavior_domain": context.behavior_domain,
            "conditions": context.conditions,
            "open_comparisons": packet.candidates.open_comparisons,
            "issues": [i.code for i in context.issues],
        }

    def payload(self, targets):
        return {
            **self.context,
            "targets": targets,
            "response_slots": [
                {
                    "revision": target,
                    "required": [
                        {"requirement": r, "evidence": [group, self.definition_groups[target]]}
                        for r, (group, _) in self.order_groups.items()
                    ],
                }
                for target in targets
            ],
            "definitions": [self.views[key] for key in targets],
        }

    def obligations(self, targets):
        return tuple(
            canonical_hash((key, r.requirement_id))
            for key in targets
            for r in self.requirements.values()
        )
