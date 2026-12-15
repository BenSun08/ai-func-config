"""Apply human commands without weakening any independent engineering checks."""

from uuid import uuid4

from busconfig.domain.contracts import Approval, DecisionRevision, ReviewedChoice, ReviewState
from busconfig.domain.order_sources import outdated_links
from busconfig.domain.serialization import canonical_hash
from busconfig.persistence.evidence import RevisionEvidence, input_snapshot
from busconfig.persistence.records import Conflict, Missing
from busconfig.persistence.repository import Repository
from busconfig.persistence.transactions import check_expected
from busconfig.pipeline import run_pipeline
from busconfig.review.commands import (
    ApproveDecisionCommand,
    ClarifyFactCommand,
    ClearSelectionCommand,
    ConfirmDemandCommand,
    ConfirmGapCommand,
    ManualVerificationCommand,
    ReplaceSelectionCommand,
)
from busconfig.review.impact import impact
from busconfig.review.lineage import recorded_answer, verified_review_hash


def _base(command, repo):
    check_expected(command, repo.state(command.order_id))
    return _source(command, repo)


def _source(command, repo):
    revision = repo.revision(command.expected_revision_id)
    if revision.payload.input_generation != command.expected_generation:
        raise Conflict("STALE_GENERATION")
    try:
        report = repo.report(revision.decision_revision_id)
    except Missing:
        raise Conflict("VALIDATION_REQUIRED") from None
    try:
        evidence = repo.evidence(revision.decision_revision_id)
    except Missing:
        raise Conflict("EVIDENCE_REQUIRED") from None
    if outdated_links(evidence.order):
        raise Conflict("WORKBOOK_READER_CHANGED")
    knowledge = repo.knowledge(revision.payload.knowledge_snapshot_id)
    evidence.check(
        repo.snapshot(command.order_id, command.expected_generation), revision, knowledge
    )
    verified_review_hash(repo, command.order_id, revision, evidence)
    return revision, evidence, knowledge, report


def _compute(command, report, order, before, knowledge, targets):
    plan = before.plan
    draft = run_pipeline(
        order,
        knowledge,
        policy=plan.discovery_policy,
        row_limit=plan.row_limit,
        preparation_limit=plan.preparation_limit,
        budget=plan.budget,
        parent_revision_id=command.expected_revision_id,
        input_generation=command.expected_generation,
        decision_revision_id=str(uuid4()),
        authorized_review_hash=canonical_hash(order.context.review),
    )
    changes = impact(before, report, draft, targets, knowledge)
    proof = RevisionEvidence.from_draft(draft).model_copy(update={"impact": changes})
    return draft, proof


def _proposal(cmd, repo):
    command = cmd.mutation()
    previous, before, knowledge, report = _base(command, repo)
    function = cmd.function_id
    selected = previous.payload.selections.get(function)
    alternative = None
    if function not in knowledge.function_ids:
        raise Conflict("UNKNOWN_FUNCTION")
    if isinstance(cmd, ReplaceSelectionCommand):
        alternative = cmd.config_revision_id
        catalog = {c.config_revision_id: c.function_id for c in knowledge.config_revisions}
        if alternative not in catalog:
            raise Conflict("CONFIG_NOT_IN_SNAPSHOT")
        if catalog[alternative] != function:
            raise Conflict("CONFIG_FUNCTION_MISMATCH")
        if not any(
            a.function_id == function and a.demand_state == "REQUIRED"
            for a in previous.payload.assessments
        ):
            raise Conflict("UNJUSTIFIED_SELECTION")
        packet = before.preparation.packets.get(function)
        if not packet or not any(
            a.config_revision_id == alternative and a.eligible for a in packet.assessments
        ):
            raise Conflict("INELIGIBLE_SELECTION")
    elif not isinstance(cmd, ClearSelectionCommand) or not selected:
        raise Conflict("NO_SELECTION")
    current = before.order.context.review or ReviewState()
    record = ReviewedChoice(
        request_hash=canonical_hash(command),
        source_revision_id=previous.decision_revision_id,
        reviewer=cmd.actor,
        reason=cmd.reason,
        function_id=function,
        previous_revision_id=selected,
        config_revision_id=alternative,
    )
    keep = tuple(r for r in current.choices if r.function_id != function)
    updated = current.model_copy(update={"choices": (*keep, record)})
    context = before.order.context.model_copy(update={"review": updated})
    order = before.order.model_copy(update={"context": context})
    draft, proof = _compute(command, report, order, before, knowledge, {function})
    if draft.plan.selections.get(function) != alternative:
        raise Conflict("SELECTION_CONFLICT")
    return draft, proof


