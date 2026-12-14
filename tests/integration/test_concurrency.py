"""Interleave calls against separate PostgreSQL backends, with no timing sleeps."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from busconfig.persistence.records import Conflict
from busconfig.persistence.repository import PostgresRepository
from tests.revision_cases import mutation, registered, revision, snapshot


def simultaneous(db, monkeypatch, calls):
    """Hold both connections at the first transaction boundary until both are open."""
    original = type(db).connect
    ids = set()
    ready = Barrier(2, timeout=15)

    def connect(instance):
        connection = original(instance)
        if instance is db and len(ids) < 2:
            ids.add(connection.info.backend_pid)
            ready.wait()
        return connection

    def execute(call):
        try:
            return call(PostgresRepository(db))
        except Conflict as exc:
            return str(exc)

    with monkeypatch.context() as mp:
        mp.setattr(type(db), "connect", connect)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(execute, calls))
    assert len(ids) == 2
    return results


def test_two_replacements_one_winner(db, release, monkeypatch):
    repo = registered(db, release)

    def replace(number):
        key = f"R{number}"
        choice = f"LEVEL-{'BC'[number - 2]}.1"
        return lambda current: current.commit_revision(
            mutation(key, "R1", action="REPLACE", choice=choice),
            revision(release, key, choice, "R1"),
        )

    results = simultaneous(db, monkeypatch, [replace(2), replace(3)])
    assert results.count("STALE_REVISION") == 1
    winner = next(item for item in results if not isinstance(item, str))
    state = repo.state("MICA-37")
    assert winner == repo.revision(state.working_revision_id)
    assert state.approved_revision_id is None
    assert repo.events(state.order_id)[-1].revision_id == state.working_revision_id
    with db.connect() as connection:
        for table in ("decision_revision", "selection", "validation_job"):
            assert connection.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"] == 2


def test_same_command_two_writers_one_event(db, release, monkeypatch):
    repo = registered(db, release)
    item = revision(release, "R2", "LEVEL-D.1", "R1")

    def retry(current):
        return current.commit_revision(mutation("retry", "R1"), item)

    assert simultaneous(db, monkeypatch, [retry, retry]) == [item, item]
    assert len(repo.events("MICA-37")) == 3


def test_concurrent_initial_registration(db, monkeypatch):
    def create(current):
        return current.create(snapshot(), "owner", "register")

    assert simultaneous(db, monkeypatch, [create, create]) == [snapshot(), snapshot()]
    assert len(PostgresRepository(db).events("MICA-37")) == 1


def test_same_key_two_requests_one_conflict(db, release, monkeypatch):
    repo = registered(db, release)

    def submit(number):
        return lambda current: current.commit_revision(
            mutation("common", "R1", action="REPLACE", alternative=number),
            revision(release, f"R{number}", f"LEVEL-{'BC'[number - 2]}.1", "R1"),
        )

    results = simultaneous(db, monkeypatch, [submit(2), submit(3)])
    assert results.count("IDEMPOTENCY_CONFLICT") == 1
    assert repo.revision(repo.state("MICA-37").working_revision_id) in results
    assert len(repo.events("MICA-37")) == 3


def test_locked_order_does_not_block_other_orders(db, release):
    from busconfig.persistence import transactions as tx

    repo = registered(db, release)
    repo.create(snapshot(order="other"), "owner", "register")
    command = mutation().model_copy(update={"order_id": "other"})
    with tx.locked(db, mutation("edit", "R1")):
        result = repo.commit_revision(command, revision(release, "R2"))
        assert result == repo.revision("R2")
    assert repo.state("MICA-37").working_revision_id == "R1"


def test_parallel_uploads_one_new_generation(db, release, monkeypatch):
    repo = registered(db, release)

    def upload(key):
        return lambda current: current.advance(
            mutation(key, "R1", action="UPLOAD"), snapshot(1, identity=key)
        )

    results = simultaneous(db, monkeypatch, [upload("x"), upload("y")])
    assert results.count("STALE_GENERATION") == 1
    assert repo.snapshot("MICA-37", 1) in results
    assert repo.state("MICA-37").input_generation == 1
    assert len(repo.events("MICA-37")) == 3


def test_racing_generation_and_pointer_can_advance_only_one(db, release, monkeypatch):
    repo = registered(db, release)

    def upload(current):
        return current.advance(mutation("docs", "R1", action="UPLOAD"), snapshot(1, identity="S1"))

    def replace(current):
        return current.commit_revision(mutation("run", "R1"), revision(release, "R2", None, "R1"))

    a, b = simultaneous(db, monkeypatch, [upload, replace])
    current = repo.state("MICA-37")
    if a == "STALE_REVISION":
        assert current.working_revision_id == b.decision_revision_id == "R2"
        assert current.input_generation == 0
    else:
        assert b == "STALE_GENERATION"
        assert current.working_revision_id == "R1"
        assert current.input_generation == a.input_generation == 1
    assert len(repo.events("MICA-37")) == 3
