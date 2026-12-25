"""Optional lookup index; stop server first. No archive/queue record writes."""
from tools.common import *
def main():
    import psycopg
    from repository456 import PolicyRepository
    from downloader.engine import Queue
    repo=PolicyRepository(dsn(RUNTIME,password('Existing moex416_runtime password')))
    health_ok(repo.health());Queue(repo).check()
    need(input('Type INDEX db_moex_stockforecast: ')=='INDEX db_moex_stockforecast','Cancelled')
    with psycopg.connect(dsn(OWNER,password('Existing moex_owner password')),connect_timeout=5) as c:
        need(c.info.server_version//10000==19,'PostgreSQL 19 required')
        need(c.execute('SELECT current_database(),current_user').fetchone()==(DB,OWNER),'Unexpected target')
        need(c.execute('SELECT pg_try_advisory_xact_lock(476,476)').fetchone()[0],'Stop engine first')
        need(c.execute('SELECT pg_try_advisory_xact_lock(479,479)').fetchone()[0],'Stop dividend engine first')
        need(not c.execute("SELECT 1 FROM moex476.task WHERE state='running' LIMIT 1").fetchone(),'Wait for tasks')
        need(not c.execute("SELECT 1 FROM moex477.run WHERE state='running' LIMIT 1").fetchone(),'Stop MT5 queue')
        c.execute("SET LOCAL lock_timeout='5s'")
        c.execute("SET LOCAL statement_timeout='10min'")
        c.execute("""CREATE INDEX IF NOT EXISTS chart479_bulk_meta_lookup ON moex417.event
          (((payload_text::jsonb)->>'id'),((payload_text::jsonb)->>'ticker'),logical_key,publication DESC)
          WHERE namespace='bulk/meta'""")
    print('PASS optional lookup index. No archive records modified. Release Gate BLOCKED.')
if __name__=='__main__':run(main)
