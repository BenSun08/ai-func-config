"""Exercise the write barrier and full storage inventory on actual PostgreSQL."""

import psycopg
import pytest

from tests.postgres import isolated_schema
from tests.workflow_cases import execute_run, setup_run


def test_boundary_blocks_writes_but_permits_readback_and_releases_the_lock(db):
    from busconfig.operations.boundary import locked_snapshot

    with locked_snapshot(db) as (c, snapshot):
        with db.connect() as reader:
            reader.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            reader.execute(psycopg.sql.SQL("SET TRANSACTION SNAPSHOT {}").format(snapshot))
            assert reader.execute("SELECT count(*) AS n FROM schema_migration").fetchone()["n"] == 6
        with pytest.raises(psycopg.errors.LockNotAvailable), db.connect() as writer:
            writer.execute("LOCK change_event IN ROW EXCLUSIVE MODE NOWAIT")
        assert c.execute("SELECT count(*) AS n FROM order_root").fetchone()["n"] == 0
    with db.connect() as writer:
        writer.execute("LOCK change_event IN ROW EXCLUSIVE MODE NOWAIT")


def test_boundary_hashes_every_table_and_both_sequence_states(
    db, release, native_bundle, load_case, tmp_path
):
    from busconfig.operations.boundary import fingerprint, locked_snapshot

    with locked_snapshot(db) as (c, _):
        empty = fingerprint(c)
    assert len(empty["tables"]) == 21
    assert empty["tables"]["schema_migration"]["rows"] == 6
    assert all(not seq["is_called"] for seq in empty["sequences"].values())

    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path)
    execute_run(runner, request)
    with locked_snapshot(db) as (c, _):
        state = fingerprint(c)
        assert state == fingerprint(c)
        assert state["tables"]["change_event"]["rows"] > 0
        assert state["tables"]["workflow_attempt"]["rows"] >= 4
        assert state["tables"]["validation_job"] != state["tables"]["validation_report"]
        assert state["tables"]["schema_migration"] == empty["tables"]["schema_migration"]
        assert set(state["sequences"]) == {
            "change_event_sequence_seq",
            "validation_report_sequence_seq",
        }
        assert all(seq["is_called"] for seq in state["sequences"].values())
    with db.connect() as c:
        c.execute("UPDATE workflow_run SET stale_responses=stale_responses+1")
    with locked_snapshot(db) as (c, _):
        altered = fingerprint(c)
        before = state["tables"]["workflow_run"]
        after = altered["tables"]["workflow_run"]
        assert before["rows"] == after["rows"] == 1
        assert before["sha256"] != after["sha256"]
    with db.connect() as c:
        c.execute("SELECT nextval('change_event_sequence_seq')")
    with locked_snapshot(db) as (c, _):
        advanced = fingerprint(c)
        assert advanced["tables"] == altered["tables"]
        assert advanced["sequences"] != altered["sequences"]


def test_boundary_refuses_unknown_table_and_missing_schema_version(db):
    from busconfig.operations.boundary import locked_snapshot
    from busconfig.persistence.migrate import SchemaError

    with db.connect() as c:
        c.execute("CREATE TABLE extra (val int)")
    with pytest.raises(ValueError, match="^STORAGE_LAYOUT$"), locked_snapshot(db):
        pytest.fail("Unexpected database object accepted")
    with db.connect() as c:
        c.execute("DROP TABLE extra")
        c.execute("DELETE FROM schema_migration WHERE name LIKE '006%'")
    with pytest.raises(SchemaError, match="^SCHEMA_MIGRATION_REQUIRED$"), locked_snapshot(db):
        pytest.fail("Outdated version accepted")


@pytest.mark.parametrize("active", [False, True])
def test_boundary_rejects_queued_or_running_work(
    db, release, native_bundle, load_case, tmp_path, active
):
    from busconfig.operations.boundary import locked_snapshot
    from busconfig.workflow import jobs

    runner, request = setup_run(db, release, native_bundle, load_case, tmp_path)
    runner.enqueue(request)
    if active:
        assert jobs.claim(db, seconds=30)
    with pytest.raises(ValueError, match="^QUEUE_NOT_DRAINED$"), locked_snapshot(db):
        pytest.fail("Pending work entered backup")


def test_boundary_waits_for_export_completion_and_rejects_expired_lease(
    db, site, release, review_bundle
):
    from busconfig.export.worker import ExportWorker
    from busconfig.operations.boundary import fingerprint, locked_snapshot
    from tests.http_cases import start
    from tests.integration.test_export_worker import expire, job_for

    job_for(site, start(site, release, review_bundle))
    worker = ExportWorker(site.runner.repo, site.runner.store)
    with pytest.raises(ValueError, match="^QUEUE_NOT_DRAINED$"), locked_snapshot(db):
        pytest.fail("Queued export accepted")
    first = worker.claim()
    assert first
    with pytest.raises(ValueError, match="^QUEUE_NOT_DRAINED$"), locked_snapshot(db):
        pytest.fail("Running export accepted")
    expire(db, first)
    with pytest.raises(ValueError, match="^QUEUE_NOT_DRAINED$"), locked_snapshot(db):
        pytest.fail("Unreclaimed lease accepted")
    second = worker.claim()
    assert second and second.number == 2
    worker.execute(second)
    with locked_snapshot(db) as (c, _):
        assert fingerprint(c)["tables"]["export_job"]["rows"] == 1


@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE existing(val int)",
        "CREATE VIEW existing AS SELECT 1",
        "CREATE SEQUENCE existing",
        "CREATE FUNCTION existing() RETURNS int LANGUAGE sql RETURN 1",
        "CREATE TYPE existing AS ENUM ('a')",
        "CREATE DOMAIN existing AS int",
    ],
)
def test_empty_target_checks_non_table_objects(statement):
    from busconfig.operations.boundary import require_empty_schema

    with isolated_schema(apply=False) as db, db.connect() as c:
        require_empty_schema(c)
        c.execute(statement)
        with pytest.raises(ValueError, match="^TARGET_NOT_EMPTY$"):
            require_empty_schema(c)
