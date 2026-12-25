-- Run once as a dedicated owner in a NEW database. Never as runtime user.
BEGIN;
CREATE SCHEMA moex416;
CREATE TABLE moex416.schema_version (version integer PRIMARY KEY CHECK(version=1));
INSERT INTO moex416.schema_version VALUES (1);
CREATE TABLE moex416.series (
 key text PRIMARY KEY CHECK(length(key)<=512),
 meta jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE moex416.batch (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 series_key text NOT NULL REFERENCES moex416.series(key),
 digest text NOT NULL CHECK(digest ~ '^[0-9a-f]{64}$'),
 from_day date NOT NULL, to_day date NOT NULL CHECK(to_day>=from_day),
 attempted_ms bigint NOT NULL CHECK(attempted_ms>=0),
 confirmed boolean NOT NULL,
 migration boolean NOT NULL CHECK(NOT migration OR NOT confirmed),
 quality jsonb,
 dimensions jsonb,
 row_count integer NOT NULL CHECK(row_count BETWEEN 0 AND 20000),
 known_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 UNIQUE(series_key,digest), UNIQUE(id,series_key)
);
CREATE TABLE moex416.revision (
 batch_id bigint NOT NULL, series_key text NOT NULL,
 market_day date NOT NULL, retrieved_at timestamptz NOT NULL,
 row_hash text NOT NULL CHECK(row_hash ~ '^[0-9a-f]{64}$'),
 payload jsonb NOT NULL,
 PRIMARY KEY(batch_id,market_day),
 FOREIGN KEY(batch_id,series_key) REFERENCES moex416.batch(id,series_key),
 CHECK(payload ?& ARRAY['date','open','high','low','close','retrievedAt','currency','board','unit','adjustment','venue']),
 CHECK(payload->>'date'=market_day::text),
 CHECK(jsonb_typeof(payload->'open')='number' AND jsonb_typeof(payload->'high')='number'
 AND jsonb_typeof(payload->'low')='number' AND jsonb_typeof(payload->'close')='number'),
 CHECK((payload->>'low')::numeric>0 AND
 (payload->>'low')::numeric<=least((payload->>'open')::numeric,(payload->>'close')::numeric)
 AND (payload->>'high')::numeric>=greatest((payload->>'open')::numeric,(payload->>'close')::numeric))
);
CREATE INDEX revision_lookup ON moex416.revision(series_key,market_day,retrieved_at DESC,batch_id DESC);
CREATE INDEX batch_lookup ON moex416.batch(series_key,known_at,id);
-- No UPDATE, DELETE, TRUNCATE, DDL or ownership for runtime.
REVOKE ALL ON SCHEMA moex416 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex416 FROM PUBLIC;
COMMIT;
