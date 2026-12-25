"""Additive dividend migration. No change to existing tables, roles, or queue."""
from tools.common import *
from backup478_core import pair,read_manifest,archive_matches,fingerprint
from repository456 import PolicyRepository
from downloader.engine import Queue
from downloader.global_store import check as global_check
from mt5archive.store import check as mt5_check
from dividends.service import check
import argparse
def main():
    import psycopg
    ap=argparse.ArgumentParser();ap.add_argument('backup');a=ap.parse_args()
    p,side=pair(a.backup);manifest=read_manifest(side);archive_matches(p,manifest)
    repo=PolicyRepository(dsn(RUNTIME,password('Existing moex416_runtime password')))
    health_ok(repo.health());Queue(repo).check();global_check(repo);mt5_check(repo)
    need(input('Type UPGRADE db_moex_stockforecast: ')=='UPGRADE db_moex_stockforecast','Cancelled')
    with psycopg.connect(dsn(OWNER,password('Existing moex_owner password')),connect_timeout=5) as c:
        need(c.info.server_version//10000==19,'PostgreSQL 19 required')
        need(c.execute('SELECT current_database(),current_user').fetchone()==(DB,OWNER),'Unexpected target')
        need(c.execute('SELECT pg_try_advisory_xact_lock(476,476)').fetchone()[0],'Stop existing engine first')
        need(c.execute('SELECT pg_try_advisory_xact_lock(479,479)').fetchone()[0],'Stop dividend engine first')
        c.execute('SELECT pg_advisory_xact_lock(476,2)')
        need(not c.execute("SELECT 1 FROM moex476.task WHERE state='running'").fetchone(),'Wait for active tasks first')
        need(not c.execute("SELECT 1 FROM moex476.run WHERE state='running'").fetchone(),'Pause existing run first')
        need(not c.execute("SELECT 1 FROM moex477.run WHERE state='running'").fetchone(),'Pause MT5 run first')
        need(not c.execute("SELECT 1 FROM moex477.task WHERE state='running'").fetchone(),'Wait for MT5 tasks first')
        need(not c.execute("SELECT 1 FROM pg_namespace WHERE nspname='moex479'").fetchone(),'Dividend schema already exists; do not reapply')
        need(fingerprint(c)==manifest['tables'],'Backup differs from current database; create fresh backup after stopping')
        c.execute((ROOT/'dividends/schema.sql').read_text(encoding='utf8'))
    check(repo)
    print('PASS dividend schema 1; previous archive and queue unchanged. Release Gate BLOCKED.')
if __name__=='__main__':run(main)
