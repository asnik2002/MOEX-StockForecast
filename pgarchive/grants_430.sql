GRANT USAGE ON SCHEMA moex430 TO moex416_runtime;
GRANT SELECT ON moex430.schema_version TO moex416_runtime;
GRANT EXECUTE ON FUNCTION moex430.valid_bond_event(jsonb) TO moex416_runtime;
