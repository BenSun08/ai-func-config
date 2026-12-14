-- Byte strings are the canonical UTF-8 domain serialization. Never hash
-- PostgreSQL's display formatting or round-trip heterogeneous values through SQL.
CREATE FUNCTION content_hash(data bytea) RETURNS text
    LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
    RETURN 'sha256:' || encode(sha256(data), 'hex');

CREATE FUNCTION document(data bytea) RETURNS jsonb
    LANGUAGE sql STABLE STRICT PARALLEL SAFE
    RETURN convert_from(data, 'UTF8')::jsonb;

CREATE TABLE order_root (
    id text PRIMARY KEY CHECK (id <> ''),
    input_generation bigint NOT NULL DEFAULT 0 CHECK (input_generation >= 0),
    working_decision_revision_id text,
    approved_decision_revision_id text
);

-- Identical files can be submitted twice or occur in distinct orders.
CREATE TABLE order_snapshot (
    order_id text NOT NULL REFERENCES order_root,
    input_generation bigint NOT NULL CHECK (input_generation >= 0),
    id text NOT NULL CHECK (id <> ''),
    body bytea NOT NULL,
    PRIMARY KEY (order_id, input_generation),
    UNIQUE (order_id, input_generation, id),
    CHECK ((document(body) @> jsonb_build_object(
        'order_id', order_id, 'snapshot_id', id, 'input_generation', input_generation
    )) IS TRUE)
);

ALTER TABLE order_root ADD FOREIGN KEY (id, input_generation)
    REFERENCES order_snapshot(order_id, input_generation)
    DEFERRABLE INITIALLY DEFERRED;

CREATE TABLE knowledge_snapshot (
    id text PRIMARY KEY CHECK (id <> ''),
    body bytea NOT NULL,
    CHECK ((document(body)->>'snapshot_id' = id AND
            jsonb_typeof(document(body)->'config_revisions') = 'array') IS TRUE)
);

CREATE TABLE config_revision (
    id text PRIMARY KEY CHECK (id <> ''),
    function_id text NOT NULL CHECK (function_id <> ''),
    UNIQUE (id, function_id)
);

CREATE TABLE snapshot_config (
    knowledge_snapshot_id text NOT NULL REFERENCES knowledge_snapshot,
    function_id text NOT NULL,
    config_revision_id text NOT NULL,
    PRIMARY KEY (knowledge_snapshot_id, function_id, config_revision_id),
    FOREIGN KEY (config_revision_id, function_id)
        REFERENCES config_revision(id, function_id)
);

CREATE TABLE decision_revision (
    id text PRIMARY KEY CHECK (id <> ''),
    order_id text NOT NULL,
    order_snapshot_id text NOT NULL,
    input_generation bigint NOT NULL,
    knowledge_snapshot_id text NOT NULL REFERENCES knowledge_snapshot,
    parent_revision_id text CHECK (parent_revision_id <> id),
    payload bytea NOT NULL,
    payload_hash text NOT NULL CHECK (payload_hash = content_hash(payload)),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (id, knowledge_snapshot_id),
    UNIQUE (id, order_id),
    UNIQUE (id, payload_hash),
    FOREIGN KEY (order_id, input_generation, order_snapshot_id)
        REFERENCES order_snapshot(order_id, input_generation, id),
    FOREIGN KEY (parent_revision_id, order_id) REFERENCES decision_revision(id, order_id),
    CHECK ((document(payload) @> jsonb_build_object(
        'order_snapshot_id', order_snapshot_id, 'input_generation', input_generation,
        'knowledge_snapshot_id', knowledge_snapshot_id, 'parent_revision_id', parent_revision_id
    ) AND jsonb_typeof(document(payload)->'selections') = 'object') IS TRUE)
);

ALTER TABLE order_root ADD FOREIGN KEY (working_decision_revision_id, id)
    REFERENCES decision_revision(id, order_id);

CREATE TABLE selection (
    decision_revision_id text NOT NULL,
    knowledge_snapshot_id text NOT NULL,
    function_id text NOT NULL,
    config_revision_id text NOT NULL,
    PRIMARY KEY (decision_revision_id, function_id),
    FOREIGN KEY (decision_revision_id, knowledge_snapshot_id)
        REFERENCES decision_revision(id, knowledge_snapshot_id),
    FOREIGN KEY (knowledge_snapshot_id, function_id, config_revision_id)
        REFERENCES snapshot_config(knowledge_snapshot_id, function_id, config_revision_id)
);

-- Validate each bulk insert once per referenced document. Require an
-- exact map at parent commit. Later insert statements cannot extend it.
CREATE FUNCTION check_projection(is_decision boolean, pin text, complete boolean)
    RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    expected jsonb;
    actual jsonb;
BEGIN
    IF is_decision THEN
        SELECT document(payload)->'selections' INTO expected FROM decision_revision WHERE id = pin;
        SELECT coalesce(jsonb_object_agg(function_id, config_revision_id), '{}'::jsonb)
          INTO actual FROM selection WHERE decision_revision_id = pin;
    ELSE
        SELECT coalesce(jsonb_object_agg(c->>'config_revision_id', c->>'function_id'), '{}'::jsonb)
          INTO expected FROM knowledge_snapshot AS k,
          jsonb_array_elements(document(k.body)->'config_revisions') c WHERE k.id = pin;
        SELECT coalesce(jsonb_object_agg(config_revision_id, function_id), '{}'::jsonb)
          INTO actual FROM snapshot_config WHERE knowledge_snapshot_id = pin;
    END IF;
    IF (expected @> actual) IS NOT TRUE OR (complete AND expected <> actual) THEN
        RAISE EXCEPTION 'INCONSISTENT_PROJECTION' USING ERRCODE = '23514';
    END IF;
