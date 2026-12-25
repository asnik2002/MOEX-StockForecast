BEGIN;
SELECT pg_advisory_xact_lock(417,417);
DO $$
BEGIN
 IF (SELECT array_agg(version ORDER BY version) FROM moex426.schema_version) IS DISTINCT FROM ARRAY[11] THEN
  RAISE EXCEPTION 'Schema 11 is required before schema 12';
 END IF;
END $$;
CREATE SCHEMA moex430;
CREATE TABLE moex430.schema_version(version int PRIMARY KEY CHECK(version=12));
INSERT INTO moex430.schema_version VALUES(12);

-- Preserve the existing event table, event identity and prior publications.
-- This is a structural DB constraint; time, holdings and payment rules are replayed by the bridge.
CREATE FUNCTION moex430.valid_bond_event(v jsonb) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE STRICT SET search_path = pg_catalog AS $$
DECLARE
 base text[] := ARRAY['id','at','sequence','currency','type','evidenceId'];
 extra text[];
 nums text[];
 k text;
BEGIN
 CASE v->>'type'
  WHEN 'COUPON_ENTITLEMENT' THEN
   extra := ARRAY['isin','paymentDate','entitledQuantity','perShare'];
   nums := ARRAY['entitledQuantity','perShare'];
  WHEN 'COUPON_PAY' THEN
   extra := ARRAY['entitlementId','gross','tax'];
   nums := ARRAY['gross','tax'];
  WHEN 'REDEMPTION' THEN
   extra := ARRAY['isin','actionId','quantity','perShare','tax'];
   nums := ARRAY['quantity','perShare','tax'];
  ELSE RETURN TRUE;
 END CASE;
 IF jsonb_typeof(v) IS DISTINCT FROM 'object' OR NOT (v ?& (base||extra))
    OR (v - (base||extra)) <> '{}'::jsonb THEN RETURN FALSE; END IF;
 FOREACH k IN ARRAY extra LOOP
  IF jsonb_typeof(v->k) IS DISTINCT FROM 'string' THEN RETURN FALSE; END IF;
 END LOOP;
 FOREACH k IN ARRAY nums LOOP
  IF (v->>k) !~ '^(0|[1-9][0-9]{0,17})([.][0-9]{1,8})?$' THEN RETURN FALSE; END IF;
  IF k IN ('perShare','entitledQuantity','quantity') AND (v->>k)::numeric<=0 THEN RETURN FALSE; END IF;
 END LOOP;
 RETURN TRUE;
END $$;
ALTER TABLE moex422.event ADD CONSTRAINT event430_bond_shape CHECK (moex430.valid_bond_event(payload_text::jsonb) IS TRUE);
REVOKE ALL ON SCHEMA moex430 FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA moex430 FROM PUBLIC;
REVOKE ALL ON FUNCTION moex430.valid_bond_event(jsonb) FROM PUBLIC;
COMMIT;
