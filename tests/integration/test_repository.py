"""Atomic revision writes. These tests also inspect committed relational state."""

import pytest

from busconfig.domain.serialization import canonical_json
from busconfig.persistence.records import Conflict, Missing
from busconfig.persistence.repository import PostgresRepository, Repository
from tests.revision_cases import mutation, registered, revision, snapshot


def test_new_order_and_snapshot_are_immutable(db, release):
    repo = PostgresRepository(db)
    assert isinstance(repo, Repository)
    item = snapshot()
    assert repo.create(item, "owner", "a") == item
    assert repo.create(item, "owner", "a") == item
    with pytest.raises(Conflict, match="IDEMPOTENCY"):
        repo.create(snapshot(identity="S2"), "owner", "a")
    with pytest.raises(Conflict, match="IDEMPOTENCY"):
        repo.create(item, "other", "a")
    with pytest.raises(Conflict, match="ORDER_EXISTS"):
        repo.create(item, "owner", "b")
    assert repo.install(release) == repo.install(release) == release.snapshot_id
    reopened = PostgresRepository(db)
    assert canonical_json(reopened.knowledge(release.snapshot_id)) == canonical_json(release)
    assert canonical_json(reopened.snapshot(item.order_id, 0)) == canonical_json(item)
    state = reopened.state(item.order_id)
    assert state.input_generation == 0
    assert state.working_revision_id is state.approved_revision_id is None
    assert len(repo.events(item.order_id)) == 1
    for lookup in (repo.state, repo.revision, repo.knowledge):
        with pytest.raises(Missing):
            lookup("unknown")


def test_replacement_retry_survives_later_commits(db, release):
    repo = registered(db, release)
    cmd = mutation("replace", "R1", action="REPLACE", choice="LEVEL-B.1", flag=False)
    item = revision(release, "R2", "LEVEL-B.1", "R1")
    assert repo.prior(cmd) is None
    assert repo.commit_revision(cmd, item) == item
    assert repo.prior(cmd).revision_id == "R2"
    repo.commit_revision(mutation("third", "R2"), revision(release, "R3", "LEVEL-C.1", "R2"))
    assert repo.commit_revision(cmd, item) == item
    assert repo.state(cmd.order_id).working_revision_id == "R3"
    assert repo.revision("R1") == revision(release)
    assert repo.revision("R2") == item
    events = repo.events(cmd.order_id)
    assert [e.revision_id for e in events] == [None, "R1", "R2", "R3"]
    assert events[2].request == cmd
    assert events[2].occurred_at.tzinfo
    assert [e.sequence for e in events] == sorted({e.sequence for e in events})
    with db.connect() as c:
        rows = c.execute(
            "SELECT config_revision_id FROM selection ORDER BY decision_revision_id"
        ).fetchall()
        pending = c.execute(
            "SELECT decision_revision_id FROM validation_job ORDER BY decision_revision_id"
        ).fetchall()
    assert [r["config_revision_id"] for r in rows] == ["LEVEL-A.1", "LEVEL-B.1", "LEVEL-C.1"]
    assert [r["decision_revision_id"] for r in pending] == ["R1", "R2", "R3"]


def test_changed_request_or_payload_is_never_a_retry(db, release):
    repo = registered(db, release)
    first = mutation()
    original = revision(release)
    for change in (
        {"actor": "other"},
        {"reason": "new"},
        {"expected_generation": 1},
        {"expected_revision_id": "R1"},
        {"inputs": {"count": 0}},
    ):
        altered = first.model_copy(update=change)
        with pytest.raises(Conflict, match="IDEMPOTENCY"):
            repo.prior(altered)
        with pytest.raises(Conflict, match="IDEMPOTENCY"):
            repo.commit_revision(altered, original)
    with pytest.raises(Conflict, match="IDEMPOTENCY"):
        repo.commit_revision(first, revision(release, "R1", "LEVEL-D.1"))
    # A distinct action can independently use this key.
    second = mutation("first", "R1", action="REPLACE", status=False)
    repo.commit_revision(second, revision(release, "R2", "LEVEL-B.1", "R1"))
    with pytest.raises(Conflict, match="IDEMPOTENCY"):
        repo.prior(second.model_copy(update={"inputs": {"status": 0}}))


