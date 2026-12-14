"""Tiny persistence examples. Only a fully validated native draft can be approved."""

from busconfig.domain.contracts import DecisionPayload, DecisionRevision, OrderSnapshot
from busconfig.persistence.records import Mutation
from busconfig.persistence.repository import PostgresRepository


def snapshot(generation=0, order="MICA-37", identity="S0"):
    return OrderSnapshot(
        order_id=order,
        snapshot_id=identity,
        input_generation=generation,
        documents=(),
        context={"location": None, "checked": False, "count": 0, "annotation": ""},
    )


def mutation(key="first", parent=None, generation=0, action="RUN", **inputs):
    return Mutation(
        order_id="MICA-37",
        actor="reviewer",
        reason="Compare synthetic alternatives",
        action=action,
        key=key,
        expected_revision_id=parent,
        expected_generation=generation,
        inputs=inputs,
    )


def revision(release, identity="R1", choice="LEVEL-A.1", parent=None, generation=0, source="S0"):
    return DecisionRevision(
        decision_revision_id=identity,
        payload=DecisionPayload(
            order_snapshot_id=source,
            knowledge_snapshot_id=release.snapshot_id,
            input_generation=generation,
            parent_revision_id=parent,
            selections={"F-LEVEL": choice} if choice else {},
            facts=(),
            assessments=(),
            issues=(),
            evidence_ids=(),
        ),
    )


def registered(db, release):
    repo = PostgresRepository(db)
    repo.install(release)
    repo.create(snapshot(), "owner", "start")
    repo.commit_revision(mutation(), revision(release))
    return repo
