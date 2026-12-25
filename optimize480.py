"""Optional queue-only index maintenance. Run only after backup and stopped/paused engine."""
from tools.common import *
def main():
    import psycopg
    from repository456 import PolicyRepository
    from downloader.engine import Queue
    repo=PolicyRepository(dsn(RUNTIME,password('Existing moex416_runtime password')))
    health_ok(repo.health());Queue(repo).check()
    print('Optional: three partial queue indexes. Extra disk/WAL and update cost; not a guaranteed speedup.')
    need(input('Type INDEX480 db_moex_stockforecast after verified backup: ')=='INDEX480 db_moex_stockforecast','Cancelled')
    with psycopg.connect(dsn(OWNER,password('Existing moex_owner password')),connect_timeout=5) as c:
        need(c.info.server_version//10000==19,'PostgreSQL 19 required')
        need(c.execute('SELECT current_database(),current_user').fetchone()==(DB,OWNER),'Unexpected target')
        need(c.execute('SELECT pg_try_advisory_xact_lock(476,476)').fetchone()[0],'Stop existing engine first')
        c.execute('SELECT pg_advisory_xact_lock(476,2)')
        need(not c.execute("SELECT 1 FROM moex476.run WHERE state='running' LIMIT 1").fetchone(),'Pause existing run first')
        # Recovery of old running tasks belongs to fenced engine, not maintenance.
        need(not c.execute("SELECT 1 FROM moex476.task WHERE state='running' LIMIT 1").fetchone(),'Wait until active tasks finish')
        c.execute("SET LOCAL lock_timeout='10s'")
        c.execute("SET LOCAL statement_timeout='15min'")
        c.execute("CREATE INDEX IF NOT EXISTS hf480_claim_d1 ON moex476.task(run_id,provider,id) WHERE state='pending' AND kind='history' AND priority=0")
        c.execute("CREATE INDEX IF NOT EXISTS hf480_claim_history ON moex476.task(run_id,provider,priority,id) WHERE state='pending' AND kind='history' AND priority>0")
        c.execute("CREATE INDEX IF NOT EXISTS hf480_claim_catalog ON moex476.task(run_id,provider,kind,priority,id) WHERE state='pending' AND kind IN ('catalog','discover')")
        c.execute("ANALYZE moex476.task")
    print('PASS optional indexes; existing data and queue unchanged. Compare measurements before/after.')
if __name__=='__main__':run(main)
