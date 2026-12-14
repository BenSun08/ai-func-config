"""Read immutable review history on one read-only PostgreSQL snapshot."""

from dataclasses import dataclass

import psycopg

from busconfig.domain.serialization import canonical_hash
from busconfig.persistence import catalog
from busconfig.persistence import transactions as tx
from busconfig.persistence.evidence import RevisionEvidence
from busconfig.persistence.records import Conflict


@dataclass(frozen=True)
class History:
    connection: psycopg.Connection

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
        return proof
