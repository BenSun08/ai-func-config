"""One project, one SQLite writer and one journal for all business commands."""

import json
import re
import sqlite3
from contextlib import ExitStack, closing, nullcontext
from pathlib import Path

from busconfig.desktop.boundary import Fault, milliseconds
from busconfig.desktop.commands import Mutation
from busconfig.desktop.schema import APP_ID, VERSION, integrity, migrate, transaction, verify_schema
from busconfig.desktop.storage import MAX_DATABASE, immutable, local, verify_object, writer
from busconfig.domain.serialization import canonical_hash, canonical_json, validate_domain_json


def ignore(*_):
    pass


def decode(data):
    validate_domain_json(data)
    return json.loads(data)


def slot_id(command):
    # A deterministic location allows create/restore retries even after a lost reply.
    return installation_slot(command.op, command.key)


def installation_slot(operation, key):
    return canonical_hash([operation, key])[7:39]


def slot_path(home, slot):
    if not re.fullmatch("[0-9a-f]{32}", slot):
        raise Fault("UNKNOWN_PROJECT")
    return local(home / slot)


def previous(db, command):
    row = db.execute("SELECT * FROM commands WHERE key=?", (command.key,)).fetchone()
    if row:
        if row["request"] != canonical_hash(command):
            raise Fault("COMMAND_CONFLICT")
        if row["stage"] == "committed":
            return decode(row["result"])
    return None


def project_connection(file: Path, *, readonly=False, memory=False):
    mode = "?mode=ro&immutable=1" if readonly else "?mode=rw"
    if not local(file).is_file() or file.stat().st_size > MAX_DATABASE:
        raise Fault("INVALID_PROJECT")
    # The workstation lock serializes request and background completion writes.
    if memory:
        # Keep the verified on-disk copy immutable through restore and migration.
        # A hard exit cannot leave an unverified SQLite rollback journal.
        with closing(project_connection(file, readonly=True)) as source:
            db = sqlite3.connect(":memory:", isolation_level=None, check_same_thread=False)
            try:
                source.backup(db)
            except BaseException:
                db.close()
                raise
    else:
        db = sqlite3.connect(
            file.as_uri() + mode, isolation_level=None, timeout=0, uri=True, check_same_thread=False
        )
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA foreign_keys=ON")
    if not readonly:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA max_page_count=65536")
    return db


