"""Install a verified knowledge release and its exact set of owners."""

from dataclasses import dataclass

from busconfig.domain.serialization import canonical_json
from busconfig.knowledge.snapshots import CompiledKnowledgeSnapshot, SnapshotCompilation
from busconfig.persistence.records import Conflict
from busconfig.persistence.transactions import require, transaction


def checked(release: CompiledKnowledgeSnapshot):
    return SnapshotCompilation(
        draft_snapshot=release, issues=release.contents.issues
    ).validated_snapshot()


def install(db, release: CompiledKnowledgeSnapshot) -> str:
    with transaction(db) as connection:
        return install_on(connection, release)


def install_on(connection, release: CompiledKnowledgeSnapshot) -> str:
    """Install on a caller transaction that can also record the release decision."""
    release = checked(release)
    identity = release.snapshot_id
    encoded = canonical_json(release)
    configs = sorted(release.config_revisions, key=lambda config: config.config_revision_id)
    ids = [config.config_revision_id for config in configs]
    functions = [config.function_id for config in configs]
    result = connection.execute(
        """INSERT INTO knowledge_snapshot (id,body) VALUES (%s,%s)
           ON CONFLICT(id) DO NOTHING""",
        (identity, encoded),
    )
    if not result.rowcount:
        if read_bytes(connection, identity) != encoded:
            raise Conflict("KNOWLEDGE_CONTENT_CONFLICT")
        return identity
    # Sorted insertion order avoids deadlocks installing overlapping releases.
    connection.execute(
        """INSERT INTO config_revision(id,function_id)
           SELECT * FROM unnest(%s::text[],%s::text[]) ON CONFLICT(id) DO NOTHING""",
        (ids, functions),
    )
    connection.execute(
        """INSERT INTO snapshot_config SELECT %s,* FROM unnest(%s::text[],%s::text[])""",
        (identity, functions, ids),
    )
    return identity


def read_bytes(connection, identity):
    return require(
        connection.execute(
            "SELECT body FROM knowledge_snapshot WHERE id=%s",
            (identity,),
        )
    )["body"]


@dataclass(frozen=True)
class RecordedKnowledge:
    snapshot: CompiledKnowledgeSnapshot
    problem: str | None


def read_recorded(connection, identity) -> RecordedKnowledge:
    """Read only the exact, append-only installation. Never admit a file or draft here."""
    raw = read_bytes(connection, identity)
    release = CompiledKnowledgeSnapshot.model_validate_json(raw)
    if release.snapshot_id != identity or canonical_json(release) != raw:
        raise Conflict("KNOWLEDGE_CONTENT_CONFLICT")
    compilation = SnapshotCompilation(draft_snapshot=release, issues=release.contents.issues)
    return RecordedKnowledge(release, compilation.recorded_problem())


def read_snapshot(connection, identity):
    record = read_recorded(connection, identity)
    if record.problem:
        raise Conflict(record.problem)
    return record.snapshot
