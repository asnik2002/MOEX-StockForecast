-- Apply once, as owner, to a dedicated DB already initialized with schema.sql (040.4.16).
-- Stop all 040.4.16 writers first. Take pg_dump before migration.
BEGIN;
CREATE SCHEMA moex417;
CREATE TABLE moex417.publication (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 tx bigint NOT NULL,
 recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
-- One logical publication per transaction. The global lock is held until COMMIT.
CREATE FUNCTION moex417.publish() RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE n bigint;
BEGIN
 PERFORM pg_advisory_xact_lock(417,417);
 n := nullif(current_setting('moex417.publication_id',true),'')::bigint;
 IF n IS NOT NULL AND NOT EXISTS(SELECT 1 FROM moex417.publication WHERE id=n AND tx=txid_current()) THEN
  RAISE EXCEPTION 'invalid publication context';
 END IF;
 IF n IS NULL THEN
  INSERT INTO moex417.publication(tx) VALUES(txid_current()) RETURNING id INTO n;
  PERFORM set_config('moex417.publication_id',n::text,true);
 END IF;
 RETURN n;
END $$;
ALTER TABLE moex416.batch ADD COLUMN publication bigint REFERENCES moex417.publication(id);
-- Legacy rows become visible at the migration boundary, not invented historic snapshots.
UPDATE moex416.batch SET publication=moex417.publish();
ALTER TABLE moex416.batch ALTER COLUMN publication SET NOT NULL;
ALTER TABLE moex416.batch ALTER COLUMN publication SET DEFAULT moex417.publish();
CREATE INDEX batch_publication ON moex416.batch(series_key,publication);
CREATE TABLE moex417.event (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 publication bigint NOT NULL DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 namespace text NOT NULL CHECK(namespace IN ('snapshot','public','news','ticks','tickstate','bulk/catalog','bulk/jobs','bulk/meta','bulk/bars','instrument')),
 logical_key text NOT NULL CHECK(length(logical_key) BETWEEN 1 AND 1200),
 series text, market_ms bigint,
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=16777216),
 digest text NOT NULL CHECK(digest ~ '^[0-9a-f]{64}$'),
 CHECK(jsonb_typeof(payload_text::jsonb)='object'),
 updated_ms bigint NOT NULL CHECK(updated_ms>=0),
 UNIQUE(publication,namespace,logical_key),
 CHECK(namespace<>'bulk/bars' OR (series IS NOT NULL AND market_ms IS NOT NULL))
);
CREATE INDEX event_latest ON moex417.event(namespace,logical_key,publication DESC);
CREATE INDEX event_bars ON moex417.event(series,market_ms,publication DESC) WHERE namespace='bulk/bars';
CREATE TABLE moex417.trade (
 publication bigint NOT NULL DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 provider text NOT NULL, market text NOT NULL, ticker text NOT NULL,
 session date NOT NULL, trade_id numeric(19,0) NOT NULL CHECK(trade_id>0),
 board text NOT NULL, trade_time text NOT NULL, price numeric NOT NULL CHECK(price>0),
 quantity bigint NOT NULL CHECK(quantity>0), payload_text text NOT NULL,
 digest text NOT NULL CHECK(digest ~ '^[0-9a-f]{64}$'),
 PRIMARY KEY(provider,market,ticker,session,trade_id)
);
CREATE INDEX trade_publication ON moex417.trade(publication);
CREATE TABLE moex417.schema_version(version int PRIMARY KEY CHECK(version=2));
INSERT INTO moex417.schema_version VALUES (2);
REVOKE ALL ON SCHEMA moex417 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex417 FROM PUBLIC;
REVOKE ALL ON FUNCTION moex417.publish() FROM PUBLIC;
COMMIT;
