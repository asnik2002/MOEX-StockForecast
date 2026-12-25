-- Additive migration. Run as schema owner after schema 8. No historical rewrite.
BEGIN;
SELECT pg_advisory_xact_lock(417,417);
CREATE SCHEMA moex424;
CREATE TABLE moex424.schema_version(version int PRIMARY KEY CHECK(version=9));
INSERT INTO moex424.schema_version VALUES(9);
CREATE TABLE moex424.source_packet(
 id text PRIMARY KEY CHECK(id ~ '^[a-f0-9]{64}$'),
 provider text NOT NULL CHECK(provider IN ('moex-history','cbr-daily','reviewed-calendar')),
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 raw bytea NOT NULL CHECK(octet_length(raw) BETWEEN 1 AND 8388608),
 raw_hash text NOT NULL CHECK(raw_hash=encode(sha256(raw),'hex')),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=16777216),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex') AND digest=id),
 publication bigint NOT NULL UNIQUE DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 CHECK((payload_text::jsonb)->>'rawHash'=raw_hash),
 CHECK((payload_text::jsonb)->>'provider'=provider),
 CHECK((payload_text::jsonb)->>'reviewEvidenceId'=evidence_id)
);
CREATE TABLE moex424.context_revision(
 account text NOT NULL REFERENCES moex423.account_context(account),
 id text NOT NULL CHECK(id ~ '^[a-f0-9]{64}$'),
 previous text NOT NULL CHECK(previous ~ '^[a-f0-9]{64}$'),
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=262144),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex') AND digest=id),
 publication bigint NOT NULL UNIQUE DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(account,id), UNIQUE(account,previous),
 CHECK((payload_text::jsonb)->>'account'=account),
 CHECK((payload_text::jsonb)->>'evidenceId'=evidence_id)
);
CREATE INDEX context424_pit ON moex424.context_revision(account,publication DESC);
CREATE TABLE moex424.expected_tax(
 id text PRIMARY KEY CHECK(id ~ '^[a-f0-9]{64}$'),
 account text NOT NULL REFERENCES moex423.account_context(account),
 entitlement_id text NOT NULL,
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=16384),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex') AND digest=id),
 publication bigint NOT NULL UNIQUE DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(account,entitlement_id) REFERENCES moex422.event(account,event_id),
 CHECK((payload_text::jsonb)->>'account'=account),
 CHECK((payload_text::jsonb)->>'entitlementId'=entitlement_id),
 CHECK((payload_text::jsonb)->>'evidenceId'=evidence_id),
 CHECK(((payload_text::jsonb)->>'amount')::numeric BETWEEN 0 AND ((payload_text::jsonb)->>'gross')::numeric)
);
CREATE INDEX tax424_pit ON moex424.expected_tax(account,entitlement_id,publication DESC);
-- Prevent a legacy bridge from publishing a receipt using a stale account context.
CREATE FUNCTION moex424.require_current_context() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE expected text; actual text;
BEGIN
 SELECT digest INTO expected FROM moex424.context_revision WHERE account=NEW.account ORDER BY publication DESC LIMIT 1;
 IF expected IS NULL THEN SELECT digest INTO expected FROM moex423.account_context WHERE account=NEW.account; END IF;
 SELECT (payload_text::jsonb)->'state'->>'contextHash' INTO actual FROM moex423.replay_receipt WHERE batch_id=NEW.id;
 IF expected IS NULL OR actual IS DISTINCT FROM expected THEN
   RAISE EXCEPTION 'current context replay receipt required';
 END IF;
 RETURN NULL;
END; $$;
CREATE CONSTRAINT TRIGGER require_context424 AFTER INSERT ON moex422.batch DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION moex424.require_current_context();
REVOKE ALL ON FUNCTION moex424.require_current_context() FROM PUBLIC;
REVOKE ALL ON SCHEMA moex424 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex424 FROM PUBLIC;
COMMIT;
