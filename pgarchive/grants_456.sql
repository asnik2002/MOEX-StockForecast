GRANT USAGE ON SCHEMA moex456 TO moex416_runtime;
GRANT SELECT ON moex456.schema_version,moex456.policy_revision TO moex416_runtime;
GRANT INSERT(series_key,revision,previous_sha,payload_text,digest) ON moex456.policy_revision TO moex416_runtime;
GRANT EXECUTE ON FUNCTION moex456.check_chain() TO moex416_runtime;
-- No UPDATE/DELETE/TRUNCATE, no INSERT publication or recorded_at, no DDL rights.
