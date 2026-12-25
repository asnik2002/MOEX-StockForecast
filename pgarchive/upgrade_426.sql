BEGIN;
SELECT pg_advisory_xact_lock(417,417);
CREATE SCHEMA moex426;
CREATE TABLE moex426.schema_version(version int PRIMARY KEY CHECK(version=11));
INSERT INTO moex426.schema_version VALUES(11);
CREATE TABLE moex426.verified_link(
 sync_id text PRIMARY KEY REFERENCES moex425.sync_receipt(id),
 reference_id bigint NOT NULL REFERENCES moex418.reference(id),
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=65536),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 publication bigint NOT NULL UNIQUE DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
REVOKE ALL ON SCHEMA moex426 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex426 FROM PUBLIC;
COMMIT;
