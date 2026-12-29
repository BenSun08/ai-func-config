"""The workstation schema is independent of the PostgreSQL service."""

import sqlite3
from contextlib import contextmanager

from busconfig.desktop.boundary import Fault

APP_ID = 0x42555343
MIGRATIONS = (
    """
    CREATE TABLE objects (
        digest TEXT PRIMARY KEY, size INTEGER NOT NULL CHECK(size BETWEEN 0 AND 67108864)
    ) STRICT;
    CREATE TABLE drafts (
        digest TEXT PRIMARY KEY REFERENCES objects,
        kind TEXT NOT NULL CHECK(kind IN ('library','experience')),
        source TEXT REFERENCES objects, library TEXT REFERENCES releases,
        tested TEXT REFERENCES objects
    ) STRICT;
    CREATE TABLE releases (
        digest TEXT PRIMARY KEY REFERENCES drafts,
        published_by TEXT NOT NULL, published_at INTEGER NOT NULL
    ) STRICT;
    CREATE TABLE catalog (
        library TEXT NOT NULL REFERENCES releases,
        function TEXT NOT NULL, choice TEXT NOT NULL, ordinal INTEGER NOT NULL,
        PRIMARY KEY (library, function, choice), UNIQUE (library, choice),
        UNIQUE (library, ordinal)
    ) STRICT;
    CREATE TABLE generations (
        generation INTEGER PRIMARY KEY, library TEXT NOT NULL REFERENCES releases,
        experience TEXT REFERENCES releases, ledger TEXT NOT NULL REFERENCES objects,
        binding TEXT NOT NULL REFERENCES objects, UNIQUE (generation, library)
    ) STRICT;
    CREATE TABLE sources (
        generation INTEGER NOT NULL REFERENCES generations, role TEXT NOT NULL,
        content TEXT NOT NULL REFERENCES objects, pin TEXT NOT NULL REFERENCES objects,
        PRIMARY KEY (generation, role), UNIQUE (generation, content)
    ) STRICT;
    CREATE TABLE evidence (
        generation INTEGER NOT NULL REFERENCES generations, id TEXT NOT NULL,
        locator TEXT NOT NULL, role TEXT NOT NULL, PRIMARY KEY (generation, id),
        FOREIGN KEY (generation, role) REFERENCES sources
    ) STRICT;
    CREATE TABLE runs (
        id TEXT PRIMARY KEY, generation INTEGER NOT NULL, library TEXT NOT NULL,
        manifest TEXT NOT NULL REFERENCES objects,
        status TEXT NOT NULL CHECK(status IN
            ('queued','running','cancelled','interrupted','failed','complete')),
        stage TEXT NOT NULL, UNIQUE (id, library),
        FOREIGN KEY (generation, library) REFERENCES generations (generation, library)
    ) STRICT;
    CREATE TABLE revisions (
        id TEXT PRIMARY KEY, run TEXT NOT NULL, library TEXT NOT NULL, parent TEXT,
        payload TEXT NOT NULL REFERENCES objects, report TEXT NOT NULL REFERENCES objects,
        change TEXT REFERENCES objects, UNIQUE(id, library), UNIQUE(id, run),
        FOREIGN KEY (run, library) REFERENCES runs (id, library),
        FOREIGN KEY (parent, run) REFERENCES revisions (id, run)
    ) STRICT;
    CREATE UNIQUE INDEX one_root ON revisions(run) WHERE parent IS NULL;
    CREATE TABLE selections (
        revision TEXT NOT NULL, library TEXT NOT NULL, function TEXT NOT NULL,
        choice TEXT NOT NULL, PRIMARY KEY (revision, function),
        FOREIGN KEY (revision, library) REFERENCES revisions (id, library),
        FOREIGN KEY (library, function, choice) REFERENCES catalog
    ) STRICT;
    CREATE TABLE confirmations (
        receipt TEXT PRIMARY KEY REFERENCES objects, revision TEXT NOT NULL REFERENCES revisions
    ) STRICT;
    CREATE TABLE project (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        identity TEXT NOT NULL, name TEXT NOT NULL, actor TEXT NOT NULL,
        generation INTEGER NOT NULL DEFAULT 0,
        library TEXT REFERENCES releases, experience TEXT REFERENCES releases,
        library_draft TEXT REFERENCES drafts, experience_draft TEXT REFERENCES drafts,
        run TEXT REFERENCES runs, revision TEXT REFERENCES revisions,
        confirmed TEXT REFERENCES confirmations,
        connection TEXT NOT NULL DEFAULT '{"mode":"disabled"}'
    ) STRICT;
    CREATE TABLE commands (
        key TEXT PRIMARY KEY, op TEXT NOT NULL, request TEXT NOT NULL,
        stage TEXT NOT NULL CHECK(stage IN ('prepared','committed')),
        result TEXT, CHECK((stage='committed')=(result IS NOT NULL))
    ) STRICT;
    CREATE TABLE events (
        seq INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE REFERENCES commands,
        op TEXT NOT NULL, actor TEXT NOT NULL, at INTEGER NOT NULL,
        generation INTEGER NOT NULL, revision TEXT REFERENCES revisions,
        result TEXT NOT NULL
    ) STRICT;
    """,
    """
    CREATE TABLE dispatches (
        id TEXT PRIMARY KEY, request TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('sending','uncertain','complete','failed')),
        receipt TEXT REFERENCES objects
    ) STRICT;
    CREATE TABLE exports (
        key TEXT PRIMARY KEY REFERENCES commands, receipt TEXT NOT NULL REFERENCES confirmations,
        manifest TEXT NOT NULL REFERENCES objects, title TEXT NOT NULL
    ) STRICT;
    """,
)
VERSION = len(MIGRATIONS)


@contextmanager
def transaction(db: sqlite3.Connection):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def schema(db):
    return list(
        map(
            tuple,
            db.execute(
                "SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE sql NOT NULL ORDER BY name"
            ),
        )
    )


def migrate(db, inject, *, creating=False, target=VERSION):
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version > target:
        raise Fault("NEWER_SCHEMA")
    if creating:
        if version or schema(db):
            raise Fault("INVALID_PROJECT")
    elif version < 1 or db.execute("PRAGMA application_id").fetchone()[0] != APP_ID:
        raise Fault("INVALID_PROJECT")
    else:
        verify_schema(db, version)
    if version == target:
        return
    with transaction(db):
        db.execute(f"PRAGMA application_id = {APP_ID}")
        for step in range(version, target):
            # executescript would commit the open transaction before applying the DDL.
            for statement in MIGRATIONS[step].split(";"):
                if statement.strip():
                    db.execute(statement)
            db.execute(f"PRAGMA user_version = {step + 1}")
            inject("migration")


def verify_schema(db, version):
    if not 1 <= version <= VERSION:
        raise Fault("NEWER_SCHEMA" if version > VERSION else "INVALID_PROJECT")
    expected = sqlite3.connect(":memory:")
    try:
        migrate(expected, lambda _: None, creating=True, target=version)
        if schema(db) != schema(expected):
            raise Fault("INVALID_SCHEMA")
    finally:
        expected.close()


def integrity(db):
    if (
        db.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok"
        or db.execute("PRAGMA foreign_key_check").fetchone() is not None
        or db.execute("SELECT count(*) FROM project").fetchone()[0] != 1
    ):
        raise Fault("INVALID_PROJECT")
