-- A run owns at most one active lease. Stage output is a content digest
-- and only the token holder can attach it. Inputs never come from a caller path.
ALTER TABLE decision_revision ADD UNIQUE (id,order_id,input_generation,knowledge_snapshot_id);
CREATE TABLE workflow_run (
    id text PRIMARY KEY,
    order_id text NOT NULL,
    input_generation bigint NOT NULL,
    knowledge_snapshot_id text NOT NULL REFERENCES knowledge_snapshot(id),
    idempotency_key text NOT NULL,
    request bytea NOT NULL,
    request_hash text NOT NULL CHECK (request_hash=content_hash(request)),
    version text NOT NULL,
    status text NOT NULL DEFAULT 'QUEUED'
        CHECK (status IN ('QUEUED','RUNNING','SUCCEEDED','WAITING_REVIEW','FAILED','CANCELLED')),
    stage text NOT NULL DEFAULT 'INGEST'
        CHECK (stage IN ('INGEST','ASSESS','PLAN','VALIDATE')),
    attempt integer NOT NULL DEFAULT 0 CHECK (attempt>=0),
    lease_token uuid,
    lease_until timestamptz,
    last_output text,
    result_revision_id text,
    error_code text,
    unresolved_count integer NOT NULL DEFAULT 0,
    search_limits integer NOT NULL DEFAULT 0,
    model_pin text,
    model_error_code text,
    model_failures integer NOT NULL DEFAULT 0,
    CHECK ((model_failures=0)=(model_error_code IS NULL)),
    stale_responses integer NOT NULL DEFAULT 0,
    snapshot_hash text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (order_id,idempotency_key),
    FOREIGN KEY (order_id,input_generation) REFERENCES order_snapshot(order_id,input_generation),
    FOREIGN KEY (result_revision_id,order_id,input_generation,knowledge_snapshot_id)
        REFERENCES decision_revision(id,order_id,input_generation,knowledge_snapshot_id),
    CHECK (LEAST(unresolved_count,search_limits,model_failures,stale_responses)>=0),
    CHECK (result_revision_id IS NULL OR (stage='VALIDATE' AND last_output IS NOT NULL)),
    CHECK ((status='RUNNING') = (lease_token IS NOT NULL)),
    CHECK ((lease_token IS NULL) = (lease_until IS NULL)),
    CHECK ((status IN ('SUCCEEDED','WAITING_REVIEW')) = (result_revision_id IS NOT NULL)),
    CHECK ((status='FAILED') = (error_code IS NOT NULL)),
    CHECK (convert_from(request,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS),
    CHECK ((document(request) @> jsonb_build_object(
        'order_id',order_id,'expected_generation',input_generation,
        'knowledge_snapshot_id',knowledge_snapshot_id,'key',idempotency_key)) IS TRUE)
);
CREATE INDEX workflow_queue ON workflow_run(changed_at,id)
    WHERE status IN ('QUEUED','RUNNING');

CREATE TABLE workflow_attempt (
    token uuid PRIMARY KEY,
    attempt_id uuid NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    run_id text NOT NULL REFERENCES workflow_run,
    stage text NOT NULL CHECK (stage IN ('INGEST','ASSESS','PLAN','VALIDATE')),
    number integer NOT NULL CHECK (number>0),
    input_hash text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    lease_until timestamptz NOT NULL,
    outcome text NOT NULL DEFAULT 'RUNNING'
        CHECK (outcome IN ('RUNNING','SUCCEEDED','EXPIRED','FAILED','CANCELLED')),
    finished_at timestamptz,
    output_hash text,
    error_code text,
    UNIQUE (run_id,stage,number),
    UNIQUE (run_id,output_hash),
    UNIQUE (run_id,stage,number,token),
    CHECK ((outcome='RUNNING')=(finished_at IS NULL)),
    CHECK ((outcome='SUCCEEDED')=(output_hash IS NOT NULL)),
    CHECK ((outcome='FAILED')=(error_code IS NOT NULL))
);
CREATE UNIQUE INDEX one_active_attempt ON workflow_attempt(run_id) WHERE outcome='RUNNING';
CREATE UNIQUE INDEX one_stage_result ON workflow_attempt(run_id,stage) WHERE outcome='SUCCEEDED';

CREATE TABLE workflow_cancel (
    run_id text PRIMARY KEY REFERENCES workflow_run,
    actor text NOT NULL,
    idempotency_key text NOT NULL,
    cancelled_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON workflow_cancel
    FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER keep_history BEFORE TRUNCATE ON workflow_cancel
    FOR EACH STATEMENT EXECUTE FUNCTION immutable_record();

-- Protect durable evidence even if a writer supplies an invalid transition.
ALTER TABLE workflow_run ADD FOREIGN KEY (id,last_output)
    REFERENCES workflow_attempt(run_id,output_hash);
ALTER TABLE workflow_run ADD FOREIGN KEY (id,stage,attempt,lease_token)
    REFERENCES workflow_attempt(run_id,stage,number,token)
    DEFERRABLE INITIALLY DEFERRED;

CREATE FUNCTION protect_run() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF ROW(NEW.id,NEW.order_id,NEW.input_generation,NEW.knowledge_snapshot_id,
           NEW.idempotency_key,NEW.request,NEW.version,NEW.model_pin,NEW.snapshot_hash,NEW.created_at)
       IS DISTINCT FROM
       ROW(OLD.id,OLD.order_id,OLD.input_generation,OLD.knowledge_snapshot_id,
           OLD.idempotency_key,OLD.request,OLD.version,OLD.model_pin,OLD.snapshot_hash,OLD.created_at)
       OR (OLD.status NOT IN ('QUEUED','RUNNING') AND
           to_jsonb(NEW)-'stale_responses' <> to_jsonb(OLD)-'stale_responses')
       OR NEW.stale_responses < OLD.stale_responses THEN
        RAISE EXCEPTION 'IMMUTABLE_RUN' USING ERRCODE = '23514';
    END IF;
    IF NEW.result_revision_id IS NOT NULL AND OLD.result_revision_id IS NULL
       AND NOT EXISTS (
        SELECT 1 FROM change_event
        WHERE order_id=NEW.order_id AND input_generation=NEW.input_generation
          AND action='RUN' AND idempotency_key=NEW.id
          AND decision_revision_id=NEW.result_revision_id
          AND document(request_body)->'inputs'->>'request_hash'=NEW.request_hash
    ) THEN
        RAISE EXCEPTION 'RUN_REVISION_MISMATCH' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER stable_run BEFORE UPDATE ON workflow_run
    FOR EACH ROW EXECUTE FUNCTION protect_run();
CREATE TRIGGER retain_run BEFORE DELETE ON workflow_run
    FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER keep_history BEFORE TRUNCATE ON workflow_run
    FOR EACH STATEMENT EXECUTE FUNCTION immutable_record();
CREATE TRIGGER retain_attempt BEFORE DELETE ON workflow_attempt
    FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER keep_history BEFORE TRUNCATE ON workflow_attempt
    FOR EACH STATEMENT EXECUTE FUNCTION immutable_record();
CREATE TRIGGER finished_attempt BEFORE UPDATE ON workflow_attempt
    FOR EACH ROW WHEN (OLD.outcome <> 'RUNNING') EXECUTE FUNCTION immutable_record();
CREATE TRIGGER stable_attempt BEFORE UPDATE OF token,attempt_id,run_id,stage,number,
    input_hash,started_at,lease_until ON workflow_attempt
    FOR EACH ROW EXECUTE FUNCTION immutable_record();
