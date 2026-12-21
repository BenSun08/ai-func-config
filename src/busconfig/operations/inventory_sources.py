"""Trace explicit native object references without reading paths from documents."""

import json
from collections.abc import Mapping
from pathlib import Path

from pydantic import ValidationError

from busconfig.domain.contracts import OrderContext, OrderSnapshot, SourceDocument
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.knowledge.snapshots import LAYOUT_FILE, MANIFEST_FILE, KnowledgeInputs
from busconfig.workflow.files import MAX_OBJECT, BlobStore


def require(condition):
    if not condition:
        raise ValueError("INVENTORY_MISMATCH")


class Objects(BlobStore):
    """Use BlobStore's bounded, no-follow reader without initializing a new store."""

    def __init__(self, root: Path):
        self.root = root.absolute()
        self.directory = self.root / "objects"
        self._check_directory()
        self.references = set()

    def read(self, identity, *, limit=MAX_OBJECT):
        data = super().read(identity, limit=limit)
        self.references.add(identity)
        return data

    def check(self, identity):
        if identity not in self.references:
            self.read(identity)


def _documents(sources):
    return [
        doc.model_dump(
            mode="json",
            include={"document_id", "role", "business_revision", "parser_version", "byte_hash"},
        )
        for doc in sources
    ]


def _sources(inputs):
    return (inputs.library, inputs.attributes, inputs.experience, inputs.compositions)


def _imports(c, objects):
    result = {}
    for row in c.execute("SELECT * FROM knowledge_import ORDER BY id"):
        item = json.loads(row["receipt"])
        hashes = item["inventory"]
        require(
            canonical_hash(item) == row["receipt_hash"]
            and item["import_id"] == row["id"]
            and item["actor"] == row["actor"]
            and item["snapshot_id"] == row["snapshot_id"]
            and type(item["releasable"]) is bool
            and canonical_hash((row["actor"], hashes)) == row["request_hash"]
        )
        # Blocked drafts have the same six-file contract as successful imports.
        declared = KnowledgeInputs.model_validate_json(objects.read(hashes[MANIFEST_FILE]))
        sources = _sources(declared)
        expected = {s.original_path: s.byte_hash for s in sources}
        expected[LAYOUT_FILE] = declared.layout_profile_hash
        require(
            len(hashes) == 6
            and hashes == {**expected, MANIFEST_FILE: hashes[MANIFEST_FILE]}
            and canonical_json(item["documents"]) == canonical_json(sources)
        )
        for digest in expected.values():
            objects.check(digest)
        result[row["id"]] = {
            "snapshot_id": row["snapshot_id"],
            "receipt_hash": row["receipt_hash"],
            "releasable": item["releasable"],
            "inputs_hash": canonical_hash(declared),
            "membership_hash": canonical_hash((item["functions"], item["configurations"])),
            "objects": sorted(hashes.values()),
        }
    return result


def knowledge(history, objects):
    c = history.connection
    imports = _imports(c, objects)
    snapshots = {}
    for row in c.execute(
        """SELECT k.id, content_hash(k.body) AS snapshot_hash, r.import_id, r.request_hash,
                  r.reviewer, r.reason
             FROM knowledge_snapshot k LEFT JOIN knowledge_release r ON r.snapshot_id=k.id
             ORDER BY k.id"""
    ):
        identity = row["id"]
        release = history.recorded_knowledge(identity).snapshot
        require(identity == release.snapshot_id and canonical_hash(release) == row["snapshot_hash"])
        inputs = release.contents.inputs
        if row["import_id"] is not None:
            receipt = imports[row["import_id"]]
            request = {
                "import_id": row["import_id"],
                "knowledge_snapshot_id": identity,
                "reason": row["reason"],
            }
            members = [
                {"function_id": d.function_id, "config_revision_id": d.config_revision_id}
                for d in release.config_revisions
            ]
            require(
                receipt["releasable"]
                and receipt["snapshot_id"] == identity
                and receipt["inputs_hash"] == canonical_hash(inputs)
                and receipt["membership_hash"] == canonical_hash((release.function_ids, members))
                and canonical_hash((row["reviewer"], request)) == row["request_hash"]
            )
        # An operator installation commits a verified compiled snapshot only.
        # Its input identities do not imply any uploads in this store.
        snapshots[identity] = {
            "snapshot_hash": row["snapshot_hash"],
            "compiler_version": release.contents.compiler_version,
            "import_id": row["import_id"],
            "release_hash": row["request_hash"],
            "documents": _documents(_sources(inputs)),
        }
    return snapshots, imports


