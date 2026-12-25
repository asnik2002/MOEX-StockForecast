GRANT USAGE ON SCHEMA moex449 TO moex416_runtime;
GRANT SELECT ON moex449.schema_version,moex449.retention_receipt TO moex416_runtime;
-- No runtime INSERT/UPDATE/DELETE/TRUNCATE on retention receipts or UPDATE on the original event.
