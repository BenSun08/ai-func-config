-- Reject ambiguous JSON before any JSONB lookup can hide a duplicate key,
-- including keys in nested objects. This predicate requires PostgreSQL 16.
ALTER TABLE decision_revision ADD CHECK (convert_from(payload,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS);
ALTER TABLE change_event ADD CHECK (convert_from(request_body,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS);
ALTER TABLE order_snapshot ADD CHECK (convert_from(body,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS);
ALTER TABLE knowledge_snapshot ADD CHECK (convert_from(body,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS);
ALTER TABLE decision_evidence ADD CHECK (convert_from(body,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS);
ALTER TABLE validation_report ADD CHECK (convert_from(body,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS);

-- Registration is global to the installation. The typed writer supplies
-- canonical bytes. JSON (not JSONB) retains the exact revision encoding.
CREATE TABLE identity_binding (
    namespace text NOT NULL,
    identifier text NOT NULL,
    fingerprint text NOT NULL,
    PRIMARY KEY (namespace, identifier)
);

CREATE TRIGGER immutable BEFORE DELETE OR UPDATE ON identity_binding
    FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER keep_history BEFORE TRUNCATE ON identity_binding
    FOR EACH STATEMENT EXECUTE FUNCTION immutable_record();

CREATE FUNCTION bindings(storage text, raw bytea)
RETURNS TABLE (space text, name text, digest text) LANGUAGE sql STABLE AS $$
    WITH doc AS MATERIALIZED (
        SELECT convert_from(raw, 'UTF8')::json AS body
    ), configs AS MATERIALIZED (
        SELECT json_array_elements(body->'config_revisions') AS c
          FROM doc WHERE storage = 'knowledge_snapshot'
    ), inputs AS MATERIALIZED (
        SELECT body->'contents'->'inputs' AS library FROM doc WHERE storage = 'knowledge_snapshot'
    ), sources AS (
        SELECT json_array_elements(body->'documents') AS d
          FROM doc WHERE storage = 'order_snapshot'
        UNION ALL
        SELECT library->key FROM inputs,
               unnest(ARRAY['library','attributes','experience','compositions']) AS key
         WHERE library->>key IS NOT NULL
    ), ledger AS MATERIALIZED (
        SELECT body->'order' AS data FROM doc WHERE storage='decision_evidence'
        UNION ALL
        SELECT body->'contents'->'library' FROM doc WHERE storage='knowledge_snapshot'
    ), items AS (
        SELECT 'config' AS kind, c->>'config_revision_id' AS id, c::text AS value FROM configs
        UNION ALL
        SELECT 'owner', c->>'configuration_id', c->>'function_id' FROM configs
        UNION ALL
        SELECT 'revision', jsonb_build_array(c->>'configuration_id', c->>'revision')::text,
               c->>'config_revision_id' FROM configs
        UNION ALL
        SELECT 'source', d->>'document_id', 'document/' || (d::jsonb - 'original_path')::text
          FROM sources
        UNION ALL
        SELECT 'source', b->>'block_id', 'block/' || b::text
          FROM ledger, json_array_elements(data->'source_blocks') AS b
        UNION ALL
        SELECT 'source', a->>'assertion_id', 'assertion/' || a::text
          FROM ledger, json_array_elements(data->'assertions') AS a
    )
    SELECT kind, id, content_hash(convert_to(value,'UTF8')) FROM items
$$;

CREATE FUNCTION register_identities(storage text, raw bytea) RETURNS void
LANGUAGE plpgsql AS $$
DECLARE
    binding record;
BEGIN
    -- A unique insertion arbitrates simultaneous first use. The following
    -- statement sees the winning transaction after a conflict wait.
    FOR binding IN SELECT * FROM bindings(storage, raw) ORDER BY space, name LOOP
        INSERT INTO identity_binding VALUES (binding.space, binding.name, binding.digest)
            ON CONFLICT DO NOTHING;
        IF NOT FOUND AND NOT EXISTS (
            SELECT FROM identity_binding
             WHERE namespace=binding.space AND identifier=binding.name
               AND fingerprint=binding.digest
        ) THEN
            RAISE EXCEPTION 'IDENTITY_CONFLICT' USING ERRCODE='23505';
        END IF;
    END LOOP;
END $$;

CREATE FUNCTION register_inserted_artifact() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM register_identities(TG_TABLE_NAME, NEW.body);
    RETURN NULL;
END $$;

-- Backfill with exactly the live registration path. Fail the whole migration,
-- retaining version 001 and all prior rows, on any contradictory history.
DO $$
DECLARE
    relation text;
BEGIN
    FOREACH relation IN ARRAY ARRAY[
        'order_snapshot', 'knowledge_snapshot', 'decision_evidence'
    ] LOOP
        EXECUTE format('SELECT register_identities(%L, body) FROM %I', relation, relation);
        EXECUTE format('CREATE TRIGGER register AFTER INSERT ON %I
                        FOR EACH ROW EXECUTE FUNCTION register_inserted_artifact()', relation);
    END LOOP;
END $$;
