-- The private object store retains the bytes. The receipt fixes their
-- complete inventory and compiler result, including blocked imports.
CREATE TABLE knowledge_import (
    id text PRIMARY KEY,
    idempotency_key text NOT NULL UNIQUE,
    actor text NOT NULL,
    request_hash text NOT NULL,
    snapshot_id text NOT NULL,
    receipt bytea NOT NULL,
    receipt_hash text NOT NULL CHECK (content_hash(receipt)=receipt_hash),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE(id,snapshot_id),
    CHECK (convert_from(receipt,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS),
    CHECK ((document(receipt) @> jsonb_build_object(
        'import_id',id,'snapshot_id',snapshot_id,'actor',actor)) IS TRUE)
);

CREATE TABLE knowledge_release (
    snapshot_id text PRIMARY KEY REFERENCES knowledge_snapshot(id),
    import_id text NOT NULL,
    reviewer text NOT NULL,
    reason text NOT NULL,
    request_hash text NOT NULL,
    idempotency_key text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY(import_id,snapshot_id) REFERENCES knowledge_import(id,snapshot_id)
);
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON knowledge_import
    FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER keep_history BEFORE TRUNCATE ON knowledge_import
    FOR EACH STATEMENT EXECUTE FUNCTION immutable_record();
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON knowledge_release
    FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER keep_history BEFORE TRUNCATE ON knowledge_release
    FOR EACH STATEMENT EXECUTE FUNCTION immutable_record();
