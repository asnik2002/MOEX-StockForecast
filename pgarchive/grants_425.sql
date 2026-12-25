GRANT USAGE ON SCHEMA moex425 TO moex416_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA moex425 TO moex416_runtime;
GRANT INSERT ON moex425.sync_receipt TO moex416_runtime;
GRANT EXECUTE ON FUNCTION moex425.require_sync_receipt() TO moex416_runtime;
