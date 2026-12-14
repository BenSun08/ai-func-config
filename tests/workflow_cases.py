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
