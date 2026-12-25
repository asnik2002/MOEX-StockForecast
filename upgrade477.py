"""Add MT5 schema only; preserve archive and existing queue."""
from tools.common import *
import psycopg
from repository456 import PolicyRepository
from downloader.engine import Queue
from mt5archive.store import check
def main():
    rt=password('Existing moex416_runtime password');repo=PolicyRepository(dsn(RUNTIME,rt));health_ok(repo.health());Queue(repo).check()
    own=password('Existing moex_owner password')
    need(input('Type UPGRADE db_moex_stockforecast: ')=='UPGRADE db_moex_stockforecast','Cancelled')
    with psycopg.connect(dsn(OWNER,own),connect_timeout=5) as c:
        need(c.info.server_version//10000==19,'PostgreSQL 19 required')
        need(c.execute('SELECT current_database(),current_user').fetchone()==(DB,OWNER),'Wrong database or owner')
        need(c.execute('SELECT pg_try_advisory_xact_lock(476,476)').fetchone()[0],'Stop HF1 engine first')
        if c.execute("SELECT to_regnamespace('moex477')").fetchone()[0] is None:c.execute((ROOT/'mt5archive/schema.sql').read_text(encoding='utf8'),prepare=False)
        else:need(c.execute('SELECT version FROM moex477.version').fetchall()==[(1,)],'Existing schema mismatch')
    check(repo);print('PASS: archive16, HF1 queue1 and MT5 schema1. Release Gate BLOCKED.')
if __name__=='__main__':run(main)
