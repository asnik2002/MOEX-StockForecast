-- Optional, isolated derived cache only. Execute as moex_owner after review.
BEGIN;
CREATE SCHEMA IF NOT EXISTS moex482_chart AUTHORIZATION moex_owner;
REVOKE ALL ON SCHEMA moex482_chart FROM PUBLIC;
CREATE TABLE IF NOT EXISTS moex482_chart.aggregate_cache (
    slot smallint PRIMARY KEY CHECK (slot>=0 AND slot<128),
    cache_key text NOT NULL CHECK (cache_key ~ '^[0-9a-f]{64}$'),
    -- Latest source-range revision, not the global snapshot marker.
    publication bigint NOT NULL CHECK (publication>=0),
    body text NOT NULL CHECK (octet_length(body)<=1048576),
    checksum text NOT NULL CHECK (checksum ~ '^[0-9a-f]{64}$')
);
REVOKE ALL ON moex482_chart.aggregate_cache FROM PUBLIC, moex416_runtime;
GRANT USAGE ON SCHEMA moex482_chart TO moex416_runtime;
GRANT SELECT,INSERT,UPDATE ON moex482_chart.aggregate_cache TO moex416_runtime;
COMMIT;
