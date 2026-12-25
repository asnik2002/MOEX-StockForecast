"""One-time repair for unfinished HF1 run: re-discover completed Alor/TBank instruments.
No task/cursor deletion; missing prefix tasks are added by 477 engine."""
from tools.common import *
from repository456 import PolicyRepository
from downloader.engine import Queue,jsonb
from mt5archive.store import check
def main():
    repo=PolicyRepository(dsn(RUNTIME,password('Existing moex416_runtime password')));health_ok(repo.health());Queue(repo).check();check(repo)
    with repo.connect() as c:
        need(c.execute('SELECT pg_try_advisory_xact_lock(476,476)').fetchone()[0],'Stop running engine first')
        r=c.execute("SELECT id::text,state FROM moex476.run WHERE state IN ('running','paused')").fetchone()
        if not r:print('No unfinished HF1 run. Future runs use independent timeframes.');return
        need(r[1]=='paused','Pause HF1 run first')
        rid=r[0]
        if c.execute('SELECT 1 FROM moex477.repair WHERE run_id=%s',(rid,)).fetchone():print('Already repaired; no changes');return
        n=c.execute("SELECT count(*) FROM moex476.task WHERE run_id=%s AND provider IN ('alor','tbank') AND kind='discover' AND state='done'",(rid,)).fetchone()[0]
        print('Completed discovery tasks to revisit:',n)
        need(input('Type REPAIR ACTIVE QUEUE: ')=='REPAIR ACTIVE QUEUE','Cancelled')
        c.execute("""UPDATE moex476.task SET state='pending',attempts=0,error=NULL,available_at=now(),updated_at=now()
            WHERE run_id=%s AND provider IN ('alor','tbank') AND kind='discover' AND state='done'""",(rid,))
        c.execute('INSERT INTO moex477.repair(run_id,details) VALUES(%s,%s)',(rid,jsonb({'rediscover':n,'policy':'independent frames; historical cursors preserved'})))
    print('PASS: existing history tasks unchanged; resume old queue in 477')
if __name__=='__main__':run(main)
