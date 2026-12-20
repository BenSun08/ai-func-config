"""Execute only PostgreSQL 16 tools installed in the pinned maintenance image."""

import hashlib
import re
import subprocess

from busconfig.operations import config


def _run(program, arguments, *, source=None, dest=subprocess.PIPE):
    # Never inherit PG*, a service definition, a command shell or a search path.
    env = {
        "PGDATABASE": "busconfig",
        "PGHOST": "db",
        "PGPORT": "5432",
        "PGUSER": "busconfig",
        "PGPASSWORD": config._read("database"),
        "PGCONNECT_TIMEOUT": "5",
        "PGAPPNAME": "busconfig-maintenance",
        "LD_LIBRARY_PATH": "/opt/pg/lib",
        "LC_ALL": "C",
        "TZ": "UTC",
    }
    return subprocess.run(
        [
            "/opt/pg/bin/" + program,
            "--no-password",
            "--no-owner",
            "--no-privileges",
            "--no-comments",
            "--no-publications",
            "--no-subscriptions",
            *arguments,
        ],
        env=env,
        stdin=source if source is not None else subprocess.DEVNULL,
        stdout=dest,
        stderr=subprocess.DEVNULL,
        timeout=600,
        check=True,
    ).stdout


def dump(snapshot, output):
    _run("pg_dump", ["--format=custom", "--snapshot=" + snapshot], dest=output)


def schema_hash(snapshot):
    raw = _run("pg_dump", ["--schema-only", "--snapshot=" + snapshot])
    # The text format pairs two psql directives with a fresh random token on each run.
    definition = re.sub(rb"(?m)^\\(un)?restrict [a-zA-Z0-9]+$", rb"\\\1restrict", raw)
    if b"CREATE TABLE" not in definition:
        raise ValueError("SCHEMA_DUMP_FAILED")
    return hashlib.sha256(definition).hexdigest()


def restore(source):
    _run(
        "pg_restore",
        ["--dbname=busconfig", "--format=custom", "--single-transaction", "--exit-on-error"],
        source=source,
        dest=subprocess.DEVNULL,
    )
