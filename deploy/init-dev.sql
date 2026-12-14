-- Runs once in a new, local development volume as the bootstrap role.
\getenv app_password BUSCONFIG_DB_PASSWORD
\getenv test_password BUSCONFIG_TEST_DB_PASSWORD
CREATE ROLE busconfig LOGIN PASSWORD :'app_password';
CREATE ROLE busconfig_test LOGIN PASSWORD :'test_password';
ALTER DATABASE busconfig OWNER TO busconfig;
REVOKE CONNECT ON DATABASE busconfig FROM PUBLIC;
CREATE DATABASE busconfig_test OWNER busconfig_test;
REVOKE CONNECT ON DATABASE busconfig_test FROM PUBLIC;
COMMENT ON DATABASE busconfig_test IS 'busconfig:disposable-tests:v1';
