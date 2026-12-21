"""Upload draft material, inspect the inventory and explicitly release the same bytes."""

import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from uuid import uuid4
from zipfile import ZipFile

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from busconfig.api.boundary import Problem, PublicId, read
from busconfig.api.knowledge_issues import review_issue
from busconfig.api.uploads import MAX_FILE, decode, preflight
from busconfig.domain.contracts import ArchiveLimits, Digest, DomainModel, Nonblank
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.ingest.file_guard import read_guarded_archive
from busconfig.knowledge.snapshots import (
    LAYOUT_FILE,
    KnowledgeInputs,
    compile_knowledge,
    installed_knowledge_checks,
    snapshot_bytes,
)
from busconfig.persistence import catalog
from busconfig.persistence import transactions as tx
from busconfig.persistence.records import Conflict
from busconfig.workflow.files import digest

router = APIRouter()
_MANIFEST = "knowledge-inputs.json"


class Release(DomainModel):
    import_id: PublicId
    knowledge_snapshot_id: Digest
    reason: Nonblank


def _compile(files):
    inputs = KnowledgeInputs.model_validate_json(files[_MANIFEST])
    sources = (inputs.library, inputs.attributes, inputs.experience, inputs.compositions)
    expected = {s.original_path: s.byte_hash for s in sources}
    expected[LAYOUT_FILE] = inputs.layout_profile_hash
    if (
        len(expected) != 5
        or set(files) != {_MANIFEST, *expected}
        or any(digest(files[k]) != v for k, v in expected.items())
    ):
        raise ValueError("Knowledge inventory mismatch")
    with TemporaryDirectory() as tmp:
        # KnowledgeInputs admits only distinct direct filenames with pinned suffixes.
        for name, data in files.items():
            with (Path(tmp) / name).open("xb") as out:
                out.write(data)
        for source in (inputs.library, inputs.attributes, inputs.experience):
            path = Path(tmp) / source.original_path
            local = source.model_copy(update={"original_path": str(path)})
            archive = read_guarded_archive(local, ArchiveLimits())
            required = "word/document.xml" if path.suffix == ".docx" else "xl/workbook.xml"
            with ZipFile(BytesIO(archive)) as package:
                if not {"[Content_Types].xml", required} <= set(package.namelist()):
                    raise ValueError("Wrong document type")
        result = compile_knowledge(inputs, directory=Path(tmp))
    snapshot_bytes(result.draft_snapshot)
    return result, sources


def _lookup(c, key, fingerprint):
    prior = c.execute(
        """SELECT receipt,request_hash FROM knowledge_import
                        WHERE idempotency_key=%s""",
        (key,),
    ).fetchone()
    if prior:
        if prior["request_hash"] != fingerprint:
            raise Conflict("IDEMPOTENCY_CONFLICT")
        return json.loads(prior["receipt"])


def _import(runner, actor, key, parts):
    files = {p.name: p.data for p in parts}
    with preflight():
        if (
            len(parts) != 6
            or len({name.casefold() for name in files}) != 6
            or any(p.role != "files" for p in parts)
        ):
            raise ValueError
    hashes = {name: digest(data) for name, data in files.items()}
    fingerprint = canonical_hash((actor, hashes))
    with runner.repo.db.connect() as c:
        if prior := _lookup(c, key, fingerprint):
            return prior
    with preflight():
        compiled, sources = _compile(files)
    draft = compiled.draft_snapshot
    library = draft.contents.library
    library_issues = {i.issue_id for i in library.issues} if library else set()
    try:
        compiled.validated_snapshot()
        eligible = True
    except ValueError:
        eligible = False
    for data in files.values():
        runner.store.put(data)
    identity = "KI-" + uuid4().hex
    receipt = dict(
        import_id=identity,
        actor=actor,
        snapshot_id=draft.snapshot_id,
        documents=sources,
        inventory=hashes,
        functions=draft.function_ids,
        configurations=[
            dict(function_id=c.function_id, config_revision_id=c.config_revision_id)
            for c in draft.config_revisions
        ],
        issues=[review_issue(i, draft.contents.inputs, library_issues) for i in compiled.issues],
        releasable=eligible,
    )
    with tx.transaction(runner.repo.db) as c:
        inserted = c.execute(
            """INSERT INTO knowledge_import
           (id,idempotency_key,actor,request_hash,snapshot_id,receipt,receipt_hash)
           VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(idempotency_key) DO NOTHING""",
            (
                identity,
                key,
                actor,
                fingerprint,
                draft.snapshot_id,
                canonical_json(receipt),
                canonical_hash(receipt),
            ),
        )
        if not inserted.rowcount:
            return _lookup(c, key, fingerprint)
    return json.loads(canonical_json(receipt))


@router.post("/knowledge/imports", status_code=201)
async def import_knowledge(request: Request):
    _, parts = await decode(request)
    return await run_in_threadpool(
        _import, request.app.state.runner, request.state.user.actor, request.state.key, parts
    )


def get_import(db, identity):
    with db.connect() as c:
        row = tx.require(c.execute("SELECT receipt FROM knowledge_import WHERE id=%s", (identity,)))
    return json.loads(row["receipt"])


@router.get("/knowledge/imports/{import_id}")
def detail(request: Request, import_id: PublicId):
    return get_import(request.app.state.runner.repo.db, import_id)


