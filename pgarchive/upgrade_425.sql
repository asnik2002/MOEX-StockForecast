BEGIN;
SELECT pg_advisory_xact_lock(417,417);
CREATE SCHEMA moex425;
CREATE TABLE moex425.schema_version(version int PRIMARY KEY CHECK(version=10));
INSERT INTO moex425.schema_version VALUES(10);
CREATE TABLE moex425.sync_receipt(
 id text PRIMARY KEY CHECK(id ~ '^[0-9a-f]{64}$'),
 series_key text NOT NULL REFERENCES moex416.series(key),
 previous text,
 evidence_id text NOT NULL REFERENCES moex419.evidence(id),
 batch_digest text NOT NULL,
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=25165824),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 request_text text NOT NULL CHECK(octet_length(request_text)<=25165824),
 request_digest text NOT NULL CHECK(request_digest=id AND request_digest=encode(sha256(convert_to(request_text,'UTF8')),'hex')),
 publication bigint NOT NULL UNIQUE DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 observed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 FOREIGN KEY(series_key,batch_digest) REFERENCES moex416.batch(series_key,digest),
 UNIQUE(series_key,batch_digest), UNIQUE(series_key,id),
 FOREIGN KEY(series_key,previous) REFERENCES moex425.sync_receipt(series_key,id),
 CHECK(previous IS NULL OR previous<>id)
);
CREATE UNIQUE INDEX sync425_first ON moex425.sync_receipt(series_key) WHERE previous IS NULL;
CREATE UNIQUE INDEX sync425_next ON moex425.sync_receipt(previous) WHERE previous IS NOT NULL;
CREATE INDEX sync425_head ON moex425.sync_receipt(series_key,publication DESC);
-- Direct/legacy D1 writes to a managed series cannot commit without the synced receipt.
CREATE FUNCTION moex425.require_sync_receipt() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF EXISTS(SELECT 1 FROM moex425.sync_receipt WHERE series_key=NEW.series_key)
    AND NOT EXISTS(SELECT 1 FROM moex425.sync_receipt WHERE series_key=NEW.series_key AND batch_digest=NEW.digest) THEN
    RAISE EXCEPTION 'managed D1 series requires source sync receipt';
 END IF;
 RETURN NULL;
END; $$;
CREATE CONSTRAINT TRIGGER require_sync425 AFTER INSERT ON moex416.batch DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION moex425.require_sync_receipt();
REVOKE ALL ON FUNCTION moex425.require_sync_receipt() FROM PUBLIC;
REVOKE ALL ON SCHEMA moex425 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex425 FROM PUBLIC;
COMMIT;
