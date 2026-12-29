"""Verified, portable project copies. A restore never replaces its source or live project."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.desktop.boundary import Fault
from busconfig.desktop.schema import APP_ID, integrity, verify_schema
from busconfig.desktop.storage import (
    MAX_DATABASE,
    digest,
    hex_digest,
    local,
    publish,
    read_file,
    sync_folder,
    verify_object,
    write_file,
)
from busconfig.desktop.store import Store, decode, project_connection
from busconfig.domain.serialization import canonical_hash, canonical_json

DB = "project.sqlite"
MANIFEST = "manifest.json"


def inventory(db):
    return dict(db.execute("SELECT digest,size FROM objects ORDER BY digest"))


def verify(folder: Path):
    meta = decode(read_file(folder / MANIFEST))
    if not isinstance(meta, dict) or set(meta) != {
        "version",
        "database",
        "objects",
        "schema",
        "project",
        "request",
    }:
        raise Fault("INVALID_BACKUP")
    file = folder / DB
    if meta["version"] != 1 or meta["database"] != digest(read_file(file, MAX_DATABASE)):
        raise Fault("INVALID_BACKUP")
    if {p.name for p in folder.iterdir()} != {MANIFEST, DB, "objects"}:
        raise Fault("INVALID_BACKUP")
    with closing(project_connection(file, readonly=True)) as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version != meta["schema"] or db.execute("PRAGMA application_id").fetchone()[0] != APP_ID:
            raise Fault("INVALID_BACKUP")
        verify_schema(db, version)
        integrity(db)
        identity = db.execute("SELECT identity FROM project").fetchone()[0]
        objects = inventory(db)
        if identity != meta["project"] or objects != meta["objects"]:
            raise Fault("INVALID_BACKUP")
    root = local(folder / "objects")
    if {p.name for p in root.iterdir()} != {hex_digest(k) for k in objects}:
        raise Fault("INVALID_BACKUP")
    for key, size in objects.items():
        verify_object(root, key, size)
    return meta


def copy_objects(source, target, objects, inject):
    target.mkdir()
    for key, size in objects.items():
        data = verify_object(source, key, size)
        write_file(target / hex_digest(key), data)
        inject("backup_object")
    sync_folder(target)


def snapshot(store: Store, destination: Path, request: str, check):
    if not local(destination).is_dir() or destination.is_relative_to(store.folder):
        raise Fault("INVALID_DESTINATION")
    final = destination / ("backup-" + hex_digest(request)[:24])
    if not local(final).exists():
        store.verify()
        check()
        with TemporaryDirectory(prefix=".staging-", dir=destination) as path:
            staging = Path(path)
            file = staging / DB
            with closing(sqlite3.connect(file)) as target:
                store.db.backup(target)
                objects = inventory(target)
                target_version = target.execute("PRAGMA user_version").fetchone()[0]
            store.inject("backup_database")
            with file.open("r+b") as stream:
                os.fsync(stream.fileno())
            copy_objects(store.objects, staging / "objects", objects, store.inject)
            write_file(
                staging / MANIFEST,
                canonical_json(
                    {
                        "version": 1,
                        "schema": target_version,
                        "database": digest(read_file(file, MAX_DATABASE)),
                        "objects": objects,
                        "project": store.state()["identity"],
                        "request": request,
                    }
                ),
            )
            verify(staging)
            sync_folder(staging)
            store.inject("before_backup_publish")
            check()
            publish(staging, final)
            store.inject("after_backup_publish")
    meta = verify(final)
    if meta["request"] != request or meta["project"] != store.state()["identity"]:
        raise Fault("DESTINATION_EXISTS")
    return {"folder": final.name, "manifest": canonical_hash(meta)}


def restore_into(source: Path, folder: Path, inject):
    """Copy only the declared files, then verify the copy again before opening it writable."""
    meta = verify(source)
    write_file(folder / DB, read_file(source / DB, MAX_DATABASE))
    copy_objects(source / "objects", folder / "objects", meta["objects"], inject)
    write_file(folder / MANIFEST, canonical_json(meta))
    if verify(folder) != meta:
        raise Fault("INVALID_BACKUP")
    (folder / MANIFEST).unlink()
    inject("restore_verified")
    return canonical_hash(meta)
