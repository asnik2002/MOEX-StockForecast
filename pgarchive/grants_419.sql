GRANT USAGE ON SCHEMA moex419 TO moex416_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA moex419 TO moex416_runtime;
GRANT INSERT ON moex419.evidence,moex419.observation,moex419.action,moex419.origin,moex419.variant TO moex416_runtime;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA moex419 TO moex416_runtime;
