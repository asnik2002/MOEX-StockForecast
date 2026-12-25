"""Read-only queue diagnosis. No passwords printed; no SQL text of other sessions."""
from tools.common import *
import argparse,datetime,time
def read(c):
    c.execute('SET TRANSACTION READ ONLY')
    c.execute("SET LOCAL statement_timeout='30s'")
    run=c.execute('SELECT id,state FROM moex476.run ORDER BY created_at DESC LIMIT 1').fetchone()
    if not run:return {'run':None}
    counts=c.execute("""SELECT provider,kind,state,count(*),coalesce(sum(requests),0),coalesce(sum(rows),0),coalesce(sum(inserted),0),coalesce(sum(empty_windows),0) FROM moex476.task WHERE run_id=%s GROUP BY provider,kind,state ORDER BY provider,kind,state""",(run[0],)).fetchall()
    wait=c.execute("""SELECT wait_event_type,wait_event,count(*) FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid() AND wait_event_type IS NOT NULL GROUP BY wait_event_type,wait_event ORDER BY count(*) DESC""").fetchall()
    blocked=c.execute("""SELECT pid,pg_blocking_pids(pid),wait_event_type,wait_event FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid() AND cardinality(pg_blocking_pids(pid))>0""").fetchall()
    active=c.execute("""SELECT provider,kind,id,extract(epoch FROM now()-updated_at)::bigint,attempts FROM moex476.task WHERE run_id=%s AND state='running' ORDER BY updated_at LIMIT 50""",(run[0],)).fetchall()
    stats=c.execute("""SELECT relname,n_live_tup,n_dead_tup,last_autovacuum::text,last_autoanalyze::text FROM pg_stat_user_tables WHERE schemaname='moex476' OR (schemaname='moex417' AND relname='event') ORDER BY relname""").fetchall()
    indexes=c.execute("""SELECT schemaname,indexname FROM pg_indexes WHERE (schemaname='moex476' AND tablename='task') OR (schemaname='moex417' AND tablename='event') ORDER BY 1,2""").fetchall()
    return {'run':[str(run[0]),run[1]],'counts':[[a,b,s,*map(int,row)] for a,b,s,*row in counts],'waits':wait,'blocked':blocked,'active':active,'stats':stats,'indexes':indexes}
def main():
    import psycopg
    ap=argparse.ArgumentParser();ap.add_argument('--interval',type=int,default=60);a=ap.parse_args();need(0<=a.interval<=600,'interval 0..600')
    cfg=dsn(RUNTIME,password('moex416_runtime password'))
    def sample():
        with psycopg.connect(cfg,connect_timeout=5) as c:
            need(c.info.server_version//10000==19,'PostgreSQL 19 required');return read(c)
    start=time.monotonic();first=sample();show({'first':first,'columns':['provider','kind','state','tasks','requests','rows','inserted','empty_windows']})
    if a.interval and first['run']:
        time.sleep(a.interval);last=sample();elapsed=time.monotonic()-start;show({'second':last,'seconds':round(elapsed,1)})
        if last['run'] and first['run'][0]==last['run'][0]:
            def totals(x,p):
                y=[r for r in x['counts'] if r[0]==p];return sum(r[4] for r in y),sum(r[3] for r in y if r[2] in ('pending','running')),sum(r[6] for r in y)
            for p in sorted({r[0] for r in last['counts']}):
                a,b=totals(first,p),totals(last,p);print(p,'requests/min',round((b[0]-a[0])*60/elapsed,2),'net pending change',b[1]-a[1],'inserted delta',b[2]-a[2])
if __name__=='__main__':run(main)
