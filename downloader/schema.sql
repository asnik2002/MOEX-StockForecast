-- Apply only to db_moex_stockforecast after verified schema 16 health and backup.
CREATE SCHEMA moex476;
REVOKE ALL ON SCHEMA moex476 FROM PUBLIC;
CREATE TABLE moex476.version (version int PRIMARY KEY CHECK(version=1));
INSERT INTO moex476.version VALUES (1);
CREATE TABLE moex476.run (
 id uuid PRIMARY KEY, state text NOT NULL CHECK(state IN ('running','paused','done','partial','cancelled')),
 options jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_active_run ON moex476.run ((1)) WHERE state IN ('running','paused');
CREATE TABLE moex476.task (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, run_id uuid NOT NULL REFERENCES moex476.run,
 provider text NOT NULL CHECK(provider IN ('moex','alor','finam','tbank')),
 kind text NOT NULL CHECK(kind IN ('catalog','discover','history')),
 task_key text NOT NULL, priority int NOT NULL, payload jsonb NOT NULL,
 state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','running','done','failed')),
 available_at timestamptz NOT NULL DEFAULT now(), attempts int NOT NULL DEFAULT 0,
 requests bigint NOT NULL DEFAULT 0, rows bigint NOT NULL DEFAULT 0, inserted bigint NOT NULL DEFAULT 0,
 windows bigint NOT NULL DEFAULT 0, empty_windows bigint NOT NULL DEFAULT 0, error text,
 updated_at timestamptz NOT NULL DEFAULT now(), UNIQUE(run_id,provider,kind,task_key)
);
CREATE INDEX claim_task ON moex476.task(run_id,provider,state,priority,available_at,id);
CREATE TABLE moex476.coverage (
 series text NOT NULL, lo bigint NOT NULL CHECK(lo>=0), hi bigint NOT NULL CHECK(hi>=lo),
 rows int NOT NULL CHECK(rows>=0), first_ms bigint CHECK(first_ms BETWEEN lo AND hi), checked_at timestamptz NOT NULL DEFAULT now(), evidence text NOT NULL,
 PRIMARY KEY(series,lo,hi)
);
CREATE INDEX coverage_lookup ON moex476.coverage ((split_part(series,'|',1)),(split_part(series,'|',5)));
CREATE INDEX coverage_tail ON moex476.coverage(series,hi DESC);
GRANT USAGE ON SCHEMA moex476 TO moex416_runtime;
GRANT SELECT ON moex476.version TO moex416_runtime;
GRANT SELECT,INSERT,UPDATE ON moex476.run,moex476.task,moex476.coverage TO moex416_runtime;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA moex476 TO moex416_runtime;