@router.get("/knowledge/imports")
def imports(request: Request):
    return imports_view(request.app.state.runner.repo.db)


def imports_view(db):
    with db.connect() as c:
        rows = c.execute("""SELECT i.id AS import_id,i.actor,i.snapshot_id,i.created_at,
            (document(i.receipt)->>'releasable')::boolean AS releasable,
            CASE WHEN i.id=r.import_id THEN r.reviewer END AS reviewer,
            r.import_id AS released_import_id
            FROM knowledge_import i LEFT JOIN knowledge_release r USING(snapshot_id)
            ORDER BY i.created_at DESC,i.id LIMIT 50""").fetchall()
    return {"imports": rows}


def reviewed_bytes(runner, recorded):
    if not recorded["releasable"]:
        raise Conflict("KNOWLEDGE_PUBLICATION_BLOCKED")
    files = {k: runner.store.read(v, limit=MAX_FILE) for k, v in recorded["inventory"].items()}
    try:
        with preflight():
            compiled, _ = _compile(files)
            snapshot = compiled.validated_snapshot()
    except Problem as exc:
        # A previous import remains a valid receipt even if today's rules
        # reject these same bytes for a new publication.
        if exc.code != "INVALID_DOCUMENT":
            raise
        raise Conflict("KNOWLEDGE_CONTENT_CONFLICT") from None
    if snapshot.snapshot_id != recorded["snapshot_id"]:
        raise Conflict("KNOWLEDGE_CONTENT_CONFLICT")
    return snapshot


@router.get("/knowledge/imports/{import_id}/contents")
def contents(request: Request, import_id: PublicId):
    runner = request.app.state.runner
    draft = get_import(runner.repo.db, import_id)
    return reviewed_bytes(runner, draft).model_dump(mode="json")


def _receipt(c, key, fingerprint):
    row = c.execute(
        """SELECT import_id,snapshot_id,reviewer,reason,created_at,request_hash
           FROM knowledge_release WHERE idempotency_key=%s""",
        (key,),
    ).fetchone()
    if row and row.pop("request_hash") != fingerprint:
        raise Conflict("IDEMPOTENCY_CONFLICT")
    return row


@router.post("/knowledge/releases", status_code=201)
def release(request: Request):
    command = read(request, Release)
    runner = request.app.state.runner
    actor = request.state.user.actor
    key = request.state.key
    fingerprint = canonical_hash((actor, command))
    with runner.repo.db.connect() as c:
        if prior := _receipt(c, key, fingerprint):
            return prior
    recorded = get_import(runner.repo.db, command.import_id)
    if recorded["snapshot_id"] != command.knowledge_snapshot_id or not recorded["releasable"]:
        raise Conflict("KNOWLEDGE_PUBLICATION_BLOCKED")
    snapshot = reviewed_bytes(runner, recorded)
    with tx.transaction(runner.repo.db) as c:
        c.execute("SELECT pg_advisory_xact_lock(7362503,hashtext(current_schema()))")
        if prior := _receipt(c, key, fingerprint):
            return prior
        if c.execute(
            "SELECT 1 FROM knowledge_release WHERE snapshot_id=%s", (snapshot.snapshot_id,)
        ).fetchone():
            raise Conflict("KNOWLEDGE_ALREADY_RELEASED")
        catalog.install_on(c, snapshot)
        c.execute(
            """INSERT INTO knowledge_release
           (snapshot_id,import_id,reviewer,reason,request_hash,idempotency_key)
           VALUES(%s,%s,%s,%s,%s,%s)""",
            (snapshot.snapshot_id, command.import_id, actor, command.reason, fingerprint, key),
        )
        return _receipt(c, key, fingerprint)


@router.get("/knowledge/releases")
def releases(request: Request):
    return request.app.state.release_list()


class ReleaseList:
    """Reuse display status for one page of identical installations in this app only."""

    def __init__(self, repo):
        self._repo = repo
        self._checks = None
        self._last: dict[tuple[str, str], str | None] = {}
        self._lock = Lock()

    def __call__(self):
        # One cold check at a time. Take the database snapshot after waiting.
        with self._lock:
            checks = installed_knowledge_checks()
            previous = self._last if self._checks == checks else {}
            current = {}
            with self._repo.history() as history:
                # Digest the stored bytes and read any misses in the same
                # repeatable-read transaction. Never retain a parsed catalog.
                items = history.connection.execute("""
                    SELECT k.id AS snapshot_id,content_hash(k.body) AS body_hash,
                           r.reviewer,r.import_id,r.created_at,r.reason
                      FROM knowledge_snapshot k LEFT JOIN knowledge_release r ON r.snapshot_id=k.id
                     ORDER BY r.created_at DESC NULLS LAST,k.id LIMIT 50
                """).fetchall()
                for item in items:
                    pin = item["snapshot_id"]
                    key = (pin, item.pop("body_hash"))
                    if key in previous:
                        problem = previous[key]
                    else:
                        try:
                            problem = history.recorded_knowledge(pin).problem
                        except ValueError:
                            # This read validates stored bytes, with no request body to correct.
                            raise Conflict("KNOWLEDGE_CONTENT_CONFLICT") from None
                    item["knowledge_problem"] = current[key] = problem
            if checks != installed_knowledge_checks():
                raise Conflict("KNOWLEDGE_CONTENT_CONFLICT")
            self._checks = checks
            self._last = current
        return {"releases": items}
