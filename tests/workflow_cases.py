"""Start real workflow runs over isolated native inputs without a web server."""

from busconfig.persistence.evidence import input_snapshot
from busconfig.persistence.repository import PostgresRepository
from busconfig.workflow.files import BlobStore
from busconfig.workflow.records import StartRun
from busconfig.workflow.runner import Runner


def setup_run(
    db, release, native_bundle, load_case, folder, name="complete", *, order_id="RUN-DEMO", **opts
):
    repo = PostgresRepository(db)
    store = BlobStore(folder)
    repo.install(release)
    order = load_case(name)
    snapshot = input_snapshot(order_id, 0, order)
    for source in snapshot.documents:
        path = native_bundle / "orders" / name / source.original_path
        assert store.put(path.read_bytes()) == source.byte_hash
    repo.create(snapshot, "operator", "initial")
    runner = Runner(repo, store, **opts)
    request = StartRun(
        order_id=order_id,
        knowledge_snapshot_id=release.snapshot_id,
        actor="operator",
        key="trial",
        expected_generation=0,
        expected_decision_revision_id=None,
    )
    return runner, request


def execute_run(runner, request):
    started = runner.enqueue(request)
    for _ in range(12):
        if not runner.run_once():
            return runner.status(started.run_id)
    raise AssertionError("The bounded worker did not drain")


def invoke_worker(db, runner, flag, *, expected_code=0):
    import os
    import subprocess
    import sys

    # Substitute only the test connection factory in the child. Never let
    # a schema-specific test touch the application database.
    script = """
from busconfig.cli import main
from busconfig.persistence.migrate import Database
from tests.postgres import _test_database_url
import os

db=Database(_test_database_url(),os.environ['TEST_SCHEMA'])
Database.from_env=classmethod(lambda cls:db)
raise SystemExit(main())
"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("BUSCONFIG_")}
    env.update(
        BUSCONFIG_TEST_DATABASE_URL=db.url,
        TEST_SCHEMA=db.schema,
        BUSCONFIG_DATA_DIR=str(runner.store.root),
        BUSCONFIG_MODEL_MODE="disabled",
    )

    completed = subprocess.run(
        [sys.executable, "-B", "-c", script, "worker", flag],
        env=env,
        capture_output=True,
        text=True,
        timeout=75,
    )
    assert completed.returncode == expected_code, completed.stderr
    assert db.url not in completed.stderr + completed.stdout
    return completed.stdout
