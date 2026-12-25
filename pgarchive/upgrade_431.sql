BEGIN;
SELECT pg_advisory_xact_lock(417,417);
DO $$
BEGIN
 IF (SELECT array_agg(version ORDER BY version) FROM moex430.schema_version) IS DISTINCT FROM ARRAY[12] THEN
  RAISE EXCEPTION 'Schema 12 is required before schema 13';
 END IF;
END $$;
CREATE SCHEMA moex431;
CREATE TABLE moex431.schema_version(version int PRIMARY KEY CHECK(version=13));
INSERT INTO moex431.schema_version VALUES(13);
CREATE FUNCTION moex431.valid_amortization(v jsonb) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE STRICT SET search_path = pg_catalog AS $$
DECLARE
 keys text[] := ARRAY['id','at','sequence','currency','type','evidenceId','isin','actionId','entitledQuantity','perShare','tax','basisFraction'];
 k text;
BEGIN
 IF v->>'type' IS DISTINCT FROM 'BOND_AMORTIZATION' THEN RETURN TRUE; END IF;
 IF jsonb_typeof(v) IS DISTINCT FROM 'object' OR NOT (v ?& keys) OR (v - keys) <> '{}'::jsonb THEN RETURN FALSE; END IF;
 IF jsonb_typeof(v->'isin') IS DISTINCT FROM 'string' OR (v->>'isin') !~ '^[A-Z]{2}[A-Z0-9]{9}[0-9]$'
    OR jsonb_typeof(v->'actionId') IS DISTINCT FROM 'string' OR (v->>'actionId') !~ '^[A-Za-z0-9_.:-]{1,80}$' THEN RETURN FALSE; END IF;
 FOREACH k IN ARRAY ARRAY['entitledQuantity','perShare','tax','basisFraction'] LOOP
  IF jsonb_typeof(v->k) IS DISTINCT FROM 'string' OR (v->>k) !~ '^(0|[1-9][0-9]{0,17})([.][0-9]{1,8})?$' THEN RETURN FALSE; END IF;
 END LOOP;
 RETURN (v->>'entitledQuantity')::numeric>0 AND (v->>'perShare')::numeric>0 AND (v->>'basisFraction')::numeric<=1;
END $$;
ALTER TABLE moex422.event ADD CONSTRAINT event431_amortization_shape CHECK (moex431.valid_amortization(payload_text::jsonb) IS TRUE);
REVOKE ALL ON SCHEMA moex431 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex431 FROM PUBLIC;
REVOKE ALL ON FUNCTION moex431.valid_amortization(jsonb) FROM PUBLIC;
COMMIT;
