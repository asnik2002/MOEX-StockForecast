GRANT USAGE ON SCHEMA moex422 TO moex416_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA moex422 TO moex416_runtime;
GRANT INSERT ON moex422.batch,moex422.event,moex422.notice TO moex416_runtime;
