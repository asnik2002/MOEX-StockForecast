GRANT USAGE ON SCHEMA moex424 TO moex416_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA moex424 TO moex416_runtime;
GRANT INSERT ON moex424.source_packet,moex424.context_revision,moex424.expected_tax TO moex416_runtime;
GRANT EXECUTE ON FUNCTION moex424.require_current_context() TO moex416_runtime;
