"""Read-only decision and candidate projections. No inference, planning or storage writes."""

from fastapi import APIRouter, Request

from busconfig.api.boundary import FunctionSegment, PublicId
from busconfig.domain.contracts import Function
from busconfig.domain.diagnostics import public_issue_code
from busconfig.domain.order_sources import outdated_links
from busconfig.domain.reviews import manual_report_mismatch
from busconfig.domain.serialization import canonical_hash
from busconfig.persistence.artifacts import load_artifacts
from busconfig.persistence.records import Conflict, Missing
from busconfig.retrieval.evidence import build_order_evidence
from busconfig.review.clarifications import (
    can_confirm_gap,
    correctable_facts,
    fact_corrections_blocked,
)
from busconfig.validation import order as validator
from busconfig.validation.candidate import may_verify
from busconfig.workflow.stages import check_originals

router = APIRouter()


def _source_problem(store, documents):
    try:
        check_originals(store, documents)
    except Conflict as exc:
        if str(exc) not in {
            "ARTIFACT_MISMATCH",
            "WORKBOOK_POLICY_CHANGED",
            "WORKBOOK_READER_CHANGED",
        }:
            raise
        return str(exc)
    except OSError:
        return "STORAGE_UNAVAILABLE"
    return None


def decision_summary(a, store):
    data = a.decision.payload
    outdated = a.report.validator_version != validator.report_version(a.evidence.order)
    manual_mismatch = manual_report_mismatch(
        a.evidence.order.context.review, data.selections, a.report
    )
    source_problem = None
    state = "DRAFT"
    if not a.current:
        state = "SUPERSEDED"
    elif a.current_approval and a.approved:
        state = "APPROVED"
    elif outdated_links(a.evidence.order):
        source_problem = "WORKBOOK_READER_CHANGED"
    elif a.report.approval_eligible and not a.approval and not outdated and not manual_mismatch:
        # Preflight only a potential new signature, after releasing the DB snapshot.
        # Submission must still repeat the check for an already open page.
        source_problem = _source_problem(store, a.source.documents)
        if not source_problem:
            state = "REVIEW_READY"
    issues = {item.issue_id: item for item in (*data.issues, *a.report.issues)}
    linked = a.evidence.order
    return dict(
        order_id=a.state.order_id,
        decision_revision_id=a.decision.decision_revision_id,
        **data.model_dump(mode="json", exclude={"issues"}),
        payload_hash=a.decision.payload_hash,
        validation_hash=a.report.report_hash,
        state=state,
        approval=a.approval,
        approval_superseded=bool(a.current and a.approval and not a.current_approval),
        approval_eligible=a.report.approval_eligible,
        validation_outdated=outdated,
        manual_mismatch=manual_mismatch,
        signed_manual_mismatch=a.signed_manual_mismatch,
        source_problem=source_problem,
        current=a.current,
        can_approve=state == "REVIEW_READY" and not a.approval,
        actor=a.event.request.actor,
        reason=a.event.request.reason,
        action=a.event.request.action,
        created_at=a.event.occurred_at.isoformat(),
        issues=tuple(issues.values()),
        residual_demands=linked.residual_demands,
        documents=a.source.documents,
        clarifications=linked.clarifications,
        review=linked.context.review,
        impact=a.evidence.impact,
        report=a.report,
    )


def _check_view(check, *, manual=False):
    return dict(
        **check.model_dump(mode="json"),
        check_hash=canonical_hash(check),
        public_code=public_issue_code(check.reason) if check.reason else None,
        manual_available=manual,
    )


def _checks(packet):
    if not packet:
        return []
    output = []
    blocked = any(i.severity == "BLOCKING" for i in packet.context.issues)
    for assessment in packet.assessments:
        hard = any(item.proven_failure for item in assessment.checks)
        for check in assessment.checks:
            manual = not (blocked or hard) and may_verify(check, packet.context)
            output.append(_check_view(check, manual=manual))
    return output


def _excluded_checks(packet, preparation):
    # The compact comparison packet only retains candidates still in scope.
    # Whole-order issues can cite checks on hard exclusions in the pinned family.
    if not packet or not packet.candidates.exclusions:
        return {}
    excluded = {item.candidate.config_revision_id for item in packet.candidates.exclusions}
    return {
        record.config_revision_id: [_check_view(check) for check in record.checks]
        for record in preparation.assessments[packet.context.context_hash]
        if record.config_revision_id in excluded
    }


def function_detail(a, function_id):
    data = a.decision.payload
    assessment = next((x for x in data.assessments if x.function_id == function_id), None)
    if assessment is None:
        raise Missing("UNKNOWN_FUNCTION")
    proof = a.evidence
    packet = proof.preparation.packets.get(function_id)
    context = (
        packet.context
        if packet
        else build_order_evidence(proof.order, Function(function_id=function_id), a.knowledge)
    )
    review = proof.order.context.review
    if review:
        review = review.model_copy(
            update={
                group: tuple(
                    item for item in getattr(review, group) if item.function_id == function_id
                )
                for group in ("demands", "facts", "choices", "manual", "gaps")
            }
        )
    instances = [x for x in context.instances if x.function_id == function_id]
    search = packet.candidates.search if packet else None
    search_hash = canonical_hash(search) if search else None
    can_confirm = bool(
        a.current and search_hash and can_confirm_gap(proof, function_id, a.knowledge, search_hash)
    )
    definitions = {
        c.config_revision_id: c
        for c in a.knowledge.config_revisions
        if c.function_id == function_id
    }
    candidates = (
        [
            dict(
                config_revision_id=c.config_revision_id,
                eligible=c.eligible,
                evidence_sufficient=c.evidence_sufficient,
                issues=c.issues,
                selected=c.config_revision_id == data.selections.get(function_id),
                definition=definitions[c.config_revision_id],
            )
            for c in packet.assessments
        ]
        if packet
        else []
    )
    return dict(
        order_id=a.state.order_id,
        decision_revision_id=a.decision.decision_revision_id,
        input_generation=data.input_generation,
        function_id=function_id,
        current=a.current,
        selected=data.selections.get(function_id),
        assessment=assessment,
        knowledge_snapshot_id=data.knowledge_snapshot_id,
        instances=instances,
        candidates=candidates,
        search=search,
        search_hash=search_hash,
        can_confirm_gap=can_confirm,
        exclusions=packet.candidates.exclusions if packet else (),
        evidence=context.source_blocks,
        documents=context.source_documents,
        requirements=context.requirements,
        facts=context.facts,
        fact_corrections_blocked=fact_corrections_blocked(packet),
        correctable_facts=correctable_facts(proof.order, packet, instances) if a.current else {},
        differences=_checks(packet),
        excluded_checks=_excluded_checks(packet, proof.preparation),
        packet=packet,
        review=review,
        demand_evidence=[d for d in proof.order.demand_evidence if d.function_id == function_id],
    )


@router.get("/decisions/{revision_id}")
def decision(request: Request, revision_id: PublicId):
    runner = request.app.state.runner
    return decision_summary(load_artifacts(runner.repo, revision_id), runner.store)


@router.get("/decisions/{revision_id}/functions/{function_id}")
def function(request: Request, revision_id: PublicId, function_id: FunctionSegment):
    return function_detail(load_artifacts(request.app.state.runner.repo, revision_id), function_id)
