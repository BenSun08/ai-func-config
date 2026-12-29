"""Local receipts for unpublished backups, restores and upgrades. Never scan a destination."""

import os
import secrets
from contextlib import contextmanager
from pathlib import Path

from busconfig.desktop.boundary import Fault
from busconfig.desktop.storage import (
    MAX_DATABASE,
    MAX_OBJECT,
    digest,
    directory_id,
    hex_digest,
    local,
    read_file,
    sync_folder,
    write_file,
)
from busconfig.desktop.store import decode
from busconfig.domain.serialization import canonical_hash, canonical_json


def require(condition):
    if not condition:
        raise Fault("STAGING_MISMATCH")


def checked(path, pins, limit=MAX_DATABASE):
    require(local(path).is_file() and path.stat().st_nlink == 1)
    require(digest(read_file(path, limit)) in pins)


class Copy:
    """Serialized by the source slot writer, or the home writer for restore."""

    def __init__(self, home: Path, source: Path, selected: Path, *, operation="backup"):
        self.parent = selected if operation == "backup" else home
        self.prefix = ".staging-" if operation == "backup" else ".install-"
        # Never persist paths or picker grants. Re-selecting the same folder with a
        # new command key or a fresh grant must still find an interrupted copy.
        scope = [operation]
        for path in source, selected:
            scope.extend((os.path.normcase(path), directory_id(path)))
        self.key = hex_digest(canonical_hash(scope))
        self.record = local(home / (".copy-" + self.key))
        self.recover()

    def recover(self):
        if not self.record.exists():
            return
        try:
            require(self.record.stat().st_nlink == 1)
            raw = read_file(self.record)
            data = decode(raw)
            require(isinstance(data, dict))
            checksum = data.pop("checksum")
            require(data["scope"] == self.key and checksum == canonical_hash(data))
            folder = local(self.parent / (self.prefix + hex_digest(data["token"])[:24]))
            if folder.exists():
                files = self.inventory(folder, data)
                # A large inventory can take time. Recheck each target just before
                # removing it, including the parent if the directory was replaced.
                objects = local(folder / "objects")
                for path, pins in files:
                    parent = "object_dir" if path.parent == objects else "folder"
                    require(directory_id(path.parent) == data[parent])
                    checked(path, pins)
                    path.unlink()
                if objects.exists():
                    require(directory_id(objects) == data["object_dir"])
                    objects.rmdir()
                require(directory_id(folder) == data["folder"])
                folder.rmdir()
                sync_folder(self.parent)
            checked(self.record, [digest(raw)])
            self.record.unlink()
            sync_folder(self.record.parent)
        except (ValueError, KeyError, TypeError, RecursionError):
            raise Fault("STAGING_MISMATCH") from None

    def inventory(self, folder, data, *, complete=False):
        # The receipt never supplies file paths. Validate the entire remaining
        # subset before removing anything, including after interrupted cleanup.
        require(directory_id(folder) == data["folder"])
        permitted = {"project.sqlite": [data["database"]], "manifest.json": [data["manifest"]]}
        if self.prefix == ".install-":
            permitted["writer.lock"] = [digest(b"")]
            if "installed" in data:
                permitted["project.sqlite"].append(data["installed"])
                permitted["installed.sqlite"] = [data["installed"]]
        if complete:
            expected = {"project.sqlite", "objects", "manifest.json"}
            if self.prefix == ".install-":
                expected = {"project.sqlite", "objects", "writer.lock"}
                permitted["project.sqlite"] = [data["installed"]]
            require({p.name for p in folder.iterdir()} == expected)
        remaining = set(data["objects"])
        objects = folder / "objects"
        files = []
        for path in folder.iterdir():
            if path == objects:
                require(directory_id(path) == data["object_dir"])
                for obj in path.iterdir():
                    pin = "sha256:" + obj.name
                    require(pin in remaining)
                    remaining.remove(pin)
                    checked(obj, [pin], MAX_OBJECT)
                    files.append((obj, [pin]))
            else:
                require(path.name in permitted)
                checked(path, permitted[path.name])
                files.append((path, permitted[path.name]))
        require(not complete or not remaining)
        return files

    def verify_complete(self):
        checked(self.record, [digest(self.receipt())])
        self.inventory(self.folder, self.data, complete=True)

    def receipt(self):
        return canonical_json(self.data | {"checksum": canonical_hash(self.data)})

    @contextmanager
    def staged(self, meta):
        token = digest(secrets.token_bytes(32))
        self.folder = local(self.parent / (self.prefix + hex_digest(token)[:24]))
        self.folder.mkdir(mode=0o700)
        objects = self.folder / "objects"
        objects.mkdir()
        self.data = {
            "scope": self.key,
            "token": token,
            "folder": directory_id(self.folder),
            "object_dir": directory_id(objects),
            "objects": list(meta["objects"]),
            "database": meta["database"],
            "manifest": canonical_hash(meta),
        }
        write_file(self.record, self.receipt())
        sync_folder(self.record.parent)
        try:
            yield self.folder
        finally:
            self.recover()

    def save_installed(self, db):
        # Until this point migration and journal writes affected only the memory
        # copy. Pin both disk images before creating or replacing either file.
        current = self.folder / "project.sqlite"
        pending = self.folder / "installed.sqlite"
        checked(current, [self.data["database"]])
        checked(self.record, [digest(self.receipt())])
        image = db.serialize()
        self.data["installed"] = digest(image)
        update = self.record.with_suffix(".new-" + secrets.token_hex(8))
        write_file(update, self.receipt())
        os.replace(update, self.record)
        sync_folder(self.record.parent)
        write_file(pending, image)
        del image
        checked(pending, [self.data["installed"]])
        require(directory_id(self.folder) == self.data["folder"])
        checked(current, [self.data["database"]])
        os.replace(pending, current)
