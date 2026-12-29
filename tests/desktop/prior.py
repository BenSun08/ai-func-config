"""Generate a synthetic v1 order for the external upgrade drill."""

import sqlite3
from contextlib import closing
from shutil import copytree

from busconfig.desktop.schema import migrate, verify_schema
from busconfig.desktop.storage import digest
from busconfig.desktop.store import ignore

PRIOR = "a" * 32


def prior(home, source=None):
    folder = home / PRIOR
    folder.mkdir(parents=True)
    if source:
        copytree(source / "objects", folder / "objects")
    else:
        (folder / "objects").mkdir()
    with closing(sqlite3.connect(folder / "project.sqlite", isolation_level=None)) as db:
        migrate(db, ignore, creating=True, target=1)
        if not source:
            db.execute(
                "INSERT INTO project(singleton,identity,name,actor) VALUES(1,?,'Prism','A')",
                (PRIOR,),
            )
        else:
            # Copy the common tables only. V1 has no dispatches or paired exports.
            db.execute("ATTACH DATABASE ? AS origin", (str(source / "project.sqlite"),))
            for (table,) in db.execute(
                "SELECT name FROM main.sqlite_schema WHERE type='table'"
            ).fetchall():
                db.execute(f"INSERT INTO main.{table} SELECT * FROM origin.{table}")
        verify_schema(db, 1)
    return folder


def evidence(folder):
    return {
        p.relative_to(folder): digest(p.read_bytes())
        for p in folder.rglob("*")
        if p.is_file() and p.name != "writer.lock"
    }
