"""Additive migration, requires stopped bridge and verified HF2 backup of current state."""
from tools.common import *
from downloader.engine import Queue,PROVIDERS
from downloader.global_store import check
from repository456 import PolicyRepository
import argparse
def main():
    import psycopg
    from psycopg import sql
    from pgarchive.backup477 import pair,read_manifest,archive_matches,fingerprint
    ap=argparse.ArgumentParser();ap.add_argument('backup');a=ap.parse_args()
    p,side=pair(a.backup);manifest=read_manifest(side);archive_matches(p,manifest)
    repo=PolicyRepository(dsn(RUNTIME,password('Existing moex416_runtime password')))
    health_ok(repo.health());Queue(repo).check()
    need(input('Type UPGRADE db_moex_stockforecast: ')=='UPGRADE db_moex_stockforecast','Cancelled')
    with psycopg.connect(dsn(OWNER,password('Existing moex_owner password')),connect_timeout=5) as c:
        need(c.info.server_version//10000==19,'PostgreSQL 19 required')
        need(c.execute('SELECT current_database(),current_user').fetchone()==(DB,OWNER),'Unexpected target')
        need(c.execute('SELECT pg_try_advisory_xact_lock(476,476)').fetchone()[0],'Stop existing engine first')
        c.execute('SELECT pg_advisory_xact_lock(476,2)')
        if c.execute("SELECT to_regclass('moex478.version')").fetchone()[0]:
            need(c.execute('SELECT version FROM moex478.version').fetchall()==[(1,)],'Unexpected version')
        else:
            need(not c.execute("SELECT 1 FROM moex476.run WHERE state='running'").fetchone(),'Pause existing run first')
            need(not c.execute("SELECT 1 FROM moex476.task WHERE state='running'").fetchone(),'Wait for active tasks first')
            need(fingerprint(c)==manifest['tables'],'Backup differs from current data; create a fresh HF2 backup after stopping')
            constraint=c.execute("""SELECT conname,pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid='moex476.task'::regclass AND contype='c' AND conname='task_provider_check'""").fetchone()
            need(constraint and set(__import__('re').findall(r"'([a-z]+)'",constraint[1]))=={'moex','alor','finam','tbank'},'Unexpected original provider constraint')
            c.execute(sql.SQL('ALTER TABLE moex476.task DROP CONSTRAINT {}').format(sql.Identifier(constraint[0])))
            c.execute(sql.SQL('ALTER TABLE moex476.task ADD CONSTRAINT task_provider_check CHECK (provider IN ({}))').format(sql.SQL(',').join(map(sql.Literal,PROVIDERS))))
            c.execute("""CREATE SCHEMA moex478; REVOKE ALL ON SCHEMA moex478 FROM PUBLIC;
            CREATE TABLE moex478.version(version int PRIMARY KEY CHECK(version=1));
            INSERT INTO moex478.version VALUES(1);
            CREATE TABLE moex478.observation(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
              provider text NOT NULL,symbol text NOT NULL,record_key text NOT NULL,period text NOT NULL,
              digest text NOT NULL CHECK(digest ~ '^[a-f0-9]{64}$'),payload jsonb NOT NULL,received_at timestamptz NOT NULL DEFAULT now(),
              UNIQUE(provider,symbol,record_key,digest));
            CREATE INDEX obs_read ON moex478.observation(provider,symbol,id);
            CREATE TABLE moex478.scan_window(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
              provider text NOT NULL,symbol text NOT NULL,lo bigint NOT NULL CHECK(lo>=0),
              hi bigint NOT NULL CHECK(hi>=lo),rows int NOT NULL CHECK(rows>=0),
              checked_at timestamptz NOT NULL DEFAULT now());
            CREATE INDEX global_scan_lookup ON moex478.scan_window(provider,symbol,lo,hi);
            GRANT USAGE ON SCHEMA moex478 TO moex416_runtime;
            GRANT SELECT ON moex478.version TO moex416_runtime;
            GRANT SELECT,INSERT ON moex478.observation,moex478.scan_window TO moex416_runtime;
            GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA moex478 TO moex416_runtime;""")
    check(repo)
    print('PASS: existing queue and archive untouched; global schema 1. Release Gate BLOCKED.')
if __name__=='__main__':run(main)
