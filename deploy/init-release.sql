-- Run only when this dedicated PostgreSQL volume is first initialized.
\set ON_ERROR_STOP on
\getenv instance INSTANCE_ID
SELECT set_config('busconfig.instance', :'instance', false) IS NOT NULL AS instance_set;
DO $$
DECLARE
    identifier text := current_setting('busconfig.instance');
    passphrase text := rtrim(pg_read_file('/run/secrets/database',0,66), E'\n');
BEGIN
    IF identifier !~ '^[a-f0-9]{32}$' OR passphrase !~ '^[a-f0-9]{64}$' THEN
        RAISE EXCEPTION 'Invalid instance settings';
    END IF;
    EXECUTE format('CREATE ROLE busconfig LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD %L',
                   passphrase);
    EXECUTE format('COMMENT ON DATABASE busconfig IS %L', 'busconfig:isolated:v1:' || identifier);
END
$$;
REVOKE ALL ON DATABASE busconfig FROM public;
GRANT CONNECT, TEMPORARY ON DATABASE busconfig TO busconfig;
REVOKE CREATE ON SCHEMA public FROM public;
GRANT USAGE, CREATE ON SCHEMA public TO busconfig;
