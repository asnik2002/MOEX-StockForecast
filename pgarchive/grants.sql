-- Create role moex416_runtime in pgAdmin beforehand, LOGIN, no elevated privileges.
-- Run as schema owner.
GRANT USAGE ON SCHEMA moex416 TO moex416_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA moex416 TO moex416_runtime;
GRANT INSERT ON moex416.series,moex416.batch,moex416.revision TO moex416_runtime;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA moex416 TO moex416_runtime;
