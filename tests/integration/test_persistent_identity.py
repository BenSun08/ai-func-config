"""A revision and its source records keep one durable meaning across imports."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from busconfig.domain.serialization import canonical_hash
from busconfig.knowledge.snapshots import compile_knowledge
from busconfig.persistence.evidence import input_snapshot
from busconfig.persistence.records import Conflict, Missing
from busconfig.persistence.repository import PostgresRepository
from tests.revision_cases import mutation


def variant(release, native_bundle):
    inputs = release.contents.inputs
    engineering = inputs.engineering
    config = next(r for r in engineering.revisions if r.config_revision_id == "LEVEL-A.1")
    assert config.claims[0].value is True
    edited = config.claims[0].model_copy(update={"value": False})
    updated = config.model_copy(update={"claims": (edited, *config.claims[1:])})
    changed = engineering.model_copy(
        update={"revisions": tuple(updated if x == config else x for x in engineering.revisions)}
    )
    return compile_knowledge(
        inputs.model_copy(update={"engineering": changed}), directory=native_bundle / "knowledge"
    ).validated_snapshot()


def test_cannot_redefine_configuration_under_a_published_id(db, release, native_bundle):
    repo = PostgresRepository(db)
    second = variant(release, native_bundle)
    assert second.snapshot_id != release.snapshot_id
    repo.install(release)
    with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
        repo.install(second)
    with pytest.raises(Missing):
        repo.knowledge(second.snapshot_id)
    assert repo.install(release) == release.snapshot_id


def test_concurrent_conflicting_first_install_has_one_winner(db, release, native_bundle):
    other = variant(release, native_bundle)
    start = Barrier(2, timeout=10)

    def install(item):
        start.wait()
        try:
            return PostgresRepository(db).install(item)
        except Conflict as error:
            return str(error)

    with ThreadPoolExecutor(max_workers=2) as pool:
        values = list(pool.map(install, [release, other]))
    assert values.count("IDENTITY_CONFLICT") == 1
    with db.connect() as c:
        assert c.execute("SELECT id FROM knowledge_snapshot").fetchall() == [
            {"id": next(r for r in values if r != "IDENTITY_CONFLICT")}
        ]


@pytest.mark.parametrize(
    "changes",
    [
        {"byte_hash": canonical_hash("other synthetic bytes")},
        {"business_revision": "changed"},
        {"role": "unknown"},
    ],
)
def test_document_identity_checks_the_content_across_uploads(db, load_case, changes):
    repo = PostgresRepository(db)
    item = input_snapshot("MICA-37", 0, load_case("complete"))
    repo.create(item, "reviewer", "new")
    first, *rest = item.documents
    other = first.model_copy(update=changes)
    changed = item.model_copy(
        update={"input_generation": 1, "snapshot_id": "S2", "documents": (other, *rest)}
    )
    with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
        repo.advance(mutation("upload", action="UPLOAD"), changed)
    assert repo.state(item.order_id).input_generation == 0
    with pytest.raises(Missing):
        repo.snapshot(item.order_id, 1)
    assert len(repo.events(item.order_id)) == 1


def test_same_bytes_same_identity_can_be_relocated_and_reused(db, load_case):
    repo = PostgresRepository(db)
    item = input_snapshot("MICA-37", 0, load_case("complete"))
    repo.create(item, "reviewer", "new")
    first, *rest = item.documents
    other = first.model_copy(update={"original_path": "moved/批次.xlsx"})
    changed = item.model_copy(update={"input_generation": 1, "documents": (other, *rest)})
    assert repo.advance(mutation("upload", action="UPLOAD"), changed) == changed
    repo.create(item.model_copy(update={"order_id": "another"}), "reviewer", "new")
    assert repo.snapshot("another", 0).documents == item.documents


def test_stable_configuration_owner_cannot_move_between_releases(db, tmp_path):
    import hashlib
    import json
    from pathlib import Path
    from shutil import copytree

    from busconfig.knowledge.snapshots import KnowledgeInputs

    src = copytree(Path("tests/fixtures/anchors/knowledge"), tmp_path / "knowledge")
    layout = src / "library-layout.json"
    inputs = KnowledgeInputs.model_validate_json((src / "knowledge-inputs.json").read_bytes())

    def compile_excluding(excluded):
        allow = dict(inputs.release_membership.eligible_revisions)
        del allow[excluded]
        data = inputs.model_copy(
            update={
                "layout_profile_hash": "sha256:" + hashlib.sha256(layout.read_bytes()).hexdigest(),
                "release_membership": inputs.release_membership.model_copy(
                    update={"eligible_revisions": allow}
                ),
            }
        )
        return compile_knowledge(data, directory=src).validated_snapshot()

    one = compile_excluding("GLINT.1")
    doc = json.loads(layout.read_bytes())
    definitions = {
        key: row for f in doc["functions"].values() for key, row in f["configurations"].items()
    }
    definitions["LEVEL-A.1"]["configuration_id"] = "NEW-SHELF"
    definitions["GLINT.1"].update(configuration_id="LEVEL-A", revision="2")
    layout.write_text(json.dumps(doc))
    two = compile_excluding("LEVEL-A.1")
    assert [
        next(c.function_id for c in k.config_revisions if c.configuration_id == "LEVEL-A")
        for k in (one, two)
    ] == ["F-LEVEL", "F-BEACON"]
    repo = PostgresRepository(db)
    repo.install(one)
    with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
        repo.install(two)
    with pytest.raises(Missing):
        repo.knowledge(two.snapshot_id)


@pytest.mark.parametrize("diverged", [False, True])
def test_registry_upgrade_backfills_or_rolls_back(monkeypatch, load_case, diverged):
    from psycopg.errors import UniqueViolation

    from busconfig.persistence import migrate as runner
    from tests.postgres import isolated_schema

    files = runner.migrations()
    with isolated_schema(apply=False) as db:
        with monkeypatch.context() as patch:
            patch.setattr(runner, "migrations", lambda: files[:1])
            assert runner.migrate(db) == ("001_core.sql",)
        repo = PostgresRepository(db)
        item = input_snapshot("MICA-37", 0, load_case("E01"))
        repo.create(item, "bench", "register")
        other = item.documents[0].model_copy(update={"byte_hash": canonical_hash("contradictory")})
        changed = item.model_copy(update={"input_generation": 1, "documents": (other,)})
        command = mutation("changed", action="UPLOAD")
        if diverged:
            repo.advance(command, changed)
            with pytest.raises(UniqueViolation):
                runner.migrate(db)
            with db.connect() as connection:
                assert (
                    connection.execute(
                        "SELECT to_regclass('identity_binding') AS identity_table"
                    ).fetchone()["identity_table"]
                    is None
                )
                assert connection.execute("SELECT name FROM schema_migration").fetchall() == [
                    {"name": "001_core.sql"}
                ]
            assert repo.snapshot("MICA-37", 1) == changed
        else:
            assert runner.migrate(db)[0] == "002_persistent_identities.sql"
            with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
                repo.advance(command, changed)
        assert repo.snapshot("MICA-37", 0) == item


def test_overlapping_releases_reuse_the_identical_revision(db):
    from pathlib import Path

    from busconfig.knowledge.snapshots import KnowledgeInputs

    src = Path("tests/fixtures/anchors/knowledge")
    inputs = KnowledgeInputs.model_validate_json((src / "knowledge-inputs.json").read_bytes())
    repo = PostgresRepository(db)
    catalog = compile_knowledge(inputs, directory=src).validated_snapshot()
    allow = dict(inputs.release_membership.eligible_revisions)
    del allow["GLINT.1"]
    subset = inputs.model_copy(
        update={
            "release_membership": inputs.release_membership.model_copy(
                update={"eligible_revisions": allow}
            ),
        }
    )
    second = compile_knowledge(subset, directory=src).validated_snapshot()
    assert repo.install(catalog) != repo.install(second)
    with db.connect() as c:
        assert (
            c.execute(
                "SELECT count(*) AS n FROM snapshot_config WHERE config_revision_id='LEVEL-A.1'"
            ).fetchone()["n"]
            == 2
        )


def test_documents_blocks_and_claims_share_a_registration_namespace(db, load_case):
    from psycopg.errors import UniqueViolation

    from busconfig.domain.serialization import canonical_json

    item = input_snapshot("MICA-37", 0, load_case("E01"))
    PostgresRepository(db).create(item, "reviewer", "new")
    same = item.documents[0].document_id
    for kind, key in (("source_blocks", "block_id"), ("assertions", "assertion_id")):
        data = canonical_json({"order": {kind: [{key: same}]}})
        with pytest.raises(UniqueViolation), db.connect() as connection:
            connection.execute("SELECT register_identities('decision_evidence',%s)", (data,))


def test_existing_binding_cannot_be_rewritten_or_deleted(db, load_case):
    from psycopg.errors import CheckViolation

    item = input_snapshot("MICA-37", 0, load_case("E01"))
    PostgresRepository(db).create(item, "reviewer", "new")
    for statement in (
        "UPDATE identity_binding SET fingerprint='x'",
        "DELETE FROM identity_binding",
    ):
        with pytest.raises(CheckViolation), db.connect() as connection:
            connection.execute(statement)
