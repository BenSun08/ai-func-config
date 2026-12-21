"""Read immutable review history on one read-only PostgreSQL snapshot."""

from collections import OrderedDict
from dataclasses import dataclass, field
from threading import Lock

import psycopg

from busconfig.domain.order_sources import projected_assertion_ids
from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.persistence import catalog
from busconfig.persistence import transactions as tx
from busconfig.persistence.evidence import RevisionEvidence
from busconfig.persistence.records import Conflict


def _display_change(earlier, current):
    """Permit changed text visibility or the loss of a visible header or preamble."""
    if not {earlier.effective_status, current.effective_status} <= {"CURRENT", "UNRESOLVED"}:
        return False

    def stable(block):
        data = block.model_dump(exclude={"effective_status"})
        for key in (
            "statement_scope",
            "format_review",
            "blank_inapplicable_if_false",
            "row_hidden",
            "column_hidden",
            "scope_hidden",
        ):
            data["formatting"].pop(key, None)
        return canonical_json(data)

    # An obscured header can remove a scope. It cannot change one
    # recorded scope or controlling field into a different one.
    for key in ("statement_scope", "blank_inapplicable_if_false"):
        before, after = earlier.formatting.get(key), current.formatting.get(key)
        if before is not None and after is not None and before != after:
            return False
    return stable(earlier) == stable(current)


def _restored_cache_type(earlier, current):
    """v19 and earlier lost the type when clearing an inserted hyperlink target."""
    before = earlier.formatting
    kind = current.formatting.get("cached_data_type")
    if (
        earlier.locator.kind != "xlsx"
        or earlier.effective_status != "UNRESOLVED"
        or not before.get("formula_cell")
        # Even an empty link resets the editable cell on earlier readers.
        or "hyperlink" not in before
        or "cached_value" not in before
        or before["cached_value"] is not None
        or before.get("cached_data_type") != "n"
        or kind not in ("b", "str", "d", "e", "inlineStr")
        or (kind == "inlineStr" and before["formula_cell"] in earlier.locator.cells)
    ):
        return False
    expected = earlier.model_dump()
    expected["formatting"]["cached_data_type"] = kind
    return canonical_json(current) == canonical_json(expected)


def _receipt_conflicts(connection, receipt):
    """Compare bounded groups with the same SQL function used at registration."""
    width = 1024
    blocks, claims = receipt.source_blocks, receipt.assertions
    conflicts = set()
    for start in range(0, max(len(blocks), len(claims)), width):
        part = blocks[start : start + width]
        assertions = claims[start : start + width]
        identifiers = [b.block_id for b in part] + [a.assertion_id for a in assertions]
        if not connection.execute(
            """SELECT 1 FROM identity_binding
                 WHERE namespace='source' AND identifier=ANY(%s) LIMIT 1""",
            (identifiers,),
        ).fetchone():
            continue
        data = canonical_json({"order": {"source_blocks": part, "assertions": assertions}})
        rows = connection.execute(
            """SELECT b.name FROM bindings('decision_evidence', %s) b
                 JOIN identity_binding i ON (i.namespace, i.identifier)=(b.space,b.name)
                WHERE b.digest<>i.fingerprint""",
            (data,),
        ).fetchall()
        conflicts.update(row["name"] for row in rows)
    return conflicts


def _cache_claims(assertions, restored, *, projected=frozenset()):
    # Bind the complete native inventory, including references that no longer
    # have a colliding ID. A later text projection is not part of the receipt.
    return sorted(
        canonical_json(a)
        for a in assertions
        if a.assertion_id not in projected and not restored.isdisjoint(a.source_block_ids)
    )


def _changed_evidence(prior, receipt, conflicts, *, projected=frozenset()):
    source = receipt.document.document_id
    old = {b.block_id: b for b in prior.source_blocks if b.document_id == source}
    blocks = {b.block_id: b for b in receipt.source_blocks}
    changed = conflicts.intersection(old)
    if not changed or old.keys() != blocks.keys():
        return False
    # A cache type correction does not authorize any change to an assertion.
    display = {ref for ref in changed if _display_change(old[ref], blocks[ref])}
    restored = changed - display
    if any(not _restored_cache_type(old[ref], blocks[ref]) for ref in restored):
        return False
    if restored and _cache_claims(prior.assertions, restored, projected=projected) != _cache_claims(
        receipt.assertions, restored
    ):
        return False

    # A blank controlled by a false cell can gain or lose that secondary
    # reference. A different row's conflicting assertion stays a conflict.
    registered = {a.assertion_id: a for a in prior.assertions if a.source_block_ids[0] in old}
    fresh = {a.assertion_id: a for a in receipt.assertions}
    for ref in conflicts - changed:
        if ref not in registered or ref not in fresh:
            return False
        before, after = registered[ref], fresh[ref]
        variable = {"value", "value_state", "source_block_ids"}
        if (
            display.isdisjoint((*before.source_block_ids, *after.source_block_ids))
            or before.source_block_ids[0] != after.source_block_ids[0]
            or before.model_dump(exclude=variable) != after.model_dump(exclude=variable)
            or (
                before.value is not None
                and after.value is not None
                and canonical_json(before.value) != canonical_json(after.value)
            )
        ):
            return False
    return True


