BEGIN;
SELECT pg_advisory_xact_lock(417,417);
CREATE SCHEMA moex422;
CREATE TABLE moex422.schema_version(version int PRIMARY KEY CHECK(version=7));
INSERT INTO moex422.schema_version VALUES(7);
CREATE TABLE moex422.batch(
 id text PRIMARY KEY CHECK(id ~ '^[a-f0-9]{64}$'),
 account text NOT NULL CHECK(account ~ '^[A-Za-z0-9_.:-]{1,80}$'),
 previous text,
 publication bigint NOT NULL DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 event_count integer NOT NULL CHECK(event_count BETWEEN 1 AND 1000),
 UNIQUE(account,publication),
 UNIQUE(account,id),
 UNIQUE(previous),
 FOREIGN KEY(account,previous) REFERENCES moex422.batch(account,id)
);
CREATE UNIQUE INDEX batch422_root ON moex422.batch(account) WHERE previous IS NULL;
CREATE TABLE moex422.event(
 account text NOT NULL,
 event_id text NOT NULL CHECK(event_id ~ '^[A-Za-z0-9_.:-]{1,80}$'),
 batch_id text NOT NULL,
 happened_at timestamptz NOT NULL,
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=16384),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 PRIMARY KEY(account,event_id),
 FOREIGN KEY(account,batch_id) REFERENCES moex422.batch(account,id),
 CHECK((payload_text::jsonb)->>'id'=event_id),
 CHECK((payload_text::jsonb)->>'evidenceId'=evidence_id)
);
CREATE INDEX batch422_pit ON moex422.batch(account,publication DESC);
CREATE INDEX event422_batch ON moex422.event(batch_id);
CREATE UNIQUE INDEX event422_order ON moex422.event(account,happened_at,(((payload_text::jsonb)->>'sequence')::int));
CREATE TABLE moex422.notice (
 id text PRIMARY KEY CHECK(id ~ '^[a-f0-9]{64}$'),
 market text NOT NULL,
 civil_day date NOT NULL,
 publication bigint NOT NULL DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=16384),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 UNIQUE(market,civil_day,publication),
 CHECK((payload_text::jsonb)->>'evidenceId'=evidence_id)
);
CREATE INDEX notice422_pit ON moex422.notice(market,civil_day,publication DESC);
REVOKE ALL ON SCHEMA moex422 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex422 FROM PUBLIC;
COMMIT;