END $$;

CREATE FUNCTION verify_projection() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME = 'selection' THEN
        PERFORM check_projection(true, pin, false)
          FROM (SELECT DISTINCT decision_revision_id AS pin FROM additions) p;
    ELSIF TG_TABLE_NAME = 'snapshot_config' THEN
        PERFORM check_projection(false, pin, false)
          FROM (SELECT DISTINCT knowledge_snapshot_id AS pin FROM additions) p;
    ELSE
        PERFORM check_projection(TG_TABLE_NAME = 'decision_revision', NEW.id, true);
    END IF;
    RETURN NULL;
END $$;

CREATE TRIGGER membership AFTER INSERT ON snapshot_config
    REFERENCING NEW TABLE AS additions FOR EACH STATEMENT EXECUTE FUNCTION verify_projection();
CREATE TRIGGER choices AFTER INSERT ON selection
    REFERENCING NEW TABLE AS additions FOR EACH STATEMENT EXECUTE FUNCTION verify_projection();

CREATE TABLE decision_evidence (
    decision_revision_id text PRIMARY KEY REFERENCES decision_revision,
    body bytea NOT NULL,
    body_hash text NOT NULL CHECK (body_hash = content_hash(body))
);

CREATE TABLE validation_report (
    sequence bigint GENERATED ALWAYS AS IDENTITY,
    report_id text NOT NULL,
    decision_revision_id text NOT NULL,
    payload_hash text NOT NULL,
    report_hash text PRIMARY KEY,
    eligible boolean NOT NULL,
    body bytea NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (decision_revision_id, payload_hash) REFERENCES decision_revision(id, payload_hash),
    UNIQUE (decision_revision_id, payload_hash, report_hash),
    CHECK (report_hash = content_hash(body)),
    CHECK ((document(body) @> jsonb_build_object(
        'report_id', report_id, 'decision_revision_id', decision_revision_id,
        'payload_hash', payload_hash, 'approval_eligible', eligible
    ) AND NOT document(body) ? 'report_hash') IS TRUE)
);

CREATE INDEX revision_reports ON validation_report(decision_revision_id, sequence DESC);

CREATE TABLE approval (
    decision_revision_id text PRIMARY KEY,
    order_id text NOT NULL,
    payload_hash text NOT NULL,
    validation_hash text NOT NULL,
    reviewer text NOT NULL,
    approved_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (decision_revision_id, order_id) REFERENCES decision_revision(id, order_id),
    FOREIGN KEY (decision_revision_id, payload_hash, validation_hash)
        REFERENCES validation_report(decision_revision_id, payload_hash, report_hash),
    UNIQUE (decision_revision_id, order_id)
);
ALTER TABLE order_root ADD FOREIGN KEY (approved_decision_revision_id, id)
    REFERENCES approval(decision_revision_id, order_id);

CREATE TABLE change_event (
    sequence bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id text NOT NULL,
    action text NOT NULL,
    idempotency_key text NOT NULL,
    request_hash text NOT NULL,
    request_body bytea NOT NULL,
    input_generation bigint NOT NULL,
    decision_revision_id text,
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (order_id, action, idempotency_key),
    FOREIGN KEY (order_id, input_generation) REFERENCES order_snapshot(order_id, input_generation),
    FOREIGN KEY (decision_revision_id, order_id) REFERENCES decision_revision(id, order_id),
    CHECK (request_hash = content_hash(request_body)),
    CHECK ((document(request_body) @> jsonb_build_object(
        'order_id', order_id, 'action', action, 'key', idempotency_key
    )) IS TRUE)
);
CREATE INDEX event_history ON change_event(order_id, sequence);

CREATE TABLE validation_job (
    decision_revision_id text PRIMARY KEY,
    payload_hash text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (decision_revision_id, payload_hash) REFERENCES decision_revision(id, payload_hash)
);

CREATE FUNCTION immutable_record() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'IMMUTABLE %', TG_TABLE_NAME USING ERRCODE = '23514';
END $$;

DO $$
DECLARE
    relation text;
BEGIN
    FOREACH relation IN ARRAY ARRAY[
        'order_snapshot', 'knowledge_snapshot', 'config_revision', 'snapshot_config',
        'decision_revision', 'selection', 'decision_evidence', 'validation_report',
        'approval', 'change_event'
    ] LOOP
        EXECUTE format('CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON %I
                        FOR EACH ROW EXECUTE FUNCTION immutable_record()', relation);
        EXECUTE format('CREATE TRIGGER keep_history BEFORE TRUNCATE ON %I
                        FOR EACH STATEMENT EXECUTE FUNCTION immutable_record()', relation);
    END LOOP;
    FOREACH relation IN ARRAY ARRAY[
        'decision_revision', 'knowledge_snapshot'
    ] LOOP
        EXECUTE format('CREATE CONSTRAINT TRIGGER projection AFTER INSERT ON %I
                        DEFERRABLE INITIALLY DEFERRED
                        FOR EACH ROW EXECUTE FUNCTION verify_projection()', relation);
    END LOOP;
END $$;
