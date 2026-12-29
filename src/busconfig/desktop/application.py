"""The desktop application owns the current project. No window supplies local paths."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from busconfig.desktop.backup import restore_into, snapshot
from busconfig.desktop.boundary import Fault, Files
from busconfig.desktop.commands import Backup, Create, Open, Query, Restore
from busconfig.desktop.storage import local, publish, sync_folder
from busconfig.desktop.store import (
    Store,
    ignore,
    previous,
    project_connection,
    slot_id,
    slot_path,
)
from busconfig.domain.serialization import canonical_hash


class Workstation:
    def __init__(self, home: Path, files: Files, *, inject=ignore):
        self.home = local(home)
        self.files = files
        self.inject = inject
        self.active: Store | None = None

    @property
    def store(self) -> Store:
        if self.active is None:
            raise Fault("NO_PROJECT")
        return self.active

    def close(self):
        if self.active:
            self.active.close()
            self.active = None

    def projects(self):
        if not self.home.exists():
            return []
        rows = []
        for folder in sorted(self.home.iterdir()):
            try:
                file = slot_path(self.home, folder.name) / "project.sqlite"
            except Fault:
                continue  # Ignore incomplete staging and paths outside this workspace.
            try:
                with closing(project_connection(file, readonly=True)) as db:
                    info = db.execute("SELECT name,identity FROM project").fetchone()
                    rows.append({"project": folder.name, "name": info[0], "identity": info[1]})
            except (sqlite3.Error, OSError, Fault, TypeError):
                rows.append({"project": folder.name, "error": "UNREADABLE"})
        return rows

    def read(self, query: Query):
        if query.resource == "projects":
            return self.projects()
        store = self.store
        if query.resource == "state":
            return [store.state()]
        if query.resource == "command" and query.target:
            return [store.command_status(query.target)]
        if query.resource == "events":
            return [dict(row) for row in store.db.execute("SELECT * FROM events ORDER BY seq DESC")]
        raise Fault("UNAVAILABLE")

    def switch(self, slot, check, command=None):
        folder = slot_path(self.home, slot)
        old = self.active
        new = old if old and old.slot == slot else Store(folder, inject=self.inject)
        try:
            if command:
                result = previous(new.db, command)
                if result is None:
                    raise Fault("COMMAND_CONFLICT")
            else:
                result = new.state()
            check()
        except BaseException:
            if new is not old:
                new.close()
            raise
        if new is not old:
            self.close()
            self.active = new
        return result

    def install(self, command: Create | Restore, check):
        slot = slot_id(command)
        folder = slot_path(self.home, slot)
        if not folder.exists():
            self.home.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(prefix=".install-", dir=self.home) as path:
                staging = Path(path)
                creating = isinstance(command, Create)
                if not creating:
                    source = self.files.resolve(command.handle, "restore")
                    receipt = restore_into(source, staging, self.inject)
                with Store(
                    staging,
                    slot=slot,
                    creating=creating,
                    verified_copy=not creating,
                    inject=self.inject,
                ) as store:

                    def install():
                        if isinstance(command, Create):
                            store.db.execute(
                                "INSERT INTO project(singleton,identity,name,actor)"
                                " VALUES(1,?,?,?)",
                                (slot, command.name, command.actor),
                            )
                            return store.state()
                        return store.state() | {"restored": receipt}

                    store.apply(command, check, install)
                    store.verify()
                sync_folder(staging)
                check()
                publish(staging, folder)
                self.inject("project_published")
        return self.switch(slot, check, command)

    def execute(self, command, check):
        if isinstance(command, Open):
            return self.switch(command.project, check)
        if isinstance(command, Create | Restore):
            return self.install(command, check)
        store = self.store
        if isinstance(command, Backup):
            return store.apply(
                command,
                check,
                lambda result: result,
                prepare=lambda: snapshot(
                    store,
                    self.files.resolve(command.handle, "backup"),
                    canonical_hash(command),
                    check,
                ),
            )
        raise Fault("UNAVAILABLE")