def preview_selection(command: ReplaceSelectionCommand | ClearSelectionCommand, repo: Repository):
    """Read and recompute from immutable inputs without writing a revision."""
    return _proposal(command, repo)[1].impact


def _submit(command, repo):
    mutation = command.mutation()
    if earlier := repo.prior(mutation):
        return repo.revision(earlier.revision_id)
    try:
        draft, proof = _proposal(command, repo)
        return repo.commit_revision(
            mutation, draft.decision, evidence=proof, report=draft.validation
        )
    except Conflict:
        # An identical submission can finish between the fast read and
        # the optimistic base check. Re-read the exact command, never a pointer.
        if earlier := repo.prior(mutation):
            return repo.revision(earlier.revision_id)
        raise


def replace_selection(command: ReplaceSelectionCommand, repo: Repository) -> DecisionRevision:
    return _submit(ReplaceSelectionCommand.model_validate(command), repo)


def clear_selection(command: ClearSelectionCommand, repo: Repository) -> DecisionRevision:
    return _submit(ClearSelectionCommand.model_validate(command), repo)


def _answer(cmd, repo):
    """Advance first. A restart can re-derive the same input from the recorded parent."""
    from busconfig.review.clarifications import apply_answer

    change = cmd.mutation()
    new_generation = change.expected_generation + 1
    applied = change.model_copy(update={"action": "REVIEW", "expected_generation": new_generation})
    if earlier := repo.prior(applied):
        return repo.revision(earlier.revision_id)
    try:
        # Validate a repeat from its immutable parent, even if the first write
        # already advanced the generation. The root is rechecked for both writes.
        _, before, knowledge, report = _source(change, repo)
        order, affected = apply_answer(cmd, before, knowledge)
        repo.advance(change, input_snapshot(cmd.order_id, new_generation, order))
        check_expected(applied, repo.state(cmd.order_id))
        draft, proof = _compute(applied, report, order, before, knowledge, affected)
        return repo.commit_revision(
            applied, draft.decision, report=draft.validation, evidence=proof
        )
    except Conflict:
        if earlier := repo.prior(applied):
            return repo.revision(earlier.revision_id)
        raise


def resume_clarification(change, repo: Repository) -> DecisionRevision:
    """Recompute solely from the accepted event, including its original key and actor."""
    if not repo.prior(change):
        raise Conflict("UNVERIFIED_REVIEW")
    return _answer(recorded_answer(change), repo)


def clarify_fact(command: ClarifyFactCommand, repo: Repository) -> DecisionRevision:
    return _answer(ClarifyFactCommand.model_validate(command), repo)


def confirm_demand(command: ConfirmDemandCommand, repo: Repository) -> DecisionRevision:
    return _answer(ConfirmDemandCommand.model_validate(command), repo)


def verify_manually(command: ManualVerificationCommand, repo: Repository) -> DecisionRevision:
    return _answer(ManualVerificationCommand.model_validate(command), repo)


def confirm_gap(command: ConfirmGapCommand, repo: Repository) -> DecisionRevision:
    from busconfig.review.clarifications import gap_order

    command = ConfirmGapCommand.model_validate(command)
    mutation = command.mutation()
    if earlier := repo.prior(mutation):
        return repo.revision(earlier.revision_id)
    try:
        _, before, knowledge, report = _base(mutation, repo)
        order = gap_order(command, before, knowledge)
        draft, proof = _compute(mutation, report, order, before, knowledge, {command.function_id})
        return repo.commit_revision(
            mutation, draft.decision, evidence=proof, report=draft.validation
        )
    except Conflict:
        if earlier := repo.prior(mutation):
            return repo.revision(earlier.revision_id)
        raise


def approve_decision(command: ApproveDecisionCommand, repo: Repository) -> Approval:
    return repo.approve(ApproveDecisionCommand.model_validate(command).mutation())
