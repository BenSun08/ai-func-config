"""Exercise DDL independently from the repository and the planner."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier

import pytest
from psycopg import errors

from busconfig.cli import main
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.persistence.migrate import (
    Database,
    SchemaError,
    check_current,
    migrate,
    migrations,
)
from tests.postgres import isolated_schema


def test_migration_repeat_and_checksum():
    with isolated_schema(apply=False) as db:
        with pytest.raises(SchemaError, match="SCHEMA"):
            check_current(db)
        names = tuple(file.name for file in migrations())
        assert names[0] == "001_core.sql"
        assert migrate(db) == names
        check_current(db)
        assert migrate(db) == ()
        with db.connect() as connection:
            records = connection.execute(
                "SELECT name, checksum FROM schema_migration ORDER BY name"
            ).fetchall()
            assert records == [
                {"name": file.name, "checksum": file.checksum} for file in migrations()
            ]
            connection.execute("UPDATE schema_migration SET checksum = repeat('0',64)")
        for action in (migrate, check_current):
            with pytest.raises(SchemaError, match="SCHEMA"):
                action(db)


def test_two_concurrent_migrators():
    with isolated_schema(apply=False) as db:
        barrier = Barrier(2, timeout=8)

        def apply():
            barrier.wait()
            return migrate(db)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(apply) for _ in range(2)]
        assert sorted(f.result() for f in results) == [(), tuple(f.name for f in migrations())]


def test_pending_migration_is_atomic(monkeypatch):
    from busconfig.persistence import migrate as runner

    with isolated_schema() as db:
        actual = migrations()
        broken = replace(
            actual[-1],
            name=f"{len(actual) + 1:03d}_broken.sql",
            sql="CREATE TABLE incomplete(x int); SELECT 5/0;",
        )
        monkeypatch.setattr(runner, "migrations", lambda: (*actual, broken))
        with pytest.raises(errors.DivisionByZero):
            migrate(db)
        with db.connect() as connection:
            row = connection.execute("SELECT to_regclass('incomplete') AS leaked").fetchone()
            assert row == {"leaked": None}
        monkeypatch.setattr(runner, "migrations", lambda: actual[:-1])
        with pytest.raises(SchemaError):
            migrate(db)


@pytest.mark.parametrize("command", [["db", "migrate"], ["worker", "--once"]])
def test_database_diagnostic_is_private(monkeypatch, capsys, command):
    monkeypatch.delenv("BUSCONFIG_DATABASE_URL", raising=False)
    assert main(command) == 2

    # Exercise only CLI error handling, without contacting any other local service.
    def unavailable(db):
        from psycopg import OperationalError

        raise OperationalError(f"Unavailable: {db.url}")

    monkeypatch.setattr(Database, "connect", unavailable)
    url = "postgresql://busconfig:private-test@127.0.0.1:5432/busconfig"
    monkeypatch.setenv("BUSCONFIG_DATABASE_URL", url)
    assert main(command) == 3
    assert "private-test" not in repr(Database(url))
    captured = capsys.readouterr()
    assert "private-test" not in captured.out + captured.err
    assert (
        "BUSCONFIG_DATABASE_URL" if command[0] == "db" else "WORKER_UNAVAILABLE"
    ) in captured.err
    with pytest.raises(ValueError):
        Database(url, schema="public,pg_temp")


@pytest.mark.parametrize(
    "field",
    [
        "postgresql://busconfig:p@127.0.0.1/busconfig",
        "postgresql://busconfig_test:p@external.invalid/busconfig_test",
        "postgresql://busconfig_test:p@localhost/busconfig_test?dbname=busconfig",
        "",
    ],
)
def test_schema_fixture_refuses_unsafe_target(monkeypatch, field):
    monkeypatch.setenv("BUSCONFIG_TEST_DATABASE_URL", field)
    with pytest.raises(RuntimeError, match="disposable"):
        with isolated_schema():
            pytest.fail("fixture opened an unsafe database")


def initial(connection, order="a"):
    connection.execute("INSERT INTO order_root(id) VALUES (%s)", (order,))
    doc = dict(order_id=order, snapshot_id="S1", input_generation=0)
    connection.execute(
        """INSERT INTO order_snapshot(order_id, input_generation, id, body)
           VALUES (%s, 0, 'S1', %s)""",
        (order, canonical_json(doc)),
    )


def seed(connection):
    initial(connection)
    for identity, fields in (("K1", [("F", "A1"), ("F", "A2"), ("G", "B")]), ("K2", [("F", "A3")])):
        configs = [
            dict(function_id=f, config_revision_id=c, configuration_id=c, revision="1")
            for f, c in fields
        ]
        doc = dict(snapshot_id=identity, config_revisions=configs)
        connection.execute(
            "INSERT INTO knowledge_snapshot(id, body) VALUES (%s,%s)",
            (identity, canonical_json(doc)),
        )
        for function, config in fields:
            connection.execute(
                "INSERT INTO config_revision(id,function_id) VALUES(%s,%s)", (config, function)
            )
            connection.execute(
                "INSERT INTO snapshot_config VALUES(%s,%s,%s)", (identity, function, config)
            )


def insert_decision(connection, selections):
    doc = dict(
        order_snapshot_id="S1",
        input_generation=0,
        parent_revision_id=None,
        knowledge_snapshot_id="K1",
        selections=selections,
    )
    connection.execute(
        """INSERT INTO decision_revision(id, order_id, order_snapshot_id,input_generation,
                                         knowledge_snapshot_id,payload,payload_hash)
            VALUES ('R','a','S1',0,'K1',%s,%s)""",
        (canonical_json(doc), canonical_hash(doc)),
    )


def choose(connection, config="A1", snapshot="K1"):
    connection.execute("INSERT INTO selection VALUES ('R',%s,'F',%s)", (snapshot, config))


def test_db_rejects_second_selection(db):
    with db.connect() as connection:
        seed(connection)
        insert_decision(connection, {"F": "A1"})
        choose(connection)
    with pytest.raises(errors.UniqueViolation) as caught, db.connect() as connection:
        choose(connection, "A2")
    assert caught.value.diag.constraint_name == "selection_pkey"


def test_wrong_function_config_rejected(db):
    with db.connect() as connection:
        seed(connection)
    with pytest.raises(errors.ForeignKeyViolation), db.connect() as connection:
        connection.execute("INSERT INTO snapshot_config VALUES ('K1','F','B')")
    with pytest.raises(errors.ForeignKeyViolation), db.connect() as connection:
        insert_decision(connection, {"F": "B"})
        choose(connection, "B")


@pytest.mark.parametrize("snapshot", ["K1", "K2"])
def test_wrong_snapshot_rejected(db, snapshot):
    with db.connect() as connection:
        seed(connection)
    with pytest.raises(errors.ForeignKeyViolation), db.connect() as connection:
        insert_decision(connection, {"F": "A3"})
        choose(connection, "A3", snapshot)
    with pytest.raises(errors.CheckViolation), db.connect() as connection:
        connection.execute("INSERT INTO snapshot_config VALUES ('K1','F','A3')")


def test_scalar_map_must_match_hash_bound_payload(db):
    with db.connect() as connection:
        seed(connection)
    with pytest.raises(errors.CheckViolation), db.connect() as connection:
        insert_decision(connection, {"F": "A1"})
    with pytest.raises(errors.CheckViolation), db.connect() as connection:
        insert_decision(connection, {"F": "A1"})
        choose(connection, "A2")
    with db.connect() as connection:
        insert_decision(connection, {})
    with pytest.raises(errors.CheckViolation), db.connect() as connection:
        choose(connection)


def test_pointer_cannot_reference_other_order(db):
    with db.connect() as connection:
        seed(connection)
        initial(connection, "b")
        insert_decision(connection, {})
        digest = connection.execute(
            "SELECT payload_hash FROM decision_revision WHERE id='R'"
        ).fetchone()["payload_hash"]
        report = dict(
            report_id="T", decision_revision_id="R", payload_hash=digest, approval_eligible=True
        )
        connection.execute(
            """INSERT INTO validation_report
               (report_id,decision_revision_id,payload_hash,report_hash,eligible,body)
               VALUES ('T','R',%s,%s,TRUE,%s)""",
            (digest, canonical_hash(report), canonical_json(report)),
        )
        connection.execute(
            """INSERT INTO approval
               (decision_revision_id, order_id, payload_hash, validation_hash, reviewer)
               VALUES ('R','a',%s,%s,'reviewer')""",
            (digest, canonical_hash(report)),
        )
        connection.execute(
            """UPDATE order_root SET working_decision_revision_id='R',
               approved_decision_revision_id='R' WHERE id='a'"""
        )
    for column in ("working_decision_revision_id", "approved_decision_revision_id"):
        with pytest.raises(errors.ForeignKeyViolation), db.connect() as connection:
            connection.execute(f"UPDATE order_root SET {column}='R' WHERE id='b'")


@pytest.mark.parametrize(
    "mutation",
    [
        "UPDATE config_revision SET function_id='G' WHERE id='A1'",
        "DELETE FROM selection",
        "DELETE FROM decision_revision",
        "UPDATE order_snapshot SET body=body",
        "UPDATE knowledge_snapshot SET body=body",
        "DELETE FROM snapshot_config",
        "TRUNCATE selection",
    ],
)
def test_retained_records_cannot_be_rewritten(db, mutation):
    with db.connect() as connection:
        seed(connection)
        insert_decision(connection, {"F": "A1"})
        choose(connection)
    with pytest.raises(errors.CheckViolation, match="IMMUTABLE"), db.connect() as connection:
        connection.execute(mutation)


def test_catalog_requires_complete_projection_and_validates_every_bulk_parent(db):
    with db.connect() as connection:
        seed(connection)
    missing = dict(
        snapshot_id="K3",
        config_revisions=[
            dict(function_id="F", config_revision_id="A1", configuration_id="A1", revision="1"),
        ],
    )
    with pytest.raises(errors.CheckViolation), db.connect() as connection:
        connection.execute(
            "INSERT INTO knowledge_snapshot VALUES ('K3', %s)", (canonical_json(missing),)
        )
    with pytest.raises(errors.CheckViolation), db.connect() as connection:
        connection.execute(
            "INSERT INTO knowledge_snapshot VALUES ('K3', %s)", (canonical_json(missing),)
        )
        connection.execute("INSERT INTO snapshot_config VALUES ('K3','F','A1'),('K2','F','A1')")


def test_stored_payload_hash_and_snapshot_pins_are_independently_checked(db):
    with db.connect() as connection:
        seed(connection)
    doc = dict(
        order_snapshot_id="S1",
        input_generation=0,
        parent_revision_id=None,
        knowledge_snapshot_id="K1",
        selections={},
    )
    for knowledge, digest in (("K1", canonical_hash({})), ("K2", canonical_hash(doc))):
        with pytest.raises(errors.CheckViolation), db.connect() as connection:
            connection.execute(
                """INSERT INTO decision_revision
                   (id, order_id, order_snapshot_id,input_generation,
                    knowledge_snapshot_id,payload,payload_hash)
                   VALUES ('R','a','S1',0,%s,%s,%s)""",
                (knowledge, canonical_json(doc), digest),
            )


def test_duplicate_selection_key_rejected_before_jsonb_projection(db):
    import hashlib

    from busconfig.domain.contracts import DecisionPayload

    with db.connect() as connection:
        seed(connection)
    payload = DecisionPayload(
        order_snapshot_id="S1",
        input_generation=0,
        knowledge_snapshot_id="K1",
        selections={"F": "A2"},
        facts=(),
        assessments=(),
        issues=(),
        evidence_ids=(),
        parent_revision_id=None,
    )
    data = canonical_json(payload).replace(b'"F":"A2"', b'"F":"A1","F":"A2"')
    assert data.count(b'"F":') == 2
    with pytest.raises(errors.CheckViolation), db.connect() as connection:
        connection.execute(
            """INSERT INTO decision_revision(id,order_id,order_snapshot_id,input_generation,
                                             knowledge_snapshot_id,payload,payload_hash)
               VALUES ('R','a','S1',0,'K1',%s,%s)""",
            (data, "sha256:" + hashlib.sha256(data).hexdigest()),
        )
        choose(connection, "A2")
        connection.execute("UPDATE order_root SET working_decision_revision_id='R' WHERE id='a'")


def test_position_of_a_configuration_revision_is_unique(db):
    with db.connect() as connection:
        seed(connection)
    data = dict(
        snapshot_id="K3",
        config_revisions=[
            dict(function_id="F", config_revision_id="A4", configuration_id="A1", revision="1")
        ],
    )
    with pytest.raises(errors.UniqueViolation), db.connect() as connection:
        connection.execute(
            "INSERT INTO knowledge_snapshot VALUES ('K3',%s)", (canonical_json(data),)
        )
        connection.execute("INSERT INTO config_revision VALUES ('A4','F')")
        connection.execute("INSERT INTO snapshot_config VALUES ('K3','F','A4')")
