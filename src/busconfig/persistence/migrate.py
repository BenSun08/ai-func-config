"""Run only the in-package, checksummed PostgreSQL migration sequence."""

import hashlib
import os
import re
import sys
from dataclasses import dataclass, field
from importlib.resources import files

import psycopg
from psycopg.rows import dict_row


class SchemaError(RuntimeError):
    """The current installed version is not compatible with this package."""


@dataclass(frozen=True)
class Database:
    url: str = field(repr=False)
    schema: str = "public"

    def __post_init__(self):
        if not self.url.startswith("postgresql://") or not re.fullmatch(
            r"public|bc_[0-9a-f]{32}", self.schema
        ):
            raise ValueError("Expected a PostgreSQL URL and a permitted schema")

    @classmethod
    def from_env(cls):
        from busconfig.operations.config import database, deployment

        if deployment(os.environ):
            return database()
        return cls(os.environ.get("BUSCONFIG_DATABASE_URL", ""))

    def connect(self):
        return psycopg.connect(
            self.url,
            connect_timeout=5,
            options=f"-csearch_path={self.schema} -clock_timeout=8000 -cstatement_timeout=30000",
            row_factory=dict_row,
        )


@dataclass(frozen=True)
class Migration:
    name: str
    sql: str

    @property
    def checksum(self):
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


def migrations() -> tuple[Migration, ...]:
    folder = files(__package__).joinpath("migrations")
    result = []
    for item in sorted(folder.iterdir(), key=lambda file: file.name):
        if item.name.endswith(".sql"):
            if not re.fullmatch(rf"{len(result) + 1:03d}_[a-z0-9_]+\.sql", item.name):
                raise SchemaError("SCHEMA_MIGRATION_SEQUENCE")
            result.append(Migration(item.name, item.read_bytes().decode("utf-8")))
    if not result:
        raise SchemaError("SCHEMA_MISSING_MIGRATIONS")
    return tuple(result)


def _pending(connection):
    expected = migrations()
    rows = connection.execute(
        "SELECT name, checksum FROM schema_migration ORDER BY name"
    ).fetchall()
    if len(rows) > len(expected) or any(
        row != {"name": file.name, "checksum": file.checksum} for row, file in zip(rows, expected)
    ):
        raise SchemaError("SCHEMA_HISTORY_MISMATCH")
    return expected[len(rows) :]


def check_current(db: Database) -> None:
    with db.connect() as connection:
        try:
            if _pending(connection):
                raise SchemaError("SCHEMA_MIGRATION_REQUIRED")
        except psycopg.errors.UndefinedTable:
            raise SchemaError("SCHEMA_NOT_INSTALLED") from None


def migrate(db: Database) -> tuple[str, ...]:
    with db.connect() as connection:
        connection.execute("SELECT pg_advisory_xact_lock(7362501, hashtext(current_schema()))")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS schema_migration (
                name text PRIMARY KEY,
                checksum text NOT NULL,
                applied_at timestamptz NOT NULL DEFAULT clock_timestamp()
            )
        """)
        pending = _pending(connection)
        for file in pending:
            connection.execute(file.sql)
            connection.execute(
                "INSERT INTO schema_migration(name, checksum) VALUES (%s, %s)",
                (file.name, file.checksum),
            )
        return tuple(file.name for file in pending)


def migrate_command() -> int:
    try:
        db = Database.from_env()
        applied = migrate(db)
        check_current(db)
    except (ValueError, OSError, SchemaError, psycopg.Error) as exc:
        print(
            f"Migration failed ({type(exc).__name__}). "
            "Check BUSCONFIG_DATABASE_URL, database availability and schema history.",
            file=sys.stderr,
        )
        return 2 if isinstance(exc, ValueError) else 3
    for file in migrations():
        status = "applied" if file.name in applied else "current"
        print(f"{status} {file.name} sha256:{file.checksum}")
    return 0
