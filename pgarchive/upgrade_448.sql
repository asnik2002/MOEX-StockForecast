-- Additive schema 14. Stop writers and take a complete schema 13 backup first.
BEGIN;
SELECT pg_advisory_xact_lock(417,417);
DO $$ BEGIN
 IF (SELECT array_agg(version) FROM moex431.schema_version) IS DISTINCT FROM ARRAY[13] THEN
  RAISE EXCEPTION 'Schema 13 required';
 END IF;
END $$;
CREATE SCHEMA moex448;
CREATE TABLE moex448.schema_version(version int PRIMARY KEY CHECK(version=14));
INSERT INTO moex448.schema_version VALUES(14);
CREATE TABLE moex448.import_event(
 job_id text NOT NULL CHECK(job_id ~ '^[0-9a-f]{32}$'),
 phase text NOT NULL CHECK(phase IN ('prepared','rejected','committed')),
 publication bigint NOT NULL DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 request_sha text NOT NULL CHECK(request_sha ~ '^[0-9a-f]{64}$'),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=262144 AND jsonb_typeof(payload_text::jsonb)='object'),
 digest text NOT NULL CHECK(digest ~ '^[0-9a-f]{64}$'),
 raw_text text CHECK(raw_text IS NULL OR (phase='prepared' AND octet_length(raw_text)<=3145728 AND jsonb_typeof(raw_text::jsonb)='array')),
 PRIMARY KEY(job_id,phase)
);
CREATE UNIQUE INDEX import_terminal ON moex448.import_event(job_id) WHERE phase IN ('committed','rejected');
CREATE INDEX import_by_publication ON moex448.import_event(publication DESC,job_id);
REVOKE ALL ON SCHEMA moex448 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex448 FROM PUBLIC;
COMMIT;
