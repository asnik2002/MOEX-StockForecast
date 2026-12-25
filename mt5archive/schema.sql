-- Independent market-data-only namespace. Existing moex476 and historical schemas unchanged.
CREATE SCHEMA moex477;
REVOKE ALL ON SCHEMA moex477 FROM PUBLIC;
CREATE TABLE moex477.version(version int PRIMARY KEY CHECK(version=1));
INSERT INTO moex477.version VALUES(1);
CREATE TABLE moex477.source(id text PRIMARY KEY, label text NOT NULL, server text NOT NULL, company text NOT NULL, maxbars bigint NOT NULL, observed_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE moex477.instrument(source text NOT NULL REFERENCES moex477.source, symbol text NOT NULL, meta jsonb NOT NULL, PRIMARY KEY(source,symbol));
CREATE TABLE moex477.run(id uuid PRIMARY KEY, source text NOT NULL REFERENCES moex477.source, state text NOT NULL CHECK(state IN ('running','paused','done','partial','cancelled')), lo bigint NOT NULL CHECK(lo>=0), hi bigint NOT NULL CHECK(hi>=lo), ticks boolean NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now());
CREATE UNIQUE INDEX one_active_mt5 ON moex477.run(source) WHERE state IN ('running','paused');
CREATE TABLE moex477.task(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, run_id uuid NOT NULL REFERENCES moex477.run, symbol text NOT NULL, tf text NOT NULL, cursor_ms bigint NOT NULL CHECK(cursor_ms>=-1), bound_lo bigint CHECK(bound_lo>=0), span_ms bigint NOT NULL DEFAULT 3600000 CHECK(span_ms>0), priority int NOT NULL, state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','running','done','failed')), attempts int NOT NULL DEFAULT 0, requests bigint NOT NULL DEFAULT 0, rows bigint NOT NULL DEFAULT 0, error text, evidence text, available_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(), UNIQUE(run_id,symbol,tf));
CREATE INDEX mt5_claim ON moex477.task(run_id,priority,id) WHERE state='pending';
-- Append-only revision keys preserve corrections and raw broker provenance.
CREATE TABLE moex477.bar(source text NOT NULL, symbol text NOT NULL, tf text NOT NULL, time_ms bigint NOT NULL, digest text NOT NULL CHECK(length(digest)=64), payload jsonb NOT NULL, observed_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(source,symbol,tf,time_ms,digest), FOREIGN KEY(source,symbol) REFERENCES moex477.instrument);
-- Multiple identical ticks in the same millisecond are retained via occurrence ordinal.
CREATE TABLE moex477.tick(source text NOT NULL, symbol text NOT NULL, time_ms bigint NOT NULL, digest text NOT NULL CHECK(length(digest)=64), occurrence int NOT NULL CHECK(occurrence>=1), payload jsonb NOT NULL, observed_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(source,symbol,time_ms,digest,occurrence), FOREIGN KEY(source,symbol) REFERENCES moex477.instrument);
CREATE TABLE moex477.coverage(source text NOT NULL,symbol text NOT NULL,tf text NOT NULL,lo bigint NOT NULL,hi bigint NOT NULL CHECK(hi>=lo),rows int NOT NULL CHECK(rows>=0),evidence text NOT NULL,checked_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(source,symbol,tf,lo,hi),FOREIGN KEY(source,symbol) REFERENCES moex477.instrument);
CREATE TABLE moex477.repair(run_id uuid PRIMARY KEY REFERENCES moex476.run, performed_at timestamptz NOT NULL DEFAULT now(), details jsonb NOT NULL);
GRANT USAGE ON SCHEMA moex477 TO moex416_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA moex477 TO moex416_runtime;
GRANT INSERT,UPDATE ON moex477.source,moex477.instrument,moex477.run,moex477.task,moex477.coverage TO moex416_runtime;
GRANT INSERT ON moex477.bar,moex477.tick,moex477.repair TO moex416_runtime;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA moex477 TO moex416_runtime;
