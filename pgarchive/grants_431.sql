GRANT USAGE ON SCHEMA moex431 TO moex416_runtime;
GRANT SELECT ON moex431.schema_version TO moex416_runtime;
GRANT EXECUTE ON FUNCTION moex431.valid_amortization(jsonb) TO moex416_runtime;
