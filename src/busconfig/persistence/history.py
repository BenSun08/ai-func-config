"""Read immutable review history on one read-only PostgreSQL snapshot."""

from collections import OrderedDict
from dataclasses import dataclass, field
from threading import Lock

import psycopg

from busconfig.domain.serialization import canonical_hash, canonical_json
from busconfig.persistence import catalog
from busconfig.persistence import transactions as tx
from busconfig.persistence.evidence import RevisionEvidence
from busconfig.persistence.records import Conflict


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
