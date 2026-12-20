"""Physical PostgreSQL boundary for the dedicated release and per-schema tests."""

import hashlib
from contextlib import contextmanager

from psycopg import sql

from busconfig.persistence.migrate import Database, check_current

# A migration adding a relation also needs a decision on how to back it up.
TABLES = tuple(
    """
approval change_event config_revision decision_evidence decision_revision export_job
export_request identity_binding knowledge_import knowledge_release knowledge_snapshot
order_root order_snapshot schema_migration selection snapshot_config validation_job
validation_report workflow_attempt workflow_cancel workflow_run
""".split()
)
SEQUENCES = ("change_event_sequence_seq", "validation_report_sequence_seq")


def require_empty_schema(c):
    # Includes types, functions, sequences and views, even with no stored rows.
    occupied = c.execute("""
        SELECT EXISTS (
            SELECT 1 FROM pg_catalog.pg_depend
            WHERE refclassid='pg_catalog.pg_namespace'::regclass
                AND refobjid=current_schema()::regnamespace
        ) OR current_schema() IS NULL AS found
    """).fetchone()
    if occupied["found"]:
        raise ValueError("TARGET_NOT_EMPTY")


def require_dedicated(c, *, empty=False):
    """The product does not share a database with other schemas or applications."""
    extra = c.execute("""
        SELECT current_schema() IS DISTINCT FROM 'public'
          OR EXISTS (SELECT FROM pg_catalog.pg_namespace
              WHERE nspname NOT IN ('public','information_schema')
                AND nspname !~ '^pg_')
          OR EXISTS (SELECT FROM pg_catalog.pg_extension WHERE extname <> 'plpgsql')
          OR EXISTS (SELECT FROM pg_catalog.pg_largeobject_metadata)
          OR EXISTS (SELECT FROM pg_catalog.pg_foreign_server)
          OR EXISTS (SELECT FROM pg_catalog.pg_publication)
          OR EXISTS (SELECT FROM pg_catalog.pg_default_acl)
          OR EXISTS (SELECT FROM pg_catalog.pg_event_trigger)
          OR EXISTS (SELECT FROM pg_catalog.pg_stat_activity
              WHERE datname=current_database() AND pid<>pg_backend_pid()
                AND usename=current_user)
        AS found
    """).fetchone()
    if extra["found"]:
        raise ValueError("TARGET_NOT_EMPTY" if empty else "STORAGE_LAYOUT")
    if empty:
        require_empty_schema(c)


def _layout(c):
    rows = c.execute("""
        SELECT relkind,relname FROM pg_catalog.pg_class
        WHERE relnamespace=current_schema()::regnamespace AND relkind<>'i'
    """)
    expected = {**dict.fromkeys(TABLES, "r"), **dict.fromkeys(SEQUENCES, "S")}
    if {row["relname"]: row["relkind"] for row in rows} != expected:
        raise ValueError("STORAGE_LAYOUT")


def _drained(c):
    if c.execute("""
        SELECT EXISTS (SELECT FROM workflow_run WHERE status IN ('QUEUED','RUNNING'))
          OR EXISTS (SELECT FROM workflow_attempt WHERE outcome='RUNNING')
          OR EXISTS (SELECT FROM export_job WHERE status IN ('QUEUED','RUNNING')) AS busy
    """).fetchone()["busy"]:
        raise ValueError("QUEUE_NOT_DRAINED")


@contextmanager
def locked_snapshot(db: Database):
    """Call after stopping both writers. Hold SHARE locks through the final readback."""
    check_current(db)
    names = sql.SQL(",").join(sql.Identifier(db.schema, name) for name in TABLES)
    with db.connect() as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        c.execute(sql.SQL("LOCK TABLE {} IN SHARE MODE").format(names))
        if db.schema == "public":
            require_dedicated(c)
        _layout(c)
        _drained(c)
        c.execute("SET LOCAL timezone='UTC'")
        c.execute("SET LOCAL datestyle='ISO, YMD'")
        c.execute("SET LOCAL bytea_output='hex'")
        yield c, c.execute("SELECT pg_export_snapshot() AS id").fetchone()["id"]


def _table(c, name):
    # Compare whole physical rows, separately from their canonical domain hashes.
    # Only fixed-length digests leave PostgreSQL. Keep duplicates and ignore row order.
    query = sql.SQL("""
        SELECT sha256(convert_to(row_to_json(t)::text,'UTF8')) AS digest
        FROM {} AS t ORDER BY 1
    """).format(sql.Identifier(name))
    rows = 0
    digest = hashlib.sha256()
    with c.cursor(name="archive_rows") as cursor:
        for row in cursor.execute(query):
            rows += 1
            digest.update(row["digest"])
    return {"rows": rows, "sha256": digest.hexdigest()}


def fingerprint(c):
    """Include never-used sequences. A sequence advance need not insert a row."""
    return {
        "tables": {name: _table(c, name) for name in TABLES},
        "sequences": {
            name: c.execute(
                sql.SQL("SELECT last_value, is_called FROM {}").format(sql.Identifier(name))
            ).fetchone()
            for name in SEQUENCES
        },
    }
