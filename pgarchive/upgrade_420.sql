BEGIN;
SELECT pg_advisory_xact_lock(417,417);
CREATE SCHEMA moex420;
CREATE TABLE moex420.schema_version(version int PRIMARY KEY CHECK(version=5));
INSERT INTO moex420.schema_version VALUES(5);
CREATE TABLE moex420.reconciliation(
 id text PRIMARY KEY CHECK(id ~ '^[a-f0-9]{64}$'),
 publication bigint NOT NULL UNIQUE DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 isin text NOT NULL CHECK(isin ~ '^[A-Z]{2}[A-Z0-9]{9}[0-9]$'),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=65536),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 CHECK((payload_text::jsonb)->>'isin'=isin)
);
CREATE INDEX reconciliation420_isin ON moex420.reconciliation(isin,publication);
CREATE TABLE moex420.coverage(
 id text PRIMARY KEY CHECK(id ~ '^[a-f0-9]{64}$'),
 publication bigint NOT NULL UNIQUE DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 isin text NOT NULL CHECK(isin ~ '^[A-Z]{2}[A-Z0-9]{9}[0-9]$'),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=65536),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 CHECK((payload_text::jsonb)->>'isin'=isin)
);
CREATE INDEX coverage420_isin ON moex420.coverage(isin,publication);
REVOKE ALL ON SCHEMA moex420 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex420 FROM PUBLIC;
COMMIT;
