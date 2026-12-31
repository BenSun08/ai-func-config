"""The desktop application owns the current project. No window supplies local paths."""

import sqlite3
from contextlib import ExitStack, closing
from functools import wraps
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock

from busconfig.desktop import (
    advice,
    chapters,
    comparison,
    experience,
    exports,
    provider,
    records,
    review,
    runs,
)
from busconfig.desktop.backup import restore_into, snapshot, verify
from busconfig.desktop.boundary import Credentials, Fault, Files, Provider
from busconfig.desktop.commands import (
    Backup,
    Configure,
    Create,
    Import,
    Intake,
    Open,
    OrderPreview,
    Preview,
    Publish,
    Query,
    Restore,
    Upgrade,
)
from busconfig.desktop.copies import Copy
from busconfig.desktop.intake import bind, current_binding, needs_rebinding, preview
from busconfig.desktop.library import import_library, publish_library
from busconfig.desktop.schema import VERSION
from busconfig.desktop.storage import local, publish, sync_folder, writer
from busconfig.desktop.store import (
    Store,
    ignore,
    installation_slot,
    previous,
    project_connection,
    slot_id,
    slot_path,
)
from busconfig.domain.serialization import canonical_hash


def project_view(store):
    state = store.state()
    try:
        state["binding"] = current_binding(store)
        if needs_rebinding(state["binding"]):
            state["rebind_required"] = True
    except Fault as exc:
        if exc.code != "BIND_ORDER_FIRST":
            raise
    return state


def locked(method):
    @wraps(method)
    def serialized(self, *args, **kwargs):
        with self.lock:
            return method(self, *args, **kwargs)

    return serialized


