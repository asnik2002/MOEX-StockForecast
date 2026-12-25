-- Same dedicated runtime role; never grant owner/DDL/update/delete.
GRANT USAGE ON SCHEMA moex418 TO moex416_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA moex418 TO moex416_runtime;
GRANT INSERT ON moex418.reference TO moex416_runtime;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA moex418 TO moex416_runtime;
