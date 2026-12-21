"""Make the same source inventory visible at import and on worker re-entry."""

import json
from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import Field, model_validator
from starlette.concurrency import run_in_threadpool

from busconfig.api.boundary import Problem, PublicId, read
from busconfig.api.uploads import decode, preflight
from busconfig.domain.contracts import (
    Digest,
    DomainModel,
    KnowledgeSnapshot,
    Nonblank,
    SourceDocument,
)
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.ingest.xlsx_parser import PARSER_VERSION
from busconfig.orders import native
from busconfig.orders.mica import has_reading_id, reading_id
from busconfig.persistence import transactions as tx
from busconfig.persistence.evidence import input_snapshot
from busconfig.persistence.records import Conflict, Missing, Mutation
from busconfig.workflow.stages import inspect_documents, replay_problem, retired_review

router = APIRouter()
_UNBOUND = KnowledgeSnapshot(
    snapshot_id="UNBOUND",
    function_ids=(),
    config_revisions=(),
    attribute_revision_ids=(),
    rule_revision_ids=(),
    composition_template_revision_ids=(),
)
_AUXILIARY = {"submission", "parent-decision"}


class Expected(DomainModel):
    expected_generation: Annotated[int, Field(ge=0, le=2**63 - 2)]
    expected_decision_revision_id: PublicId | None


class Upload(Expected):
    revisions: dict[PublicId, PublicId]
    layout_profiles: dict[PublicId, PublicId] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    replace_all: bool = False
    order_revision: PublicId | None = None
    reason: Nonblank = "Register native documents"
    # Omit absent values so requests saved before this field keep their exact identity.
    replacement_knowledge_snapshot_id: Digest | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def explicit_replacement(self):
        if self.replacement_knowledge_snapshot_id and (
            not self.replace_all or "reason" not in self.model_fields_set
        ):
            raise ValueError("Changing a retired pin requires a full replacement and a reason")
        return self


class Rebind(Expected):
    knowledge_snapshot_id: Digest
    reason: Nonblank


@dataclass(frozen=True)
class CurrentSource:
    label: str | None
    pin: str | None
    receipt_generation: int | None
    current_revision_id: str | None
    pending: Mutation | None


def current_source(c, root):
    """Resolve the same release and generation for the UI and mutation preconditions."""
    order, generation = root.order_id, root.input_generation
    initial = tx.snapshot(c, order, 0).context
    row = c.execute(
        """SELECT * FROM change_event WHERE order_id=%s AND input_generation<=%s
        AND action IN ('UPLOAD','CONTEXT') ORDER BY sequence DESC LIMIT 1""",
        (order, generation),
    ).fetchone()
    change = tx.event(row) if row else None
    inputs = change.request.inputs if change else initial
    receipt = change.generation if change and inputs.get("preview") else None
    pin = inputs.get("knowledge_snapshot_id")
    current = pending = None
    if parent := root.working_revision_id:
        decision = tx.require(
            c.execute(
                """SELECT input_generation,knowledge_snapshot_id FROM decision_revision
                   WHERE id=%s AND order_id=%s""",
                (parent, order),
            )
        )
        prior = decision["input_generation"]
        if prior == generation:
            current = parent
        elif prior + 1 == generation:
            answer = tx.clarification(c, order, generation)
            if (
                answer
                and answer.expected_revision_id == parent
                and answer.expected_generation == prior
            ):
                pending = answer
        # Native decisions can predate web receipts. Never carry a stale decision's
        # release across an intervening upload or a new context.
        if current or pending:
            pin = decision["knowledge_snapshot_id"]
    return CurrentSource(initial.get("label"), pin, receipt, current, pending)


