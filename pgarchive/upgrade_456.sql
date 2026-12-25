-- Optional additive schema 16. Stop writers, back up schema 15, run as owner.
BEGIN;
SELECT pg_advisory_xact_lock(417,417);
DO $$ BEGIN
 IF (SELECT array_agg(version) FROM moex449.schema_version) IS DISTINCT FROM ARRAY[15] THEN
   RAISE EXCEPTION 'Schema 15 required';
 END IF;
END $$;
CREATE SCHEMA moex456;
CREATE TABLE moex456.schema_version(version int PRIMARY KEY CHECK(version=16));
INSERT INTO moex456.schema_version VALUES(16);
CREATE TABLE moex456.policy_revision(
 series_key text NOT NULL CHECK(length(series_key) BETWEEN 8 AND 512),
 revision bigint NOT NULL CHECK(revision>0),
 previous_sha text CHECK(previous_sha IS NULL OR previous_sha ~ '^[0-9a-f]{64}$'),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=16384),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 publication bigint NOT NULL DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(series_key,revision),
 UNIQUE(series_key,digest),
 CHECK((payload_text::jsonb->>'seriesKey') IS NOT DISTINCT FROM series_key),
 CHECK((payload_text::jsonb->>'revision') IS NOT DISTINCT FROM revision::text),
 CHECK((payload_text::jsonb->>'previousSha256') IS NOT DISTINCT FROM previous_sha)
);
CREATE INDEX policy_pit_idx ON moex456.policy_revision(series_key,publication DESC,revision DESC);
CREATE FUNCTION moex456.check_chain() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE n bigint; h text;
BEGIN
 PERFORM pg_advisory_xact_lock(417,417);
 SELECT revision,digest INTO n,h FROM moex456.policy_revision WHERE series_key=NEW.series_key ORDER BY revision DESC LIMIT 1;
 IF NEW.revision<>COALESCE(n,0)+1 OR NEW.previous_sha IS DISTINCT FROM h THEN
  RAISE EXCEPTION 'stale policy revision';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER policy_chain BEFORE INSERT ON moex456.policy_revision FOR EACH ROW EXECUTE FUNCTION moex456.check_chain();
REVOKE ALL ON SCHEMA moex456 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex456 FROM PUBLIC;
REVOKE ALL ON FUNCTION moex456.check_chain() FROM PUBLIC;
COMMIT;
