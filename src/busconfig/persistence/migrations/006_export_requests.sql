-- The request fixes the user-visible label and contents, independently of worker state.
ALTER TABLE approval ADD UNIQUE(decision_revision_id,payload_hash,validation_hash);
CREATE TABLE export_request (
    id text PRIMARY KEY,
    order_id text NOT NULL,
    decision_revision_id text NOT NULL,
    input_generation bigint NOT NULL,
    knowledge_snapshot_id text NOT NULL,
    payload_hash text NOT NULL,
    validation_hash text NOT NULL,
    kind text NOT NULL CHECK (kind IN ('DRAFT','APPROVED')),
    scope text NOT NULL CHECK (scope IN ('CURRENT','HISTORICAL')),
    approval_id text,
    actor text NOT NULL,
    idempotency_key text NOT NULL,
    request_hash text NOT NULL,
    version text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (order_id,idempotency_key),
    FOREIGN KEY (decision_revision_id,order_id,input_generation,knowledge_snapshot_id)
        REFERENCES decision_revision(id,order_id,input_generation,knowledge_snapshot_id),
    FOREIGN KEY (decision_revision_id,payload_hash,validation_hash)
        REFERENCES validation_report(decision_revision_id,payload_hash,report_hash),
    CHECK ((kind='APPROVED')=(approval_id IS NOT NULL)),
    CHECK (approval_id=decision_revision_id),
    FOREIGN KEY (approval_id,payload_hash,validation_hash)
        REFERENCES approval(decision_revision_id,payload_hash,validation_hash)
);
CREATE INDEX export_history ON export_request(order_id,created_at DESC);
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON export_request
    FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER keep_history BEFORE TRUNCATE ON export_request
    FOR EACH STATEMENT EXECUTE FUNCTION immutable_record();

CREATE TABLE export_job (
    id text PRIMARY KEY REFERENCES export_request(id),
    status text NOT NULL DEFAULT 'QUEUED'
        CHECK (status IN ('QUEUED','RUNNING','READY','FAILED')),
    attempt integer NOT NULL DEFAULT 0 CHECK (attempt>=0),
    lease_token uuid,
    lease_until timestamptz,
    error_code text,
    file_hash text,
    manifest bytea,
    manifest_hash text,
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK ((status='RUNNING')=(lease_token IS NOT NULL)),
    CHECK ((lease_token IS NULL)=(lease_until IS NULL)),
    CHECK ((status='FAILED')=(error_code IS NOT NULL)),
    CHECK ((status='READY')=(file_hash IS NOT NULL)),
    CHECK ((status='READY')=(manifest IS NOT NULL)),
    CHECK ((status='READY')=(manifest_hash IS NOT NULL)),
    CHECK (manifest IS NULL OR (content_hash(manifest)=manifest_hash AND
        convert_from(manifest,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS))
);
CREATE INDEX export_queue ON export_job(changed_at,id)
    WHERE status IN ('QUEUED','RUNNING');
CREATE TRIGGER finished_job BEFORE UPDATE ON export_job
    FOR EACH ROW WHEN (OLD.status IN ('READY','FAILED')) EXECUTE FUNCTION immutable_record();
CREATE TRIGGER retain_job BEFORE DELETE ON export_job
    FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER keep_history BEFORE TRUNCATE ON export_job
    FOR EACH STATEMENT EXECUTE FUNCTION immutable_record();
