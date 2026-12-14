"""Model labels need a complete native citation and independent semantic support."""

from typing import Literal

from busconfig.domain.contracts import (
    DomainModel,
    EvidencePacket,
    SemanticComparison,
    SemanticFinding,
)
from busconfig.models.client import ModelClient, ModelFailure
from busconfig.models.contracts import prompt, query, require_coverage
from busconfig.models.packet import Frame
from busconfig.validation.candidate import check_behavior_member


class _Claim(DomainModel):
    requirement: str
    outcome: Literal["AGREEMENT", "DIFFERENCE", "INSUFFICIENT_EVIDENCE"]
    evidence: tuple[str, ...]


class _Comparison(DomainModel):
    candidate_config_revision_id: str
    findings: tuple[_Claim, ...]
    recommendation: Literal["SUPPORT", "REJECT", "REVIEW"]


class _Response(DomainModel):
    function_id: str
    comparisons: tuple[_Comparison, ...]


COMPARE = prompt("candidate_compare", _Response)


def _finding(frame, revision, claim):
    requirement = frame.requirements[claim.requirement]
    group, order_ids = frame.order_groups[claim.requirement]
    definition = frame.revisions[revision]
    expected = {group, frame.definition_groups[revision]}
    if len(claim.evidence) != 2 or set(claim.evidence) != expected:
        raise ModelFailure("INVALID_EVIDENCE_ID")
    checks = [
        c
        for c in frame.checked[revision].checks
        if c.decision_role == "REQUIRED_CONDITION"
        and requirement.requirement_id in c.requirement_ids
    ]
    # A joint failure does not identify the failing clause. Recheck the
    # member against the same formal behavior, input domain and native row.
    # The original group still controls the candidate-level recommendation.
    try:
        checks = [
            check_behavior_member(frame.evidence, definition, requirement, c)
            if c.proven_failure
            and len(c.requirement_ids) > 1
            and c.method in {"TRUTH_TABLE", "EVENT_TRACE"}
            else c
            for c in checks
        ]
    except ValueError:
        raise ModelFailure("UNVERIFIED_COMPARISON") from None
    failed = [c for c in checks if c.proven_failure]
    if claim.outcome == "AGREEMENT":
        if failed:
            raise ModelFailure("HARD_FAILURE")
        if (
            requirement.extraction_status != "CONFIRMED"
            or not checks
            or not all(c.independently_supported for c in checks)
            or not any(c.outcome == "PASS" for c in checks)
        ):
            raise ModelFailure("UNSUPPORTED_CLAIM")
        summary = f"{len(checks)} required comparisons are independently supported."
    elif claim.outcome == "DIFFERENCE":
        if not failed:
            raise ModelFailure("UNSUPPORTED_CLAIM")
        summary = (
            "Required differences in "
            + ", ".join(sorted({c.operands.target if c.operands else c.comparator for c in failed}))
            + "."
        )
    else:
        summary = "The comparison needs human review of the cited evidence."
    references = set(order_ids) | definition.definition_ids
    references.update(e for c in checks for e in c.evidence_ids)
    return SemanticFinding(
        requirement_id=requirement.requirement_id,
        outcome=claim.outcome,
        evidence_ids=tuple(sorted(references)),
        summary=summary,
    )


def _one(frame, data):
    revision = data.candidate_config_revision_id
    assessment = frame.checked[revision]
    require_coverage(
        [f.requirement for f in data.findings], frame.requirements, "INVALID_REQUIREMENT_ID"
    )
    findings = tuple(_finding(frame, revision, c) for c in data.findings)
    outcomes = {f.outcome for f in findings}
    if data.recommendation == "SUPPORT":
        if any(c.proven_failure for c in assessment.checks):
            raise ModelFailure("HARD_FAILURE")
        if not assessment.eligible or outcomes != {"AGREEMENT"}:
            raise ModelFailure("UNSUPPORTED_CLAIM")
    if data.recommendation == "REJECT" and "DIFFERENCE" not in outcomes:
        raise ModelFailure("UNSUPPORTED_CLAIM")
    questions = tuple(
        f"Resolve evidence for {f.requirement_id}."
        for f in findings
        if f.outcome == "INSUFFICIENT_EVIDENCE"
    )
    if data.recommendation == "REVIEW" and not questions:
        questions = ("Review the proposed interpretation against the native clauses.",)
    return SemanticComparison(
        function_id=frame.function,
        candidate_config_revision_id=revision,
        findings=findings,
        unresolved_questions=questions,
        recommendation=data.recommendation,
        rationale_summary=" ".join(f.summary for f in findings),
    )


def _validate(frame, targets, data):
    if data.function_id != frame.function:
        raise ModelFailure("INVALID_FUNCTION_ID")
    require_coverage(
        [item.candidate_config_revision_id for item in data.comparisons],
        targets,
        "INVALID_CANDIDATE_ID",
    )
    results = {item.candidate_config_revision_id: _one(frame, item) for item in data.comparisons}
    return tuple(results[key] for key in targets)


def _send(frame, targets, client, followup=False):
    return query(
        client,
        COMPARE,
        frame.payload(targets),
        lambda data: _validate(frame, targets, data),
        packet_hash=frame.packet_hash,
        coverage=frame.obligations(targets),
        followup_for=frame.function if followup else None,
    )


def compare_with_model(
    packet: EvidencePacket,
    client: ModelClient,
    *,
    revision_id: str | None = None,
    followup: bool = False,
) -> SemanticComparison:
    """One requested revision. The default is canonical ID order, independent of ranking."""
    frame = Frame(packet)
    target = next(iter(frame.revisions)) if revision_id is None else revision_id
    if target not in frame.revisions:
        raise ModelFailure("INVALID_CANDIDATE_ID")
    return _send(frame, (target,), client, followup)[0]


def compare_family(packet: EvidencePacket, client: ModelClient) -> tuple[SemanticComparison, ...]:
    """Return only complete coverage. Never publish a partially successful split."""
    frame = Frame(packet)
    targets = tuple(frame.revisions)
    try:
        return _send(frame, targets, client)
    except ModelFailure as failure:
        if failure.code != "REQUEST_TOO_LARGE" or len(targets) == 1:
            raise
    client.record_split()
    return tuple(_send(frame, (target,), client)[0] for target in targets)