def test_failed_replacement_rolls_back_all_writes(db, release):
    repo = registered(db, release)
    before = repo.events("MICA-37")
    cmd = mutation("b", "R1", action="REPLACE")
    with pytest.raises(Conflict, match="INVALID_REFERENCE"):
        repo.commit_revision(cmd, revision(release, "R2", "SEND.1", "R1"))
    assert repo.state(cmd.order_id).working_revision_id == "R1"
    assert repo.events(cmd.order_id) == before
    assert repo.prior(cmd) is None
    with pytest.raises(Missing):
        repo.revision("R2")
    # Reusing the proposed ID is safe because the failed transaction left no artifacts.
    repo.commit_revision(cmd, revision(release, "R2", "LEVEL-B.1", "R1"))
    with db.connect() as c:
        assert c.execute("SELECT count(*) AS n FROM selection").fetchone()["n"] == 2


def test_event_insert_failure_preserves_previous_revision(db, release):
    from psycopg.errors import CheckViolation

    repo = registered(db, release)
    with db.connect() as c:
        c.execute(
            "ALTER TABLE change_event ADD CONSTRAINT fault CHECK (idempotency_key <> 'failure')"
        )
    with pytest.raises(CheckViolation):
        repo.commit_revision(mutation("failure", "R1"), revision(release, "R2", "LEVEL-C.1", "R1"))
    assert repo.state("MICA-37").working_revision_id == "R1"
    assert len(repo.events("MICA-37")) == 2
    with db.connect() as c:
        for table in ("decision_revision", "selection", "validation_job"):
            assert c.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"] == 1


def test_revision_metadata_matches_loaded_parent_and_data(db, release):
    repo = registered(db, release)
    cmd = mutation("new", "R1")
    for failed in (
        revision(release, "R2", "LEVEL-B.1", None),
        revision(release, "R2", "LEVEL-B.1", "R1", 1),
        revision(release, "R2", "LEVEL-B.1", "R1", 0, "unrelated"),
        revision(release, "R1", "LEVEL-B.1", None),
    ):
        with pytest.raises(Conflict):
            repo.commit_revision(cmd, failed)
    assert repo.state(cmd.order_id).working_revision_id == "R1"
    assert repo.prior(cmd) is None


def validation(decision, tag="first"):
    from busconfig.domain.contracts import ValidationReport

    return ValidationReport(
        report_id=tag,
        decision_revision_id=decision.decision_revision_id,
        payload_hash=decision.payload_hash,
        validator_version="persistence-test",
        checks=(),
        issues=(),
        evidence_ids=(),
        approval_eligible=False,
    )


def test_append_only_reports_and_events(db, release):
    from psycopg.errors import CheckViolation

    repo = registered(db, release)
    body = revision(release)
    first = validation(body)
    second = validation(body, "second")
    with pytest.raises(Missing):
        repo.report("R1")
    assert repo.attach_report("MICA-37", first) == first
    repo.attach_report("MICA-37", second)
    assert repo.attach_report("MICA-37", first) == first
    assert repo.report("R1") == second and repo.report("R1", first.report_hash) == first
    with db.connect() as c:
        assert c.execute("SELECT count(*) AS n FROM validation_report").fetchone()["n"] == 2
        assert c.execute("SELECT count(*) AS n FROM validation_job").fetchone()["n"] == 0
    for table in ("change_event", "validation_report"):
        with pytest.raises(CheckViolation), db.connect() as c:
            c.execute(f"DELETE FROM {table}")


def test_inline_invalid_report_cannot_publish_revision(db, release):
    repo = registered(db, release)
    item = revision(release, "R2", parent="R1")
    bad = validation(revision(release))
    cmd = mutation("new", "R1")
    with pytest.raises(Conflict, match="STALE_REVISION"):
        repo.commit_revision(cmd, item, report=bad)
    with pytest.raises(Missing):
        repo.revision("R2")
    repo.commit_revision(cmd, item, report=validation(item))
    assert repo.report("R2") == validation(item)
    with db.connect() as c:
        assert c.execute("SELECT count(*) AS n FROM validation_job").fetchone()["n"] == 1
