"""Cross-import evidence, native active context and reviewed source identities."""

import pytest

from busconfig.domain.invariants import source_block_id
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.persistence.evidence import RevisionEvidence, input_snapshot
from busconfig.persistence.records import Conflict, Missing
from busconfig.persistence.repository import PostgresRepository
from busconfig.pipeline import run_pipeline
from tests.revision_cases import mutation, snapshot


@pytest.mark.parametrize("kind", ["rule", "attribute"])
@pytest.mark.parametrize("first", ["order", "knowledge"])
def test_authoring_rows_share_source_namespace(db, release, load_case, kind, first):
    repo = PostgresRepository(db)
    contents = release.contents
    row = contents.attributes.assertions[0]
    name = (
        source_block_id(contents.inputs.attributes, row.sheet_locator)
        if kind == "attribute"
        else contents.rules.rules[0].source_block_id
    )
    original = load_case("E01").source_documents[0]
    item = snapshot().model_copy(
        update={"documents": (original.model_copy(update={"document_id": name}),)}
    )
    if first == "order":
        repo.create(item, "reviewer", "register")
        with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
            repo.install(release)
        with pytest.raises(Missing):
            repo.knowledge(release.snapshot_id)
    else:
        repo.install(release)
        with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
            repo.create(item, "reviewer", "register")
        with pytest.raises(Missing):
            repo.state(item.order_id)


def with_baseline(order, changed):
    document = order.source_documents[0]
    old = document.model_copy(update={"byte_hash": canonical_hash("new")}) if changed else document
    prior = snapshot(order="prior", identity="H01").model_copy(update={"documents": (old,)})
    return order.model_copy(
        update={"context": order.context.model_copy(update={"baselines": (prior,)})}
    )


def test_historical_document_cannot_reinterpret_current_id(db, load_case):
    repo = PostgresRepository(db)
    order = with_baseline(load_case("complete"), True)
    item = input_snapshot("MICA-37", 0, order)
    with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
        repo.create(item, "creator", "start")
    with pytest.raises(Missing):
        repo.state(item.order_id)


def test_input_context_is_pinned_independently_of_replayed_draft(db, load_case, release):
    repo = PostgresRepository(db)
    repo.install(release)
    original = load_case("complete")
    updated = with_baseline(original, False)
    initial = input_snapshot("MICA-37", 0, original)
    assert canonical_json(initial) != canonical_json(input_snapshot("MICA-37", 0, updated))
    repo.create(initial, "creator", "start")
    after = input_snapshot("MICA-37", 1, updated)
    repo.advance(mutation("new_context", action="CONTEXT"), after)
    assert repo.snapshot(after.order_id, 1) == after
    cmd = mutation("new_run", generation=1)
    stale = run_pipeline(original, release, input_generation=1)
    assert stale.validation.approval_eligible
    with pytest.raises(Conflict, match="EVIDENCE_MISMATCH"):
        repo.commit_revision(
            cmd,
            stale.decision,
            report=stale.validation,
            evidence=RevisionEvidence.from_draft(stale),
        )
    assert repo.prior(cmd) is None
    current = run_pipeline(updated, release, input_generation=1)
    repo.commit_revision(
        cmd,
        current.decision,
        report=current.validation,
        evidence=RevisionEvidence.from_draft(current),
    )
    persisted = repo.evidence(current.decision.decision_revision_id)
    assert persisted.order.context.baselines[0].snapshot_id == "H01"


def test_stored_metadata_does_not_certify_itself(db, load_case, release):
    repo = PostgresRepository(db)
    repo.install(release)
    order = load_case("complete")
    wrong = {"rule_scope": "other", "signal_ids": ("different",)}
    item = input_snapshot("MICA-37", 0, order).model_copy(update={"context": wrong})
    repo.create(item, "creator", "start")
    current = run_pipeline(order, release)
    with pytest.raises(Conflict, match="EVIDENCE_MISMATCH"):
        repo.commit_revision(
            mutation(),
            current.decision,
            report=current.validation,
            evidence=RevisionEvidence.from_draft(current),
        )
    assert repo.state("MICA-37").working_revision_id is None


def test_current_scope_cannot_be_certified_by_previous_eligible_context(db, release, load_case):
    repo = PostgresRepository(db)
    repo.install(release)
    order = load_case("complete")
    updated = order.model_copy(
        update={"context": order.context.model_copy(update={"rule_scope": "unreviewed"})}
    )

    def item(generation, source):
        return input_snapshot(
            "MICA-37", generation, source, context=source.context.model_dump(mode="json")
        )

    repo.create(item(0, order), "creator", "new")
    repo.advance(mutation("change", action="CONTEXT", rule_scope="unreviewed"), item(1, updated))
    fresh = run_pipeline(updated, release, input_generation=1)
    assert not fresh.validation.approval_eligible
    assert "UNVERIFIED_ORDER_SCOPE" in {i.code for i in fresh.validation.issues}
    stale = run_pipeline(order, release, input_generation=1)
    assert stale.validation.approval_eligible
    with pytest.raises(Conflict, match="EVIDENCE_MISMATCH"):
        repo.commit_revision(
            mutation("run", generation=1),
            stale.decision,
            report=stale.validation,
            evidence=RevisionEvidence.from_draft(stale),
        )
    assert repo.state("MICA-37").working_revision_id is None
    assert len(repo.events("MICA-37")) == 2
    with db.connect() as connection:
        for table in (
            "decision_revision",
            "validation_report",
            "validation_job",
            "decision_evidence",
        ):
            assert connection.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"] == 0