class Workstation:
    def __init__(
        self,
        home: Path,
        files: Files,
        *,
        inject=ignore,
        credentials: Credentials | None = None,
        transport: Provider | None = None,
    ):
        self.lock = RLock()
        self.runner = runs.Runner(self)
        self.home = local(home)
        self.files = files
        self.credentials = credentials if credentials is not None else provider.WindowsCredentials()
        self.transport = transport if transport is not None else provider.Direct()
        self.inject = inject
        self.active: Store | None = None
        self.order_preview = None

    @property
    def store(self) -> Store:
        if self.active is None:
            raise Fault("NO_PROJECT")
        return self.active

    @locked
    def close(self):
        self.runner.job = None
        self.order_preview = None
        if self.active:
            self.active.close()
            self.active = None

    def projects(self, pending=None):
        if not self.home.exists():
            return []
        rows = []
        slots = {
            installation_slot(op, pending)
            for op in ("project.create", "project.restore", "project.upgrade")
        }
        for folder in sorted(self.home.iterdir()):
            if pending and folder.name not in slots:
                continue
            try:
                file = slot_path(self.home, folder.name) / "project.sqlite"
            except Fault:
                continue  # Ignore incomplete staging and paths outside this workspace.
            try:
                with closing(project_connection(file, readonly=True)) as db:
                    info = db.execute("SELECT name,identity FROM project").fetchone()
                    version = db.execute("PRAGMA user_version").fetchone()[0]
                    row = {"project": folder.name, "name": info[0], "identity": info[1]}
                    if 0 < version < VERSION:
                        row["upgrade"] = True
                    if version > VERSION:
                        row["error"] = "NEWER_SCHEMA"
                    rows.append(row)
            except (sqlite3.Error, OSError, Fault, TypeError):
                rows.append({"project": folder.name, "error": "UNREADABLE"})
        return rows

    @locked
    def read(self, query: Query):
        if query.resource == "projects":
            return self.projects(query.target)
        store = self.store
        if query.resource == "state":
            return [project_view(store)]
        if query.resource == "runs":
            return [dict(row) for row in store.db.execute("SELECT * FROM runs ORDER BY rowid DESC")]
        if query.resource == "exports":
            return exports.entries(store, query)
        if query.resource == "confirmations":
            return [
                store.load(row[0]) | {"receipt": row[0]}
                for row in store.db.execute(
                    "SELECT receipt,revision FROM confirmations ORDER BY rowid DESC"
                )
                if not query.revision or query.revision == row[1]
            ]
        if query.resource in {
            "revisions",
            "coverage",
            "trace",
            "choices",
            "issues",
            "targets",
            "scopes",
            "rule_checks",
            "release_checks",
        }:
            return records.read(store, query)
        if query.resource == "evidence" and query.revision:
            return records.read(store, query)
        # An explicit revision always follows that run's pins, even after
        # rebinding another order, changing a draft or selecting a new release.
        manifest = None
        if query.revision and query.resource in {
            "library",
            "chapters",
            "experience",
            "inputs",
            "requirements",
        }:
            manifest = store.load(records.summary(store, query.revision)["manifest"])
        if query.resource == "experience":
            return experience.rows_for(store, query.target, manifest=manifest)
        if query.resource in {"library", "chapters"}:
            if manifest:
                key = manifest["library"]
            else:
                state = store.state()
                key = state["library"] if query.target == "published" else state["library_draft"]
            if not key:
                return []
            details = store.load(key)
            if query.resource == "chapters":
                return chapters.evidence(details, query.target)
            return details["rows"]
        if query.resource in {"requirements", "evidence", "inputs"}:
            binding = store.load(manifest["binding"]) if manifest else current_binding(store)
            if query.resource == "inputs" and query.target in {
                "issues",
                "root_demands",
                "residual_demands",
                "links",
            }:
                return store.load(binding["linked"]).get(query.target, [])
            ledger = store.load(binding["ledger"])
            if query.resource == "inputs":
                return ledger["source_documents"]
            if query.resource == "requirements":
                return ledger["clauses"] if query.target == "clauses" else ledger["requirements"]
            return [
                b
                for b in ledger["source_blocks"]
                if not query.target or b["block_id"] == query.target
            ]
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
                result = project_view(new)
            check()
        except BaseException:
            if new is not old:
                new.close()
            raise
        if new is not old:
            self.close()
            self.active = new
        return result

    def install(self, command: Create | Restore | Upgrade, check):
        slot = slot_id(command)
        folder = slot_path(self.home, slot)
        if not folder.exists():
            self.home.mkdir(parents=True, exist_ok=True)
            with ExitStack() as locks:
                creating = isinstance(command, Create)
                backup = None
                copy = None
                if isinstance(command, Upgrade):
                    if self.runner.job:
                        raise Fault("RUN_IN_PROGRESS")
                    previous_slot = slot_path(self.home, command.project)
                    origin = locks.enter_context(
                        Store(previous_slot, backup_only=True, inject=self.inject)
                    )
                    destination = local(self.files.resolve(command.destination, "backup"))
                    if not destination.is_dir() or destination.is_relative_to(self.home):
                        raise Fault("INVALID_DESTINATION")
                    copy = Copy(self.home, previous_slot, destination, operation="upgrade")
                    backup = snapshot(origin, destination, canonical_hash(command), check)
                    source = destination / backup["folder"]
                    meta = verify(source)
                    if canonical_hash(meta) != backup["manifest"]:
                        raise Fault("INVALID_BACKUP")
                elif isinstance(command, Restore):
                    source = self.files.resolve(command.handle, "restore")
                    meta = verify(source)
                    # Keep the backup read-only. Serialize retries in this workspace.
                    locks.enter_context(writer(self.home))
                    copy = Copy(self.home, source, source, operation="restore")
                if copy:
                    staging = locks.enter_context(copy.staged(meta))
                    receipt = restore_into(source, staging, self.inject, meta)
                else:
                    staging = Path(
                        locks.enter_context(TemporaryDirectory(prefix=".install-", dir=self.home))
                    )
                with Store(
                    staging,
                    slot=slot,
                    creating=creating,
                    verified_copy=copy is not None,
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
                        # Backup bytes do not grant permission to use this machine's
                        # credentials or network. Keep historical run pins unchanged.
                        store.db.execute(
                            "UPDATE project SET connection=?", ('{"mode":"disabled"}',)
                        )
                        result = store.state() | {"restored": receipt}
                        if backup:
                            result["backup"] = backup
                        return result

                    store.apply(command, check, install)
                    store.verify()
                    if not creating:
                        current = store.state()
                        try:
                            if current["confirmed"]:
                                review.current(store)
                            elif current["revision"]:
                                review.replay(store)
                        except (Fault, LookupError, TypeError, ValueError, AttributeError):
                            # Content hashes alone cannot prove the objects belong
                            # to this revision or have the expected business shape.
                            raise Fault("INVALID_BACKUP") from None
                    if copy:
                        copy.save_installed(store.db)
                    self.inject("install_verified")
                sync_folder(staging)
                if copy:
                    copy.verify_complete()
                check()
                publish(staging, folder)
            self.inject("project_published")
        return self.switch(slot, check, command)

    @locked
    def execute(self, command, check):
        if isinstance(command, Open):
            return self.switch(command.project, check)
        if isinstance(command, Create | Restore | Upgrade):
            return self.install(command, check)
        store = self.store
        if command.op.startswith("run."):
            return self.runner.execute(command, check)
        if isinstance(command, Configure):
            return store.apply(command, check, lambda: advice.configure(store, command))
        if self.runner.job:
            raise Fault("RUN_IN_PROGRESS")
        if command.op in ("compare", "compare.template"):
            return comparison.execute(store, self.files, command, check)
        if command.op.startswith("export."):
            return exports.execute(store, self.files, command, check)
        if isinstance(command, Preview):
            return review.execute(store, command)
        if command.op.startswith("review."):
            return store.apply(command, check, lambda: review.execute(store, command))
        if isinstance(command, Import) and command.op == "library.import":
            return store.apply(
                command,
                check,
                lambda: import_library(store, self.files.resolve(command.handle, "library")),
            )
        if isinstance(command, Publish) and command.op == "library.publish":
            return store.apply(command, check, lambda: publish_library(store, command.draft))
        if command.op.startswith("experience.") or command.op == "library.select":
            return store.apply(
                command, check, lambda: experience.execute(store, self.files, command, check)
            )
        if isinstance(command, OrderPreview):
            self.order_preview = None
            self.order_preview, result = preview(store, self.files, command, check)
            return result
        if isinstance(command, Intake):
            return store.apply(
                command, check, lambda: bind(store, self.files, command, self.order_preview)
            )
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
