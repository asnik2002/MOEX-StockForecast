GRANT USAGE ON SCHEMA moex423 TO moex416_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA moex423 TO moex416_runtime;
GRANT INSERT ON moex423.account_context,moex423.replay_receipt,moex423.compensation,moex423.mark TO moex416_runtime;
GRANT EXECUTE ON FUNCTION moex423.require_receipt() TO moex416_runtime;