class Store:
    def __init__(
        self,
        folder: Path,
        *,
        slot=None,
        creating=False,
        verified_copy=False,
        backup_only=False,
        inject=ignore,
    ):
        self.folder = local(folder)
        self.slot = slot or folder.name
        self.inject = inject
        self.objects = folder / "objects"
        self.stack = ExitStack()
        try:
            if not folder.is_dir():
                raise Fault("UNKNOWN_PROJECT")
            self.stack.enter_context(writer(folder))
            file = folder / "project.sqlite"
            if sum((creating, verified_copy, backup_only)) > 1:
                raise Fault("INVALID_PROJECT")
            if creating:
                self.objects.mkdir()
                local(file).touch(exist_ok=False)
            if not local(self.objects).is_dir():
                raise Fault("INVALID_PROJECT")
            for suffix in ("-journal", "-wal", "-shm"):
                sidecar = local(folder / ("project.sqlite" + suffix))
                if backup_only and sidecar.exists() and sidecar.stat().st_size:
                    raise Fault("RECOVER_WITH_PRIOR_VERSION")
            if not (creating or verified_copy or backup_only):
                # Check compatibility without letting SQLite recover another
                # version's hot journal or make any writable changes to its database.
                with closing(project_connection(file, readonly=True)) as header:
                    schema = header.execute("PRAGMA user_version").fetchone()[0]
                    if schema > VERSION:
                        raise Fault("NEWER_SCHEMA")
                    if 0 < schema < VERSION:
                        raise Fault("UPGRADE_REQUIRED")
            self.db = project_connection(file, readonly=backup_only, memory=verified_copy)
            self.stack.callback(self.db.close)
            version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if backup_only:
                # A legacy source is never opened writable or migrated in place.
                if self.db.execute("PRAGMA application_id").fetchone()[0] != APP_ID:
                    raise Fault("INVALID_PROJECT")
                verify_schema(self.db, version)
                if version == VERSION:
                    raise Fault("CURRENT_SCHEMA")
                self.verify()
                active = self.db.execute(
                    "SELECT 1 FROM runs WHERE status IN ('queued','running')"
                ).fetchone()
                if active:
                    raise Fault("RECOVER_WITH_PRIOR_VERSION")
                return
            if not creating and not verified_copy and 0 < version < VERSION:
                raise Fault("UPGRADE_REQUIRED")
            migrate(self.db, inject, creating=creating)
            if not creating:
                self.verify()
                with transaction(self.db):
                    self.db.execute(
                        "UPDATE dispatches SET status='uncertain' WHERE status='sending'"
                    )
                    self.db.execute(
                        "UPDATE runs SET status='interrupted', stage='interrupted' "
                        "WHERE status IN ('queued','running')"
                    )
        except BaseException:
            self.close()
            raise

    def verify(self):
        integrity(self.db)
        for row in self.db.execute(
            "SELECT c.op,c.result,e.op,e.result FROM commands c "
            "LEFT JOIN events e ON c.key=e.key WHERE c.stage='committed'"
        ):
            if row[0] != row[2] or canonical_hash(decode(row[1])) != row[3]:
                raise Fault("INVALID_JOURNAL")
        for row in self.db.execute("SELECT digest,size FROM objects"):
            verify_object(self.objects, *row)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        self.stack.close()

    def put(self, data: bytes):
        if not self.db.in_transaction:
            raise RuntimeError("A reference must be attached in a transaction")
        key = immutable(self.objects, data, self.inject)
        self.db.execute(
            "INSERT INTO objects VALUES (?,?) ON CONFLICT(digest) DO NOTHING", (key, len(data))
        )
        return key

    def get(self, key):
        row = self.db.execute("SELECT size FROM objects WHERE digest=?", (key,)).fetchone()
        if row is None:
            raise Fault("MISSING_OBJECT")
        return verify_object(self.objects, key, row[0])

    def save(self, value):
        return self.put(canonical_json(value))

    def load(self, key):
        return decode(self.get(key))

    def state(self):
        row = dict(self.db.execute("SELECT * FROM project").fetchone())
        row["project"] = self.slot
        row.pop("singleton")
        row["connection"] = decode(row["connection"])
        return row

    def guard(self, command):
        state = self.state()
        if command.project != self.slot:
            raise Fault("WRONG_PROJECT")
        if command.generation != state["generation"] or command.revision != state["revision"]:
            raise Fault("STALE_STATE")
        return state

    def command_status(self, key):
        row = self.db.execute("SELECT op,stage,result FROM commands WHERE key=?", (key,)).fetchone()
        if not row:
            return {"stage": "unknown"}
        return {"op": row[0], "stage": row[1], "result": decode(row[2]) if row[2] else None}

    def apply(self, command, check, action, *, prepare=None):
        """Only the first commit creates an event. Retries bypass expired grants and CAS."""
        with transaction(self.db):
            if isinstance(command, Mutation) and command.project != self.slot:
                raise Fault("WRONG_PROJECT")
            cached = previous(self.db, command)
            if cached is not None:
                return cached
            if isinstance(command, Mutation):
                self.guard(command)
            check()
            self.db.execute(
                "INSERT INTO commands(key,op,request,stage) VALUES(?,?,?,'prepared') "
                "ON CONFLICT(key) DO NOTHING",
                (command.key, command.op, canonical_hash(command)),
            )
        self.inject("prepared")
        prepared = prepare() if prepare else None
        with transaction(self.db):
            if isinstance(command, Mutation):
                self.guard(command)
            check()
            result = action(prepared) if prepare else action()
            self.commit_result(command.key, command.op, result)
            self.inject("before_commit")
            check()
        self.inject("after_commit")
        return result

    def commit_result(self, key, op, result):
        """Commit once, also for a pair recovered in a new worker session."""
        if not self.db.in_transaction:
            raise RuntimeError("Commit needs a transaction")
        encoded = canonical_json(result)
        if len(encoded) > 512 * 1024:
            raise Fault("RESPONSE_LIMIT")
        changed = self.db.execute(
            "UPDATE commands SET stage='committed', result=? "
            "WHERE key=? AND op=? AND stage='prepared'",
            (encoded.decode(), key, op),
        ).rowcount
        if changed != 1:
            raise Fault("COMMAND_CONFLICT")
        self.db.execute(
            "INSERT INTO events(key,op,actor,at,generation,revision,result) "
            "SELECT ?,?,actor,?,generation,revision,? FROM project",
            (key, op, milliseconds(), canonical_hash(result)),
        )

    def dispatch(self, ident, request, send, *, lock=None, active=ignore):
        """Persist intent outside the network call. Never repeat an uncertain dispatch."""
        key = canonical_hash(request)
        # Only database access needs the workstation lock. The network may
        # block while the window is polling, cancelling or closing.
        guard = lock if lock is not None else nullcontext()
        with guard:
            active()
            with transaction(self.db):
                row = self.db.execute("SELECT * FROM dispatches WHERE id=?", (ident,)).fetchone()
                if row:
                    if row["request"] != key:
                        raise Fault("DISPATCH_CONFLICT")
                    if row["status"] == "complete":
                        return self.load(row["receipt"])
                    raise Fault("DISPATCH_UNCERTAIN")
                self.db.execute("INSERT INTO dispatches VALUES(?,?,'sending',NULL)", (ident, key))
        self.inject("before_dispatch")
        try:
            result = send()
        except Exception:
            with guard:
                active()
                with transaction(self.db):
                    self.db.execute("UPDATE dispatches SET status='uncertain' WHERE id=?", (ident,))
            raise
        self.inject("after_dispatch")
        with guard:
            active()
            with transaction(self.db):
                self.db.execute(
                    "UPDATE dispatches SET status='complete', receipt=? WHERE id=?",
                    (self.save(result), ident),
                )
        return result
