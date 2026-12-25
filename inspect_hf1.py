"""Read-only queue and disk diagnosis. No deletion or automatic migrations."""
from tools.common import *
import argparse,shutil
from repository456 import PolicyRepository
from downloader.engine import Queue
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--data-dir',type=Path,help='Actual PostgreSQL data directory (from administrator SHOW data_directory)')
    a=p.parse_args()
    repo=PolicyRepository(dsn(RUNTIME,password('Existing moex416_runtime password')));health_ok(repo.health());q=Queue(repo);q.check()
    r=q.status();show(r)
    with repo.connect() as c:
        c.execute('SET TRANSACTION READ ONLY')
        n=c.execute('SELECT pg_database_size(current_database())').fetchone()[0]
        print('SQL database bytes:',n)
        if r.get('id'):
            c.execute("SET LOCAL statement_timeout='120s'")
            rows=c.execute("""SELECT provider,count(*),count(DISTINCT (payload->'instrument'->>'ticker',payload->'instrument'->>'symbol',
            payload->'instrument'->>'board',payload->'instrument'->>'market',payload->'instrument'->>'engine'))
            FROM moex476.task WHERE run_id=%s AND kind='discover' GROUP BY provider""",(r['id'],)).fetchall()
            show({'discover_identity_counts':[dict(provider=x,task_count=t,identity_count=i,possible_duplicates=t-i) for x,t,i in rows]})
    if a.data_dir:
        need(a.data_dir.is_dir(),'specified data path not accessible')
        total,used,free=shutil.disk_usage(a.data_dir);show(dict(data_volume_total=total,data_volume_free=free,warning=free<10*1024**3))
    else:print('Database volume free space not checked: specify --data-dir with the actual server data directory.')
if __name__=='__main__':run(main)
