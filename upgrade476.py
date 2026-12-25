"""Install isolated queue schema; no alteration of market tables."""
from tools.common import *
import psycopg
from repository456 import PolicyRepository
def main():
    rt=password('Existing moex416_runtime password')
    health_ok(PolicyRepository(dsn(RUNTIME,rt)).health())
    owner=password('Existing moex_owner password')
    need(input('Type UPGRADE db_moex_stockforecast: ')=='UPGRADE db_moex_stockforecast','Cancelled')
    with psycopg.connect(dsn(OWNER,owner),connect_timeout=5) as c:
        need(c.info.server_version//10000==19,'PostgreSQL 19 required')
        need(c.execute('SELECT current_database(),current_user').fetchone()==(DB,OWNER),'Incorrect database/role')
        c.execute('SELECT pg_advisory_xact_lock(476,1)')
        found=c.execute("SELECT to_regnamespace('moex476')").fetchone()[0]
        if found:need(c.execute('SELECT version FROM moex476.version').fetchall()==[(1,)],'Existing schema differs; stop')
        else:c.execute((ROOT/'downloader/schema.sql').read_text(),prepare=False)
    from downloader.engine import Queue
    Queue(PolicyRepository(dsn(RUNTIME,rt))).check()
    print('PASS schema 16 unchanged; background queue schema 1 available.')
if __name__=='__main__':run(main)
