"""Read a pinned decision, its evidence and current pointers on one snapshot."""

from dataclasses import dataclass

from busconfig.domain.contracts import Approval, DecisionRevision, OrderSnapshot, ValidationReport
from busconfig.domain.invariants import validate_report_binding
from busconfig.domain.reviews import manual_report_mismatch
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot
from busconfig.persistence import approvals
from busconfig.persistence import transactions as tx
from busconfig.persistence.evidence import RevisionEvidence
from busconfig.persistence.records import Event, Missing, OrderState


@dataclass(frozen=True)
class DecisionArtifacts:
    state: OrderState
    decision: DecisionRevision
    report: ValidationReport
    source: OrderSnapshot
    evidence: RevisionEvidence
    knowledge: CompiledKnowledgeSnapshot
    event: Event
    approval: Approval | None
    current_approval: Approval | None
    latest_report_hash: str
    signed_manual_mismatch: bool
    knowledge_problem: str | None = None

    @property
    def current(self):
        return (
            self.state.working_revision_id == self.decision.decision_revision_id
            and self.state.input_generation == self.decision.payload.input_generation
            and self.latest_report_hash == self.report.report_hash
        )

    @property
    def approved(self):
        return bool(
            self.approval
            and self.approval.payload_hash == self.decision.payload_hash
            and self.approval.validation_hash == self.report.report_hash
        )


def owner(c, revision_id):
    return tx.require(
        c.execute("SELECT order_id FROM decision_revision WHERE id=%s", (revision_id,))
    )["order_id"]


def load_artifacts(repo, revision_id, report_hash=None):
    with repo.history() as h:
        c = h.connection
        order = owner(c, revision_id)
        state = tx.state(c, order)
        decision = h.revision(revision_id)
        latest = tx.report(c, revision_id)
        report = (
            latest
            if report_hash in (None, latest.report_hash)
            else tx.report(c, revision_id, report_hash)
        )
        try:
            approval = approvals.get(c, revision_id)
        except Missing:
            approval = None
        current = approvals.current(c, order)
        event = tx.event(
            tx.require(
                c.execute(
                    """SELECT * FROM change_event
            WHERE decision_revision_id=%s AND action<>'APPROVE' ORDER BY sequence LIMIT 1""",
                    (revision_id,),
                )
            )
        )
        evidence = h.evidence(revision_id)
        record = h.recorded_knowledge(decision.payload.knowledge_snapshot_id)
        knowledge = record.snapshot
        source = h.snapshot(order, decision.payload.input_generation)
        # A later report and the signed report can disagree on the same revision.
        signed_mismatch = False
        review = evidence.order.context.review if evidence.order.context else None
        if approval and review and review.manual:
            signed = (
                report
                if report.report_hash == approval.validation_hash
                else tx.report(c, revision_id, approval.validation_hash)
            )
            signed_mismatch = manual_report_mismatch(review, decision.payload.selections, signed)
    validate_report_binding(decision, report)
    evidence.check(source, decision, knowledge)
    return DecisionArtifacts(
        state,
        decision,
        report,
        source,
        evidence,
        knowledge,
        event,
        approval,
        current,
        latest.report_hash,
        signed_mismatch,
        record.problem,
    )
