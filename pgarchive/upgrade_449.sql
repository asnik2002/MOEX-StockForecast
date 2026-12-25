-- Schema 15, additive; apply after backup and stopping writers.
BEGIN;
SELECT pg_advisory_xact_lock(417,417);
DO $$ BEGIN
 IF (SELECT array_agg(version) FROM moex448.schema_version) IS DISTINCT FROM ARRAY[14] THEN
  RAISE EXCEPTION 'Schema 14 required';
 END IF;
END $$;
CREATE SCHEMA moex449;
CREATE TABLE moex449.schema_version(version int PRIMARY KEY CHECK(version=15));
INSERT INTO moex449.schema_version VALUES(15);
CREATE TABLE moex449.retention_receipt(
 job_id text PRIMARY KEY CHECK(job_id ~ '^[0-9a-f]{32}$'),
 publication bigint NOT NULL DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 request_sha text NOT NULL CHECK(request_sha ~ '^[0-9a-f]{64}$'),
 raw_sha text NOT NULL CHECK(raw_sha ~ '^[0-9a-f]{64}$'),
 cutoff timestamptz NOT NULL,
 receipt_sha text NOT NULL CHECK(receipt_sha ~ '^[0-9a-f]{64}$')
);
REVOKE ALL ON SCHEMA moex449 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex449 FROM PUBLIC;
COMMIT;