def _context(item):
    data = dict(item.context)
    data.pop("linked_order_v1", None)
    context = OrderContext.model_validate_json(canonical_json(data))
    require(context.order_snapshot_id == item.snapshot_id)
    return context


_DOCUMENT_KEYS = {k for k, field in SourceDocument.model_fields.items() if field.is_required()}


def _legacy_baselines(item, objects):
    # As in migration 003, pre-ledger metadata is opaque apart from
    # identifiable baseline snapshots. A field name alone is not a source.
    context = item.context
    candidates = context.get("baselines")
    # Migration 003 compares the text projection of the stored JSON (->>).
    # JSON null has no projection. Preserve the typed value in the snapshot.
    header = context.get("order_snapshot_id")
    if header is not None and not isinstance(header, str):
        header = canonical_json(header).decode("utf-8")
    if (
        header != item.snapshot_id
        or not isinstance(context.get("catalog_function_ids"), tuple)
        or not isinstance(candidates, tuple)
    ):
        return
    for value in candidates:
        if (
            isinstance(value, Mapping)
            and {"snapshot_id", "order_id", "input_generation", "context"} <= value.keys()
            and isinstance(value.get("documents"), tuple)
        ):
            try:
                baseline = OrderSnapshot.model_validate_json(canonical_json(value))
            except ValidationError:
                # Keep arbitrary metadata opaque. Even in a mixed list we must
                # check each full source identity registered by migration 003.
                for doc in value["documents"]:
                    if (
                        isinstance(doc, Mapping)
                        and isinstance(doc.get("document_id"), str)
                        and _DOCUMENT_KEYS <= doc.keys()
                    ):
                        fields = {k: v for k, v in doc.items() if k in SourceDocument.model_fields}
                        source = SourceDocument.model_validate_json(canonical_json(fields))
                        objects.check(source.byte_hash)
            else:
                yield baseline


def sources(item, objects):
    for document in item.documents:
        objects.check(document.byte_hash)
    if "linked_order_v1" in item.context:
        context = _context(item)
        documents = {d.document_id: d for d in item.documents}
        for choice in context.selection_sources:
            require(choice.document == documents[choice.document.document_id])
        baselines = context.baselines
    else:
        baselines = _legacy_baselines(item, objects)
    return {
        "input_generation": item.input_generation,
        "snapshot_id": item.snapshot_id,
        "snapshot_hash": canonical_hash(item),
        "documents": _documents(item.documents),
        "baselines": [sources(b, objects) for b in baselines],
    }


def preview(item, inputs, objects):
    if "preview" not in inputs:
        # A native upload may predate web intake. Never discover a preview by scanning.
        require("fingerprint" not in inputs)
        return None
    data = objects.read(inputs["preview"])
    receipt = json.loads(data)
    expected = {
        "order_id": item.order_id,
        "import_id": f"IN-{item.input_generation}",
        "input_generation": item.input_generation,
        "snapshot_id": item.snapshot_id,
        "documents": item.documents,
        "knowledge_snapshot_id": inputs["knowledge_snapshot_id"],
        "affected_function_ids": inputs["affected"],
        "decision_revision_id": None,
    }
    require(
        canonical_json(receipt) == data
        and canonical_json({k: receipt[k] for k in expected}) == canonical_json(expected)
        and inputs["snapshot_hash"] == canonical_hash(item)
    )
    context = _context(item)
    selections = [
        {"role": s.document.role, "scope": s.scope, "sheet": s.sheet, "rows": s.rows}
        for s in context.selection_sources
    ]
    auxiliary = {s.document.document_id for s in context.selection_sources}
    mapped = [(row["document_id"], row["role"]) for row in receipt["mapping"]]
    require(
        sorted(mapped)
        == sorted((d.document_id, d.role) for d in item.documents if d.document_id not in auxiliary)
        and canonical_json(receipt["selections"]) == canonical_json(selections)
    )
    return inputs["preview"]
