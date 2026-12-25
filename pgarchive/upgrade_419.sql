-- Owner only, after verified backup of 418; stop writers.
BEGIN;
SELECT pg_advisory_xact_lock(417,417);
CREATE SCHEMA moex419;
CREATE TABLE moex419.schema_version(version int PRIMARY KEY CHECK(version=4));
INSERT INTO moex419.schema_version VALUES (4);
CREATE TABLE moex419.evidence (
 id text PRIMARY KEY CHECK(id ~ '^[a-f0-9]{64}$'),
 publication bigint NOT NULL UNIQUE DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 provider text NOT NULL CHECK(provider IN ('moex-securities','moex-dividends','openfigi-v3','review-document')),
 raw bytea NOT NULL CHECK(octet_length(raw) BETWEEN 1 AND 8388608),
 sha256 text NOT NULL CHECK(sha256=encode(sha256(raw),'hex')),
 context_text text NOT NULL CHECK(jsonb_typeof(context_text::jsonb)='object')
);
CREATE TABLE moex419.observation (
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 ordinal integer NOT NULL CHECK(ordinal>=0),
 isin text NOT NULL CHECK(isin ~ '^[A-Z]{2}[A-Z0-9]{9}[0-9]$'),
 payload_text text NOT NULL,
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 CHECK((payload_text::jsonb)->>'isin'=isin),
 PRIMARY KEY(evidence_id,ordinal)
);
CREATE INDEX observation_isin ON moex419.observation(isin,evidence_id);
CREATE TABLE moex419.action (
 publication bigint PRIMARY KEY DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 logical_key text NOT NULL CHECK(logical_key ~ '^[a-f0-9]{64}$'),
 isin text NOT NULL CHECK(isin ~ '^[A-Z]{2}[A-Z0-9]{9}[0-9]$'),
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=65536),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 CHECK((payload_text::jsonb)->>'evidenceId'=evidence_id AND (payload_text::jsonb)->>'key'=logical_key AND (payload_text::jsonb)->'action'->>'isin'=isin)
);
CREATE INDEX action419_latest ON moex419.action(isin,logical_key,publication DESC);
CREATE TABLE moex419.origin (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 publication bigint NOT NULL CHECK(publication>=0),
 captured_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE moex419.variant (
 id text PRIMARY KEY CHECK(id ~ '^[a-f0-9]{64}$'),
 origin_id bigint NOT NULL REFERENCES moex419.origin(id),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=33554432),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 CHECK((payload_text::jsonb)->>'variant'=id)
);
REVOKE ALL ON SCHEMA moex419 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex419 FROM PUBLIC;
COMMIT;
