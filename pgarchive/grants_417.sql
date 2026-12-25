-- Dedicated runtime role from 040.4.16, not an owner or member of an owner role.
GRANT USAGE ON SCHEMA moex417 TO moex416_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA moex417 TO moex416_runtime;
GRANT INSERT ON moex417.publication,moex417.event,moex417.trade TO moex416_runtime;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA moex417 TO moex416_runtime;
GRANT EXECUTE ON FUNCTION moex417.publish() TO moex416_runtime;
