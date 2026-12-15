"""Reapply scoped, immutable reviewer evidence alongside original claims."""

from collections.abc import Mapping

from busconfig.domain.contracts import (
    CandidateCheck,
    DemandEvidence,
    ManualVerification,
    ReviewState,
    ValidationReport,
    ValueState,
)
from busconfig.domain.order_sources import order_id
from busconfig.domain.serialization import canonical_hash

# Only a native, unfilled scalar slot can gain a projected property by review.
# Identity, signatures and exclusions have their own evidence policies.
MISSING_MICA = {
    "Socket": "socket",
    "Current connection": "binding",
    "Preferred lens": "lens",
    "Reset on CLEAR": "resets_on_clear",
    "Mechanism": "mechanism",
}


def _verified_pass(check: CandidateCheck, record: ManualVerification) -> bool:
    if (
        record.conclusion != "PASS"
        or check.outcome != "PASS"
        or check.applicable is not True
        or check.reason != "SCOPED_MANUAL_VERIFICATION"
        or check.verification_scope != record.tested_scope
        or record.request_hash not in check.evidence_ids
    ):
        return False
    # Undo only the v1 verification projection. The recorded pre-review digest
    # binds the original subject, comparator, typed operands and native sources.
    original = check.model_copy(
        update={
            "outcome": "UNKNOWN",
            "applicable": None,
            "verification_scope": None,
            "reason": "UNVERIFIED_BEHAVIOR",
            "evidence_ids": tuple(ref for ref in check.evidence_ids if ref != record.request_hash),
        }
    )
    return canonical_hash(original) == record.expected_check_hash


def manual_report_mismatch(
    review: ReviewState | None, selections: Mapping[str, str], report: ValidationReport
) -> bool:
    """A passing report must match every manual result to one selected subject."""
    if not report.approval_eligible:
        return False
    supported = {
        (c.config_revision_id, c.check_id): c
        for c in report.checks
        if c.method == "MANUAL_REVIEW" and c.outcome == "PASS"
    }
    for item in review.manual if review else ():
        if selections.get(item.function_id) != item.config_revision_id:
            continue
        check = supported.pop((item.config_revision_id, item.check_id), None)
        if check is None or not _verified_pass(check, item):
            return True
    return bool(supported)


def apply_fact_answers(order, facts, issues):
    review = order.context.review
    if not review or not review.facts:
        return facts, issues
    ledger = {item.fact_id: item for item in facts}
    resolved = dict(ledger)
    targets = set()
    for answer in review.facts:
        source = ledger.get(answer.source_fact_id)
        if (
            source is None
            or source.subject_id != answer.subject_id
            or source.assertion_ids != answer.assertion_ids
            or not answer.assertion_ids
            or answer.value is None
        ):
            raise ValueError("Invalid reviewed assertion scope")
        key = source.property
        if source.value_state == ValueState.MISSING and order.context.language_profile == "mica-v1":
            key = MISSING_MICA.get(key, key)
        target = order_id("FACT", order.order_snapshot_id, source.subject_id, key)
        if (
            answer.property != key
            or answer.fact_id != target
            or target in ledger
            and target != source.fact_id
        ):
            raise ValueError("Invalid reviewed fact identity")
        resolved[target] = source.model_copy(
            update={
                "fact_id": target,
                "property": key,
                "value_state": ValueState.KNOWN,
                "value": answer.value,
                "review_state": "CONFIRMED",
                "resolution_method": answer.request_hash,
            }
        )
        targets.add(target)
    return tuple(resolved.values()), [i for i in issues if i.resolution_target not in targets]


class DemandConflict(ValueError):
    """Active claims do not permit this human applicability answer."""


def apply_demand_answers(order, result, claims, connections):
    review = order.context.review
    if not review or not review.demands:
        return result
    roots = {r.function_id: r for r in result["root_demands"]}
    bases = {b.function_id: b for b in result["demand_evidence"]}
    for answer in review.demands:
        owner = answer.function_id
        source = roots.get(owner)
        # An incomplete negative claim is insufficient for exclusion yet
        # still contradicts a positive answer. A Mica connection is not spare.
        if (
            not source
            or source.resolution == "CONFLICT"
            or source.demand_state != "UNDETERMINED"
            or any(c.required != answer.required for c in claims[owner])
            or not answer.required
            and connections.get(owner)
        ):
            raise DemandConflict("Reviewed demand contradicts the active sources")
        roots[owner] = source.model_copy(
            update={
                "demand_state": "REQUIRED" if answer.required else "NOT_REQUIRED",
                "resolution": "NEEDS_EVIDENCE" if answer.required else "EXCLUDED",
                "unresolved_questions": (),
            }
        )
        previous = bases.get(owner)
        bases[owner] = DemandEvidence(
            function_id=owner,
            evidence_ids=tuple(
                sorted(
                    {
                        answer.request_hash,
                        *connections.get(owner, ()),
                        *(previous.evidence_ids if previous else ()),
                    }
                )
            ),
            policy_id="REVIEWED_DEMAND",
        )
    return dict(
        result,
        root_demands=tuple(roots.values()),
        demand_evidence=tuple(bases[key] for key in sorted(bases)),
    )


def gap_supported(order, preparation, owner, knowledge, expected_hash):
    from busconfig.domain.serialization import canonical_hash

    # A local packet can omit unparsed material elsewhere in the order.
    if order.unresolved_items or order.residual_demands:
        return False
    packet = preparation.packets.get(owner)
    if not packet or not preparation.completeness.complete:
        return False
    context = packet.context
    search = packet.candidates.search
    family = preparation.assessments[context.context_hash]
    catalog = {r.config_revision_id for r in knowledge.config_revisions if r.function_id == owner}
    return (
        bool(family)
        and not context.unanswered_questions
        and not context.issues
        and search.complete
        and not search.budget_exhausted
        and canonical_hash(search) == expected_hash
        and set(search.searched_revision_ids) == catalog == {a.config_revision_id for a in family}
        and all(
            any(c.proven_failure for c in a.checks)
            and not any(
                c.outcome == "UNKNOWN" and c.decision_role == "REQUIRED_CONDITION" for c in a.checks
            )
            for a in family
        )
    )