def _documents(history, existing, command, parts):
    by_role = {d.role: d for d in existing}
    if not parts:
        return by_role
    if command.replace_all:
        by_role.clear()
    if len(parts) != len(command.revisions) or set(command.revisions) != {p.role for p in parts}:
        raise ValueError
    if not command.layout_profiles.keys() <= command.revisions.keys():
        raise ValueError("A layout can only be declared for an incoming workbook")
    revisions = {v for k, v in command.revisions.items() if k not in _AUXILIARY}
    if (
        any(
            d.role not in _AUXILIARY and d.business_revision not in revisions
            for d in by_role.values()
        )
        and revisions
        and set(by_role) - set(command.revisions)
    ):
        raise Conflict("REPLACEMENT_REQUIRED")
    incoming = []
    for part in parts:
        if not part.name.lower().endswith(".xlsx"):
            raise ValueError
        revision = command.revisions[part.role]
        byte_hash = part.byte_hash
        layout = command.layout_profiles.get(part.role, f"mica-{part.role}-v1")
        if not native.supported_layout(part.role, layout):
            raise ValueError("Layout does not match the declared workbook role")
        source = SourceDocument(
            document_id=native.native_document_id(
                part.role, revision, byte_hash, PARSER_VERSION, layout
            ),
            role=part.role,
            business_revision=revision,
            byte_hash=byte_hash,
            original_path=part.name,
            layout_profile=layout,
            parser_version=PARSER_VERSION,
        )
        incoming.append(source)
    prior = history.prior_reader_ids(incoming)
    for source in incoming:
        if source.document_id in prior:
            fresh = native.native_document_id(
                source.role,
                source.business_revision,
                source.byte_hash,
                source.parser_version,
                source.layout_profile,
                versioned=True,
            )
            source = source.model_copy(update={"document_id": fresh})
        by_role[source.role] = source
    active = {d.business_revision for k, d in by_role.items() if k not in _AUXILIARY}
    if (command.order_revision or _AUXILIARY.intersection(command.revisions)) and (
        active != {command.order_revision}
    ):
        raise ValueError
    return by_role


def _inventory(documents):
    # Labels alone are not a change of evidence. Compare the entire merged set.
    return {doc.role: doc.model_dump(exclude={"original_path"}) for doc in documents}


def _changed_readings(repo, receipts, incoming):
    """Disambiguate the whole role, including all dependent row and assertion IDs."""
    replacements = {}
    with repo.history() as history:
        for receipt in receipts:
            doc = receipt.document
            if doc.role in incoming and history.changed_reading(receipt):
                alternate = reading_id(doc, receipt.source_blocks)
                replacements[doc.role] = doc.model_copy(update={"document_id": alternate})
    return replacements


def _same_files(previous, current):
    # A generated reading ID must not turn an implicit retry into consent
    # to discard answers. Parser or layout changes are distinct upgrades.
    def files(documents):
        return {d.role: d.model_dump(exclude={"document_id", "original_path"}) for d in documents}

    return files(previous) == files(current) and any(
        has_reading_id(d) for d in (*previous, *current)
    )


def _response(snapshot, affected):
    return {
        "order_id": snapshot.order_id,
        "import_id": f"IN-{snapshot.input_generation}",
        "snapshot_id": snapshot.snapshot_id,
        "input_generation": snapshot.input_generation,
        "decision_revision_id": None,
        "affected_function_ids": affected,
    }


def _prior(history, request, action, fingerprint):
    c = history.connection
    prior = c.execute(
        """SELECT * FROM change_event WHERE order_id=%s AND action=%s
        AND idempotency_key=%s""",
        (request.order_id, action, request.key),
    ).fetchone()
    if not prior:
        return None
    event = tx.event(prior)
    if event.request.inputs.get("fingerprint") != fingerprint:
        raise Conflict("IDEMPOTENCY_CONFLICT")
    return _response(
        history.snapshot(request.order_id, event.generation), event.request.inputs["affected"]
    )