class ReviewDigests:
    """Retain only hashes of validated evidence and its review state."""

    def __init__(self):
        self._lock = Lock()
        self._entries: OrderedDict[str, str] = OrderedDict()

    def remember(self, proof_hash, review_hash):
        with self._lock:
            self._entries[proof_hash] = review_hash
            self._entries.move_to_end(proof_hash)
            if len(self._entries) > 128:
                self._entries.popitem(last=False)

    def lookup(self, proof_hash):
        with self._lock:
            digest = self._entries.get(proof_hash)
            if digest is not None:
                self._entries.move_to_end(proof_hash)
            return digest


@dataclass(frozen=True)
class History:
    connection: psycopg.Connection
    reviews: ReviewDigests = field(default_factory=ReviewDigests, repr=False, compare=False)

    def events(self, order_id):
        rows = self.connection.execute(
            "SELECT * FROM change_event WHERE order_id=%s ORDER BY sequence",
            (order_id,),
        ).fetchall()
        return tuple(tx.event(row) for row in rows)

    def revision(self, revision_id):
        return tx.revision(self.connection, revision_id)

    def snapshot(self, order_id, generation):
        return tx.snapshot(self.connection, order_id, generation)

    def prior_reader_ids(self, documents):
        """Disambiguate pre-versioning IDs only for proven reader upgrades.

        The indexed registry rules out normal uploads first. Only a conflicting
        identity needs a historical document witness. All registration and
        concurrency checks remain active in the writer.
        """
        rows = self.connection.execute(
            """SELECT b.name FROM bindings('order_snapshot', %s) b
                 JOIN identity_binding i ON (i.namespace, i.identifier)=(b.space,b.name)
                WHERE b.space='source' AND b.digest<>i.fingerprint""",
            (canonical_json({"documents": documents}),),
        ).fetchall()
        conflicts = {r["name"] for r in rows}
        for source in documents:
            if source.document_id not in conflicts:
                continue
            stable = source.model_dump(
                exclude={"parser_version", "layout_profile", "original_path"}
            )
            found = self.connection.execute(
                """SELECT 1 FROM order_snapshot s,
                       jsonb_array_elements(convert_from(s.body,'UTF8')::jsonb->'documents') d
                     WHERE d->>'document_id'=%s
                       AND d - ARRAY['parser_version','layout_profile','original_path'] = %s::jsonb
                       AND (d->>'parser_version', d->>'layout_profile') <> (%s,%s)
                     LIMIT 1""",
                (
                    source.document_id,
                    canonical_json(stable).decode(),
                    source.parser_version,
                    source.layout_profile,
                ),
            ).fetchone()
            if not found:
                raise Conflict("IDENTITY_CONFLICT")
        return conflicts

    def check_alternate(self, receipt):
        """A replacement reading cannot justify a second identity change."""
        if _receipt_conflicts(self.connection, receipt):
            raise Conflict("IDENTITY_CONFLICT")

    def changed_reading(self, receipt):
        """Use an alternate ID only for a proven change to the same native evidence."""
        conflicts = _receipt_conflicts(self.connection, receipt)
        if not conflicts:
            return False
        # Only a collision needs the historical record. A fingerprint by itself
        # cannot establish an allowed change to the same native reading.
        source = receipt.document
        stable = source.model_dump(exclude={"original_path"})
        row = self.connection.execute(
            """SELECT e.decision_revision_id FROM order_snapshot s
                 JOIN decision_revision r USING (order_id,input_generation)
                 JOIN decision_evidence e ON e.decision_revision_id = r.id
                WHERE document(s.body)->'documents' @> %s::jsonb LIMIT 1""",
            (canonical_json([stable]).decode(),),
        ).fetchone()
        if not row:
            raise Conflict("IDENTITY_CONFLICT")
        prior = self.evidence(row["decision_revision_id"]).order
        if not any(
            d.model_dump(exclude={"original_path"}) == stable for d in prior.source_documents
        ) or not _changed_evidence(
            prior, receipt, conflicts, projected=projected_assertion_ids(prior)
        ):
            raise Conflict("IDENTITY_CONFLICT")
        return True

    def recorded_knowledge(self, snapshot_id):
        return catalog.read_recorded(self.connection, snapshot_id)

    def knowledge(self, snapshot_id):
        return catalog.read_snapshot(self.connection, snapshot_id)

    def evidence(self, revision_id):
        row = tx.require(
            self.connection.execute(
                "SELECT body,body_hash FROM decision_evidence WHERE decision_revision_id=%s",
                (revision_id,),
            )
        )
        proof = RevisionEvidence.model_validate_json(row["body"])
        if canonical_hash(proof) != row["body_hash"]:
            raise Conflict("EVIDENCE_MISMATCH")
        if proof.order.context is not None:
            self.reviews.remember(row["body_hash"], canonical_hash(proof.order.context.review))
        return proof

    def parent_review_hashes(self, parents):
        """Verify the exact bytes again even when the parsed state is known."""
        if not parents:
            return {}
        rows = self.connection.execute(
            """SELECT decision_revision_id,body_hash,content_hash(body) AS digest
                 FROM decision_evidence WHERE decision_revision_id=ANY(%s)""",
            (sorted(parents),),
        ).fetchall()
        result = {}
        for row in rows:
            if row["body_hash"] != row["digest"]:
                raise Conflict("EVIDENCE_MISMATCH")
            revision_id = row["decision_revision_id"]
            known = self.reviews.lookup(row["digest"])
            if known is None:
                proof = self.evidence(revision_id)
                if proof.order.context is None:
                    raise Conflict("UNVERIFIED_REVIEW")
                known = canonical_hash(proof.order.context.review)
            result[revision_id] = known
        if result.keys() != parents:
            raise Conflict("UNVERIFIED_REVIEW")
        return result
