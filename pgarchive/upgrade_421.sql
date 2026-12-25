BEGIN;
SELECT pg_advisory_xact_lock(417,417);
CREATE SCHEMA moex421;
CREATE TABLE moex421.schema_version(version int PRIMARY KEY CHECK(version=6));
INSERT INTO moex421.schema_version VALUES(6);
CREATE TABLE moex421.record (
 id text PRIMARY KEY CHECK(id ~ '^[a-f0-9]{64}$'),
 kind text NOT NULL CHECK(kind IN ('calendar','order')),
 scope text NOT NULL,
 logical_key text NOT NULL,
 publication bigint NOT NULL DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=65536),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 CHECK((payload_text::jsonb)->>'evidenceId'=evidence_id),
 UNIQUE(kind,scope,logical_key,publication)
);
CREATE INDEX record421_pit ON moex421.record(kind,scope,logical_key,publication DESC);
REVOKE ALL ON SCHEMA moex421 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex421 FROM PUBLIC;
COMMIT;