def test_exact_duplicate_configuration_cannot_hide_behind_projection(db, release):
    from psycopg.errors import CheckViolation

    repo = PostgresRepository(db)
    repo.install(release)
    raw = release.model_dump(mode="json", exclude={"snapshot_id"})
    raw["config_revisions"].append(raw["config_revisions"][0])
    new_id = canonical_hash(raw)
    with pytest.raises(CheckViolation), db.connect() as connection:
        connection.execute(
            "INSERT INTO knowledge_snapshot VALUES(%s,%s)",
            (new_id, canonical_json({"snapshot_id": new_id, **raw})),
        )
        connection.execute(
            """INSERT INTO snapshot_config SELECT %s,function_id,config_revision_id
               FROM snapshot_config WHERE knowledge_snapshot_id=%s""",
            (new_id, release.snapshot_id),
        )
    with pytest.raises(Missing):
        repo.knowledge(new_id)


@pytest.mark.parametrize("component", ["experience", "compositions"])
def test_published_rule_and_composition_must_be_reversioned(
    db, native_bundle, release, tmp_path, component
):
    import hashlib
    import json
    import shutil

    import yaml
    from openpyxl import load_workbook

    from busconfig.knowledge.snapshots import compile_knowledge

    folder = shutil.copytree(native_bundle / "knowledge", tmp_path / "release")
    inputs = release.contents.inputs
    document = getattr(inputs, component)
    path = folder / document.original_path
    if component == "experience":
        book = load_workbook(path)
        cell = book["Rules"]["H2"]
        condition = json.loads(cell.value)
        condition["value"] = False
        cell.value = json.dumps(condition)
        book.save(path)
        book.close()
    else:
        data = yaml.safe_load(path.read_text())
        obligations = data["templates"][0]["obligations"]
        activate = next(o for o in obligations if o["clause_id"] == "activate")
        activate["required_fields"]["steady_supply"] = True
        path.write_text(yaml.safe_dump(data))
    next_document = document.model_copy(
        update={
            "document_id": document.document_id + "-r2",
            "business_revision": "Mica-edited-r2",
            "byte_hash": "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    )
    new_inputs = inputs.model_copy(update={component: next_document})
    other = compile_knowledge(new_inputs, directory=folder).validated_snapshot()
    assert other.snapshot_id != release.snapshot_id
    repo = PostgresRepository(db)
    repo.install(release)
    with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
        repo.install(other)


def test_upgrade_registers_existing_authoring_rows(monkeypatch, release, load_case):
    from busconfig.persistence import migrate as runner
    from tests.postgres import isolated_schema

    files = runner.migrations()
    with isolated_schema(apply=False) as db:
        with monkeypatch.context() as patch:
            patch.setattr(runner, "migrations", lambda: files[:2])
            runner.migrate(db)
        repo = PostgresRepository(db)
        repo.install(release)
        assert runner.migrate(db)[0] == "003_authoring_and_baseline_sources.sql"
        ids = {
            source_block_id(release.contents.inputs.attributes, f.sheet_locator)
            for f in release.contents.attributes.assertions
        } | {f.source_block_id for f in release.contents.rules.rules}
        with db.connect() as connection:
            bound = connection.execute(
                "SELECT identifier FROM identity_binding WHERE namespace='source'"
            ).fetchall()
        assert ids and ids <= {row["identifier"] for row in bound}
        old = load_case("E01").source_documents[0]
        item = snapshot().model_copy(
            update={"documents": (old.model_copy(update={"document_id": next(iter(ids))}),)}
        )
        with pytest.raises(Conflict, match="IDENTITY_CONFLICT"):
            repo.create(item, "reviewer", "register")


def test_deferred_failure_rolls_back_entire_native_run(db, release, load_case):
    from psycopg.errors import CheckViolation

    order = load_case("complete")
    repo = PostgresRepository(db)
    repo.install(release)
    repo.create(input_snapshot("MICA-37", 0, order), "reviewer", "register")
    draft = run_pipeline(order, release)
    with db.connect() as c:
        registered = c.execute("SELECT count(*) AS n FROM identity_binding").fetchone()["n"]
        c.execute("""
            CREATE CONSTRAINT TRIGGER injected AFTER UPDATE ON order_root
              DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION immutable_record()
        """)
    with pytest.raises(CheckViolation, match="IMMUTABLE"):
        repo.commit_revision(
            mutation(),
            draft.decision,
            report=draft.validation,
            evidence=RevisionEvidence.from_draft(draft),
        )
    assert repo.state("MICA-37").working_revision_id is None
    assert len(repo.events("MICA-37")) == 1
    with db.connect() as c:
        assert c.execute("SELECT count(*) AS n FROM identity_binding").fetchone()["n"] == registered
        for name in (
            "selection",
            "decision_revision",
            "decision_evidence",
            "validation_job",
            "validation_report",
        ):
            assert c.execute(f"SELECT count(*) AS n FROM {name}").fetchone()["n"] == 0


def test_native_input_requires_proof_to_verify_context(db, release, load_case):
    repo = PostgresRepository(db)
    repo.install(release)
    order = load_case("complete")
    repo.create(input_snapshot("MICA-37", 0, order), "editor", "start")
    result = run_pipeline(order, release)
    with pytest.raises(Conflict, match="EVIDENCE_REQUIRED"):
        repo.commit_revision(mutation(), result.decision, report=result.validation)
    assert repo.state("MICA-37").working_revision_id is None
    assert repo.prior(mutation()) is None


@pytest.mark.parametrize("legacy", [True, False])
def test_opaque_baseline_metadata_is_not_a_source(monkeypatch, load_case, legacy):
    from busconfig.persistence import migrate as runner
    from tests.postgres import isolated_schema

    files = runner.migrations()
    with isolated_schema(apply=False) as db:
        with monkeypatch.context() as patch:
            patch.setattr(runner, "migrations", lambda: files[:2] if legacy else files)
            runner.migrate(db)
        repo = PostgresRepository(db)
        order = load_case("complete")
        opaque = order.source_documents[0].model_copy(update={"document_id": "plain-metadata"})
        values = (
            False,
            None,
            0,
            "",
            {},
            [{"documents": 0}],
            [{"documents": [{"document_id": "unrelated"}]}],
            [{"documents": [opaque.model_dump(mode="json")]}],
        )
        stored = []
        for ix, value in enumerate(values):
            item = snapshot(order=f"order-{ix}").model_copy(
                update={
                    "documents": order.source_documents if legacy else (),
                    "context": {"baselines": value, "operator_status": None},
                }
            )
            repo.create(item, "reviewer", "start")
            stored.append(item)
        # Even metadata which resembles an order header need not have typed
        # baseline documents. No arbitrary nested key should break an upgrade.
        for ix, value in enumerate(values):
            item = snapshot(order=f"similar-{ix}").model_copy(
                update={
                    "context": {
                        "baselines": value,
                        "order_snapshot_id": "S0",
                        "catalog_function_ids": (),
                    }
                }
            )
            repo.create(item, "reviewer", "start")
            stored.append(item)
        runner.migrate(db)
        assert not runner.migrate(db)
        for item in stored:
            assert canonical_json(repo.snapshot(item.order_id, 0)) == canonical_json(item)
        with db.connect() as connection:
            assert not connection.execute(
                "SELECT 1 FROM identity_binding WHERE identifier IN ('unrelated','plain-metadata')"
            ).fetchall()


@pytest.mark.parametrize("changed", [False, True])
def test_upgrade_preserves_typed_baseline_checks(monkeypatch, load_case, changed):
    from psycopg.errors import UniqueViolation

    from busconfig.persistence import migrate as runner
    from tests.postgres import isolated_schema

    files = runner.migrations()
    with isolated_schema(apply=False) as db:
        with monkeypatch.context() as patch:
            patch.setattr(runner, "migrations", lambda: files[:2])
            runner.migrate(db)
        repo = PostgresRepository(db)
        order = with_baseline(load_case("complete"), changed)
        old = order.context.baselines[0]
        if not changed:
            unique = old.documents[0].model_copy(update={"document_id": "historical-only"})
            old = old.model_copy(update={"documents": (unique,)})
        context = order.context.model_copy(update={"baselines": (old,)})
        # Simulate the 002 API accepting a caller's typed context before the ledger pin.
        item = input_snapshot("original", 0, order).model_copy(
            update={"context": context.model_dump(mode="json")}
        )
        repo.create(item, "reviewer", "start")
        if changed:
            with pytest.raises(UniqueViolation):
                runner.migrate(db)
            with db.connect() as connection:
                assert (
                    connection.execute("SELECT count(*) AS n FROM schema_migration").fetchone()["n"]
                    == 2
                )
        else:
            runner.migrate(db)
            with db.connect() as connection:
                assert connection.execute(
                    "SELECT 1 FROM identity_binding WHERE identifier='historical-only'"
                ).fetchone()
        assert repo.snapshot("original", 0) == item
