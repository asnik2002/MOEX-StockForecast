"""Optional queue-only performance index; stop worker before executing."""
from tools.common import *
def main():
    import psycopg
    from repository456 import PolicyRepository
    from downloader.engine import Queue
    runtime=password('Existing moex416_runtime password')
    repo=PolicyRepository(dsn(RUNTIME,runtime));health_ok(repo.health());Queue(repo).check()
    if input('Type INDEX db_moex_stockforecast: ')!='INDEX db_moex_stockforecast':raise RuntimeError('Cancelled')
    with psycopg.connect(dsn(OWNER,password('Existing moex_owner password')),connect_timeout=5) as c:
        need(c.info.server_version//10000==19,'PostgreSQL 19 required')
        need(c.execute('SELECT current_database(),current_user').fetchone()==(DB,OWNER),'Unexpected target')
        need(c.execute('SELECT pg_try_advisory_xact_lock(476,476)').fetchone()[0],'Stop existing engine first')
        c.execute("CREATE INDEX IF NOT EXISTS claim_task_hf1 ON moex476.task(run_id,provider,kind,priority,id) WHERE state='pending'")
        c.execute("CREATE INDEX IF NOT EXISTS hf2_task_errors ON moex476.task(run_id,updated_at DESC) WHERE error IS NOT NULL")
        c.execute("CREATE INDEX IF NOT EXISTS hf2_task_running ON moex476.task(provider,run_id) WHERE state='running'")
        c.execute("ANALYZE moex476.task")
    print('PASS: queue index ready. No archive records removed or changed.')
if __name__=='__main__':run(main)
