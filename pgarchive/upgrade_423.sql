BEGIN;
SELECT pg_advisory_xact_lock(417,417);
CREATE SCHEMA moex423;
CREATE TABLE moex423.schema_version(version int PRIMARY KEY CHECK(version=8));
INSERT INTO moex423.schema_version VALUES(8);
CREATE TABLE moex423.account_context(
 account text PRIMARY KEY,
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 publication bigint NOT NULL DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=262144),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 CHECK((payload_text::jsonb)->>'account'=account),
 CHECK((payload_text::jsonb)->>'evidenceId'=evidence_id)
);
CREATE TABLE moex423.replay_receipt(
 batch_id text PRIMARY KEY REFERENCES moex422.batch(id),
 account text NOT NULL REFERENCES moex423.account_context(account),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=16777216),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 FOREIGN KEY(account,batch_id) REFERENCES moex422.batch(account,id),
 CHECK((payload_text::jsonb)->>'account'=account), CHECK((payload_text::jsonb)->>'batchId'=batch_id)
);
CREATE TABLE moex423.compensation(
 account text NOT NULL, original_id text NOT NULL, inverse_id text NOT NULL,
 PRIMARY KEY(account,original_id), UNIQUE(account,inverse_id),
 FOREIGN KEY(account,original_id) REFERENCES moex422.event(account,event_id),
 FOREIGN KEY(account,inverse_id) REFERENCES moex422.event(account,event_id),
 CHECK(original_id<>inverse_id)
);
CREATE TABLE moex423.mark(
 id text PRIMARY KEY CHECK(id ~ '^[a-f0-9]{64}$'),
 kind text NOT NULL CHECK(kind IN ('price','fx')),
 logical_key text NOT NULL,
 at timestamptz NOT NULL, publication bigint NOT NULL DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=16384),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 UNIQUE(kind,logical_key,at,publication),
 CHECK((payload_text::jsonb)->>'evidenceId'=evidence_id)
);
CREATE INDEX mark423_pit ON moex423.mark(kind,logical_key,at,publication DESC);
-- New writes through old v7 bridge fail at COMMIT without a receipt. Existing legacy batches are not changed.
CREATE FUNCTION moex423.require_receipt() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE b text; expected int; actual int;
BEGIN
 IF TG_TABLE_NAME='batch' THEN b:=NEW.id; ELSE b:=NEW.batch_id; END IF;
 SELECT event_count INTO expected FROM moex422.batch WHERE id=b;
 SELECT count(*) INTO actual FROM moex422.event WHERE batch_id=b;
 IF expected IS NULL OR expected<>actual OR NOT EXISTS(SELECT 1 FROM moex423.replay_receipt WHERE batch_id=b) THEN
  RAISE EXCEPTION 'economic replay receipt or complete batch required';
 END IF;
 RETURN NULL;
END; $$;
CREATE CONSTRAINT TRIGGER require_replay_batch AFTER INSERT ON moex422.batch DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION moex423.require_receipt();
CREATE CONSTRAINT TRIGGER require_replay_event AFTER INSERT ON moex422.event DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION moex423.require_receipt();
REVOKE ALL ON FUNCTION moex423.require_receipt() FROM PUBLIC;
REVOKE ALL ON SCHEMA moex423 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex423 FROM PUBLIC;
COMMIT;