def _store(runner, order, actor, key, command, parts):
    action = "UPLOAD" if parts else "CONTEXT"
    replacement = command.replacement_knowledge_snapshot_id if parts else None
    labels = sorted((p.role, p.name, p.byte_hash) for p in parts)
    fingerprint = canonical_hash((actor, order, command, labels))
    base = Mutation(
        action=action,
        order_id=order,
        actor=actor,
        key=key,
        expected_generation=command.expected_generation,
        expected_revision_id=command.expected_decision_revision_id,
        reason=command.reason,
        inputs={},
    )
    generation = command.expected_generation
    with runner.repo.history() as h:
        if prior := _prior(h, base, action, fingerprint):
            return prior
        root = tx.state(h.connection, order)
        tx.check_expected(base, root)
        existing = h.snapshot(order, generation)
        pin = current_source(h.connection, root).pin
        if replacement:
            # A first upload and a simultaneous workbook upgrade cannot use the
            # normal rebind route. Never reinterpret a retained role implicitly.
            if not pin or not h.recorded_knowledge(pin).problem:
                raise Conflict("CONTEXT_CHANGE_REQUIRED")
            pin = replacement
        elif not parts:
            if pin == command.knowledge_snapshot_id:
                raise Conflict("UNCHANGED_INPUT")
            pin = command.knowledge_snapshot_id
        knowledge = h.knowledge(pin) if pin else _UNBOUND
        affected = tuple(
            sorted(
                set(knowledge.function_ids).union(existing.context.get("catalog_function_ids", ()))
            )
        )
        with preflight():
            documents = _documents(h, existing.documents, command, parts)
    incoming = {p.byte_hash: p.data for p in parts}
    with preflight():
        if not documents:
            raise Conflict("DOCUMENTS_REQUIRED")
        full_upload = {p.role for p in parts} == set(documents)
        review_upgrade = retired_review(existing)
        if review_upgrade and not full_upload:
            raise Conflict("WORKBOOK_READER_CHANGED")
        linked, receipts = inspect_documents(
            runner.store,
            tuple(documents.values()),
            knowledge,
            snapshot=existing,
            incoming=incoming,
            rebind=not parts,
        )
        if parts and not full_upload:
            # Even at the current link version, retained roles may rely on
            # different reviewed aliases. Check the entire old ledger.
            inspect_documents(
                runner.store, existing.documents, knowledge, snapshot=existing, rebind=True
            )
        if parts and (updates := _changed_readings(runner.repo, receipts, command.revisions)):
            documents.update(updates)
            linked, receipts = inspect_documents(
                runner.store,
                tuple(documents.values()),
                knowledge,
                snapshot=existing,
                incoming=incoming,
            )
            with runner.repo.history() as history:
                for receipt in receipts:
                    if receipt.document.role in updates:
                        history.check_alternate(receipt)
        if (
            parts
            and not replacement
            and _inventory(existing.documents) == _inventory(documents.values())
        ):
            # An explicit complete re-import can upgrade the policy for the
            # same bytes. Never erase reviews via relabeling or a partial retry.
            unchanged = existing.context.get("link_policy") == linked.context.link_policy
            if not full_upload or (
                unchanged
                and not review_upgrade
                and (
                    not command.replace_all
                    or not replay_problem(existing, receipts, linked.context)
                )
            ):
                raise Conflict("UNCHANGED_INPUT")
        elif (
            parts
            and _same_files(existing.documents, documents.values())
            and not (full_upload and command.replace_all)
        ):
            raise Conflict("UNCHANGED_INPUT")
        snapshot = input_snapshot(order, generation + 1, linked)
    for data in incoming.values():
        runner.store.put(data)
    preview = dict(
        **_response(snapshot, affected),
        knowledge_snapshot_id=pin,
        documents=snapshot.documents,
        complete=all(p.completeness.complete for p in receipts),
        mapping=[
            {
                "role": p.document.role,
                "document_id": p.document.document_id,
                "completeness": p.completeness,
            }
            for p in receipts
        ],
        selections=[
            {"role": s.document.role, "scope": s.scope, "sheet": s.sheet, "rows": s.rows}
            for s in linked.context.selection_sources
        ],
        issues=linked.issues,
        unresolved_items=linked.unresolved_items,
        requirement_count=len(linked.requirements),
        assertion_count=len(linked.assertions),
    )
    digest = runner.store.put(canonical_json(preview))
    inputs = dict(
        fingerprint=fingerprint,
        knowledge_snapshot_id=pin,
        preview=digest,
        affected=affected,
        snapshot_hash=canonical_hash(snapshot),
    )
    stored = runner.repo.advance(base.model_copy(update={"inputs": inputs}), snapshot)
    return _response(stored, affected)


@router.post("/orders/{order_id}/documents", status_code=201)
async def upload(request: Request, order_id: PublicId):
    command, parts = await decode(request, Upload)
    return await run_in_threadpool(
        _store,
        request.app.state.runner,
        order_id,
        request.state.user.actor,
        request.state.key,
        command,
        parts,
    )


@router.post("/orders/{order_id}/context")
def rebind(request: Request, order_id: PublicId):
    return _store(
        request.app.state.runner,
        order_id,
        request.state.user.actor,
        request.state.key,
        read(request, Rebind),
        (),
    )


@router.get("/orders/{order_id}/imports/{import_id}")
def preview(request: Request, order_id: PublicId, import_id: PublicId):
    return import_view(request.app.state.runner, order_id, import_id)


def import_view(runner, order_id, import_id):
    prefix, _, number = import_id.partition("-")
    if prefix != "IN" or not number.isascii() or not number.isdigit() or len(number) > 18:
        raise Problem(422, "INVALID_REQUEST")
    with runner.repo.db.connect() as c:
        row = tx.require(
            c.execute(
                """SELECT * FROM change_event WHERE order_id=%s
             AND input_generation=%s AND action IN ('UPLOAD','CONTEXT')""",
                (order_id, int(number)),
            )
        )
        receipt = tx.event(row).request.inputs.get("preview")
        if not receipt:
            raise Missing("NOT_FOUND")
    item = json.loads(runner.store.read(receipt))
    if item["order_id"] != order_id or item["import_id"] != import_id:
        raise Conflict("ARTIFACT_MISMATCH")
    return item
