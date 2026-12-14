"""Helpers to exercise real review writes from native inputs."""

from busconfig.persistence.evidence import RevisionEvidence, input_snapshot
from busconfig.persistence.records import Mutation
from busconfig.persistence.repository import PostgresRepository
from busconfig.pipeline import run_pipeline


def start_order(db, release, order, order_id="DRAFT"):
    repo = PostgresRepository(db)
    repo.install(release)
    repo.create(input_snapshot(order_id, 0, order), "editor", "start")
    draft = run_pipeline(order, release, decision_revision_id=f"{order_id}-R0")
    cmd = Mutation(
        order_id=order_id,
        actor="worker",
        key="worker-1",
        action="RUN",
        expected_generation=0,
        expected_revision_id=None,
        reason="Initial native processing",
        inputs={"knowledge": release.snapshot_id},
    )
    repo.commit_revision(
        cmd, draft.decision, report=draft.validation, evidence=RevisionEvidence.from_draft(draft)
    )
    return repo, draft.decision


def identity(base, key="review", *, actor="inspector", order_id="DRAFT"):
    return dict(
        order_id=order_id,
        expected_decision_revision_id=base.decision_revision_id,
        expected_generation=base.payload.input_generation,
        key=key,
        reason="Reviewed synthetic schedule and scope.",
        actor=actor,
    )
