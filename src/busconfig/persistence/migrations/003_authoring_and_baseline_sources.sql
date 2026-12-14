-- Check list cardinality before JSONB object aggregation. An identical
-- repeated configuration still violates release membership.
CREATE FUNCTION distinct_configurations(raw bytea) RETURNS boolean
LANGUAGE sql STABLE AS $$
    SELECT count(*) = count(DISTINCT c->>'config_revision_id')
      FROM json_array_elements(convert_from(raw,'UTF8')::json->'config_revisions') c
$$;
ALTER TABLE knowledge_snapshot ADD CHECK (distinct_configurations(body));

-- Extend the same unique namespace to retained baseline documents and
-- to the two classes of authored workbook rows in _validate_sources.
ALTER FUNCTION bindings(text,bytea) RENAME TO base_bindings;

-- Use original canonical JSON fragments, in the same key order as
-- domain.invariants.source_block_id. Tests cross-check the Python IDs.
CREATE FUNCTION authored_block_id(d json, locator json)
RETURNS text LANGUAGE sql STABLE AS $$
    SELECT 'SRC-' || encode(sha256(convert_to(format(
        '{"business_revision":%s,"document_hash":%s,"document_id":%s,"locator":%s,"schema_version":"1.0"}',
        d->'business_revision', d->'byte_hash', d->'document_id', locator
    ), 'UTF8')), 'hex')
$$;

CREATE FUNCTION bindings(storage text, raw bytea)
RETURNS TABLE (space text, name text, digest text) LANGUAGE sql STABLE AS $$
    WITH doc AS MATERIALIZED (
        SELECT convert_from(raw, 'UTF8')::json AS body
    ), knowledge AS MATERIALIZED (
        SELECT body->'contents' AS k FROM doc WHERE storage='knowledge_snapshot'
    ), inputs AS (
        SELECT body->'context' AS ctx FROM doc WHERE storage='order_snapshot'
        UNION ALL
        SELECT body->'order'->'context' FROM doc WHERE storage='decision_evidence'
    ), historical AS (
        SELECT d FROM inputs, json_array_elements(ctx->'baselines') AS b,
              json_array_elements(b->'documents') AS d
    )
    SELECT * FROM base_bindings(storage, raw)
    UNION ALL
    SELECT 'source', d->>'document_id',
           content_hash(convert_to('document/' || (d::jsonb - 'original_path')::text, 'UTF8'))
      FROM historical
    UNION ALL
    SELECT 'source', authored->>'source_block_id',
           content_hash(convert_to('rule/' || authored::text, 'UTF8'))
      FROM knowledge, json_array_elements(k->'rules'->'rules') AS authored
    UNION ALL
    SELECT 'source', authored_block_id(k->'inputs'->'attributes', a->'sheet_locator'),
           content_hash(convert_to('attribute/' || a::text, 'UTF8'))
      FROM knowledge, json_array_elements(k->'attributes'->'assertions') AS a
    UNION ALL
    SELECT 'rule', record->>'rule_revision_id',
           content_hash(convert_to((record::jsonb - 'source_block_id' - 'locator')::text,'UTF8'))
      FROM knowledge, json_array_elements(k->'rules'->'rules') AS record
    UNION ALL
    SELECT 'composition', template->>'template_revision_id',
           content_hash(convert_to(template::text,'UTF8'))
      FROM knowledge, json_array_elements(k->'compositions') AS template
$$;

DO $$
BEGIN
    PERFORM register_identities('knowledge_snapshot', body) FROM knowledge_snapshot;
    PERFORM register_identities('order_snapshot', body) FROM order_snapshot;
    PERFORM register_identities('decision_evidence', body) FROM decision_evidence;
END $$;
