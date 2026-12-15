"""Read immutable review history on one read-only PostgreSQL snapshot."""

from dataclasses import dataclass

import psycopg

from busconfig.domain.serialization import canonical_hash, canonical_json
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
        return proof
