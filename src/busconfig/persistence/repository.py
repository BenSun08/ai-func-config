"""Bounded read sessions. Writers serialize only on the affected order."""

from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from psycopg import IsolationLevel

from busconfig.domain.contracts import Approval, DecisionRevision, OrderSnapshot, ValidationReport
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot
from busconfig.persistence import approvals, catalog
from busconfig.persistence import transactions as tx
from busconfig.persistence.evidence import RevisionEvidence
from busconfig.persistence.history import History, ReviewDigests
from busconfig.persistence.migrate import Database
from busconfig.persistence.records import Conflict, Event, Mutation, OrderState


@runtime_checkable
class Repository(Protocol):
    """Domain operations. The implementation owns commit, rollback and connection lifetime."""

    def history(self) -> AbstractContextManager[History]: ...
    def approve(self, command: Mutation) -> Approval: ...
    def approval(self, revision_id: str) -> Approval: ...
    def current_approval(self, order_id: str) -> Approval | None: ...
    def create(self, snapshot: OrderSnapshot, actor: str, key: str) -> OrderSnapshot: ...
    def state(self, order_id: str) -> OrderState: ...
    def snapshot(self, order_id: str, generation: int) -> OrderSnapshot: ...
    def install(self, release: CompiledKnowledgeSnapshot) -> str: ...
    def knowledge(self, snapshot_id: str) -> CompiledKnowledgeSnapshot: ...
    def prior(self, command: Mutation) -> Event | None: ...
    def events(self, order_id: str) -> tuple[Event, ...]: ...
    def advance(self, command: Mutation, snapshot: OrderSnapshot) -> OrderSnapshot: ...
    def evidence(self, revision_id: str) -> RevisionEvidence: ...
    def revision(self, revision_id: str) -> DecisionRevision: ...
    def commit_revision(
        self,
        command: Mutation,
        revision: DecisionRevision,
        *,
        report: ValidationReport | None = None,
        evidence: RevisionEvidence | None = None,
    ) -> DecisionRevision: ...
    def attach_report(self, order_id: str, report: ValidationReport) -> ValidationReport: ...
    def report(self, revision_id: str, report_hash: str | None = None) -> ValidationReport: ...


