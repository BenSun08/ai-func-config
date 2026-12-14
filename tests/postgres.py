"""Isolated PostgreSQL schema, scoped to the marked disposable database."""

import os
from contextlib import contextmanager
from urllib.parse import urlsplit
from uuid import uuid4

import psycopg
from psycopg import sql

from busconfig.persistence.migrate import Database, migrate


def _test_database_url():
    message = "Set BUSCONFIG_TEST_DATABASE_URL for the local disposable busconfig_test database"
    url = os.environ.get("BUSCONFIG_TEST_DATABASE_URL", "")
    parsed = urlsplit(url)
    if (
        not url
        or url == os.environ.get("BUSCONFIG_DATABASE_URL")
        or parsed.scheme != "postgresql"
        or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
        or parsed.username != "busconfig_test"
        or parsed.path != "/busconfig_test"
        or parsed.query
        or parsed.fragment
        or not parsed.password
    ):
        raise RuntimeError(message)
    return url


@contextmanager
def isolated_schema(*, apply=True):
    url = _test_database_url()
    schema = "bc_" + uuid4().hex
    identifier = sql.Identifier(schema)
    with psycopg.connect(url, autocommit=True, connect_timeout=5) as guard:
        marker = guard.execute("""
            SELECT current_database(), current_user, shobj_description(oid, 'pg_database')
              FROM pg_database WHERE datname = current_database()
        """).fetchone()
        if marker != ("busconfig_test", "busconfig_test", "busconfig:disposable-tests:v1"):
            raise RuntimeError("Refusing an unmarked or non-test PostgreSQL database")
        guard.execute(sql.SQL("CREATE SCHEMA {}").format(identifier))
        try:
            database = Database(url, schema=schema)
            if apply:
                migrate(database)
            yield database
        finally:
            guard.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(identifier))
