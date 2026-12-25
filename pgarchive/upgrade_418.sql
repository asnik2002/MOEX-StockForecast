-- Owner only. Stop previous writers. Apply to a backed-up TEST copy of schema 417.
BEGIN;
SELECT pg_advisory_xact_lock(417,417);
CREATE SCHEMA moex418;
CREATE TABLE moex418.schema_version(version int PRIMARY KEY CHECK(version=3));
INSERT INTO moex418.schema_version VALUES (3);
CREATE TABLE moex418.reference (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 publication bigint NOT NULL DEFAULT moex417.publish() REFERENCES moex417.publication(id),
 kind text NOT NULL CHECK(kind IN ('security','series_link','corporate_action')),
 logical_key text NOT NULL CHECK(length(logical_key)=64),
 isin text NOT NULL CHECK(isin ~ '^[A-Z]{2}[A-Z0-9]{9}[0-9]$'),
 payload_text text NOT NULL CHECK(octet_length(payload_text)<=65536),
 digest text NOT NULL CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex')),
 CHECK(jsonb_typeof(payload_text::jsonb)='object'),
 CHECK((payload_text::jsonb)->>'isin'=isin),
 UNIQUE(publication,kind,logical_key)
);
CREATE INDEX reference_latest ON moex418.reference(kind,logical_key,publication DESC);
CREATE INDEX reference_isin ON moex418.reference(kind,isin,logical_key,publication DESC);
-- Validate all old rows before allowing the new schema version to commit.
ALTER TABLE moex417.event ADD CONSTRAINT event_digest_418 CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex'));
ALTER TABLE moex417.trade ADD CONSTRAINT trade_digest_418 CHECK(digest=encode(sha256(convert_to(payload_text,'UTF8')),'hex'));
ALTER TABLE moex417.trade ADD CONSTRAINT trade_payload_identity_418 CHECK(
 jsonb_typeof(payload_text::jsonb)='object' AND (payload_text::jsonb) ?& ARRAY['id','board','time','price','quantity']
 AND (payload_text::jsonb)->>'id'=trade_id::text AND (payload_text::jsonb)->>'board'=board
 AND (payload_text::jsonb)->>'time'=trade_time AND ((payload_text::jsonb)->>'price')::numeric=price
 AND ((payload_text::jsonb)->>'quantity')::bigint=quantity
);
CREATE INDEX bulk_metadata_lookup_418 ON moex417.event (((payload_text::jsonb)->>'id'),((payload_text::jsonb)->>'ticker'),logical_key,publication DESC) WHERE namespace='bulk/meta';
REVOKE ALL ON SCHEMA moex418 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex418 FROM PUBLIC;
COMMIT;