@dataclass(frozen=True)
class PostgresRepository:
    db: Database
    _reviews: ReviewDigests = field(
        default_factory=ReviewDigests, init=False, repr=False, compare=False
    )

    def install(self, release):
        return catalog.install(self.db, release)

    @contextmanager
    def history(self):
        with self.db.connect() as connection:
            connection.read_only = True
            connection.isolation_level = IsolationLevel.REPEATABLE_READ
            yield History(connection, self._reviews)

    def knowledge(self, snapshot_id):
        with self.history() as history:
            return history.knowledge(snapshot_id)

    def create(self, snapshot, actor, key):
        item = OrderSnapshot.model_validate(snapshot)
        if item.input_generation:
            raise Conflict("INITIAL_GENERATION")
        command = Mutation(
            order_id=item.order_id,
            actor=actor,
            key=key,
            reason="Create order",
            action="CREATE",
            expected_generation=0,
            expected_revision_id=None,
            inputs={"snapshot_hash": canonical_hash(item)},
        )
        with tx.transaction(self.db) as connection:
            # Match prior commands before validating today's eligibility. The
            # unique insert below serializes two simultaneous first creations.
            if (pin := item.context.get("knowledge_snapshot_id")) is not None:
                if tx.prior(connection, command):
                    return tx.snapshot(connection, item.order_id, 0)
                catalog.read_snapshot(connection, pin)
            created = connection.execute(
                "INSERT INTO order_root(id) VALUES(%s) ON CONFLICT(id) DO NOTHING",
                (item.order_id,),
            ).rowcount
            if not created:
                if tx.prior(connection, command):
                    return tx.snapshot(connection, item.order_id, 0)
                raise Conflict("ORDER_EXISTS")
            tx.insert_snapshot(connection, item)
            tx.record(connection, command, 0, None)
        return item

    def state(self, order_id):
        with self.db.connect() as connection:
            return tx.state(connection, order_id)

    def snapshot(self, order_id, generation):
        with self.db.connect() as connection:
            return tx.snapshot(connection, order_id, generation)

    def prior(self, command):
        with self.db.connect() as connection:
            return tx.prior(connection, command)

    def events(self, order_id):
        with self.history() as history:
            return history.events(order_id)

    def revision(self, revision_id):
        with self.db.connect() as connection:
            return tx.revision(connection, revision_id)

    def advance(self, command, snapshot):
        command = Mutation.model_validate(command)
        item = OrderSnapshot.model_validate(snapshot)
        if command.action not in {"UPLOAD", "CLARIFY", "CONTEXT"}:
            raise Conflict("INVALID_ACTION")
        if (
            item.order_id != command.order_id
            or item.input_generation != command.expected_generation + 1
        ):
            raise Conflict("INVALID_GENERATION")
        pin = command.inputs.get("knowledge_snapshot_id")
        if pin is not None and not self.prior(command):
            self.knowledge(pin)
        with tx.locked(self.db, command) as (connection, earlier):
            if earlier:
                original = tx.snapshot(connection, command.order_id, earlier.generation)
                if canonical_json(original) != canonical_json(item):
                    raise Conflict("IDEMPOTENCY_CONFLICT")
                return original
            tx.insert_snapshot(connection, item)
            connection.execute(
                "UPDATE order_root SET input_generation=%s WHERE id=%s",
                (item.input_generation, item.order_id),
            )
            tx.record(connection, command, item.input_generation, None)
        return item

    def evidence(self, revision_id):
        with self.history() as history:
            return history.evidence(revision_id)

    def commit_revision(self, command, revision, *, report=None, evidence=None):
        with self.publishing(command, revision, report=report, evidence=evidence) as (_, result):
            return result

    @contextmanager
    def publishing(self, command, revision, *, report=None, evidence=None):
        """Validate before locking. Permit one transaction with durable worker completion."""
        command = Mutation.model_validate(command)
        if command.action not in {"RUN", "REPLACE", "CLEAR", "REVIEW", "VERIFY", "CONFIRM"}:
            raise Conflict("INVALID_ACTION")
        revision = DecisionRevision.model_validate(revision)
        data = revision.payload
        identity = revision.decision_revision_id
        if report is not None:
            report = ValidationReport.model_validate(report)
            if (
                report.decision_revision_id != identity
                or report.payload_hash != revision.payload_hash
            ):
                raise Conflict("STALE_REVISION")
        encoded = None
        # Abstract storage examples also need an eligible release. The locked
        # transaction below checks for an intervening writer again.
        if not self.prior(command):
            knowledge = self.knowledge(data.knowledge_snapshot_id)
            if evidence is not None:
                proof = RevisionEvidence.model_validate(evidence)
                source = self.snapshot(command.order_id, data.input_generation)
                proof.check(source, revision, knowledge)
                encoded = (canonical_json(proof), canonical_hash(proof))
        with tx.locked(self.db, command) as (connection, earlier):
            if earlier:
                prior = tx.revision(connection, earlier.revision_id)
                if prior.payload_hash != revision.payload_hash:
                    raise Conflict("IDEMPOTENCY_CONFLICT")
                yield connection, prior
                return
            if data.parent_revision_id != command.expected_revision_id:
                raise Conflict("STALE_REVISION")
            if data.input_generation != command.expected_generation:
                raise Conflict("STALE_GENERATION")
            if encoded is None:
                source = tx.snapshot(connection, command.order_id, data.input_generation)
                if source.documents or "linked_order_v1" in source.context:
                    raise Conflict("EVIDENCE_REQUIRED")
            tx.insert_revision(connection, command.order_id, revision)
            if encoded is not None:
                connection.execute(
                    "INSERT INTO decision_evidence VALUES (%s,%s,%s)",
                    (identity, *encoded),
                )
            if report:
                tx.insert_report(connection, report)
            else:
                connection.execute(
                    "INSERT INTO validation_job VALUES (%s,%s)",
                    (identity, revision.payload_hash),
                )
            connection.execute(
                "UPDATE order_root SET working_decision_revision_id=%s WHERE id=%s",
                (identity, command.order_id),
            )
            tx.record(connection, command, data.input_generation, identity)
            yield connection, revision

    def attach_report(self, order_id, report):
        item = ValidationReport.model_validate(report)
        with tx.transaction(self.db) as connection:
            tx.state(connection, order_id, lock=True)
            match = connection.execute(
                """SELECT id FROM decision_revision
                   WHERE id=%s AND order_id=%s AND payload_hash=%s""",
                (item.decision_revision_id, order_id, item.payload_hash),
            ).fetchone()
            if not match:
                raise Conflict("STALE_REVISION")
            tx.insert_report(connection, item)
        return item

    def report(self, revision_id, report_hash=None):
        with self.db.connect() as connection:
            return tx.report(connection, revision_id, report_hash)

    def approve(self, command):
        return approvals.approve(self, command)

    def approval(self, revision_id):
        with self.db.connect() as connection:
            return approvals.get(connection, revision_id)

    def current_approval(self, order_id):
        with self.db.connect() as connection:
            return approvals.current(connection, order_id)
