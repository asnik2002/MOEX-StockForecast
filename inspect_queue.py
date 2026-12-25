"""Read-only diagnostic of running/latest queue; no secrets or data modification."""
from tools.common import *
from repository456 import PolicyRepository
from downloader.engine import Queue
def main():
    repo=PolicyRepository(dsn(RUNTIME,password('Existing moex416_runtime password')))
    health_ok(repo.health());q=Queue(repo);q.check()
    show(q.status())
    with repo.connect() as c:
        c.execute('SET TRANSACTION READ ONLY')
        r=q.latest(c)
        if r:
            rid=r[0]
            data=c.execute("""SELECT provider,kind,state,priority,count(*) FROM moex476.task
                  WHERE run_id=%s GROUP BY provider,kind,state,priority ORDER BY provider,kind,priority,state""",(rid,)).fetchall()
            show({'task_priority_counts':data})
            cats=c.execute("""SELECT provider,payload->>'group',payload->>'historic',payload->>'offset',state,
                    requests,payload->>'catalog_seen',payload->>'catalog_new',error
                    FROM moex476.task WHERE run_id=%s AND kind='catalog'
                    ORDER BY provider,id LIMIT 200""",(rid,)).fetchall()
            show({'catalog_lanes':cats})
            instruments=c.execute("""SELECT provider,count(*),count(DISTINCT (payload->'instrument'->>'ticker',
                      payload->'instrument'->>'symbol',payload->'instrument'->>'board',
                      payload->'instrument'->>'market',payload->'instrument'->>'engine'))
                FROM moex476.task WHERE run_id=%s AND kind='discover' GROUP BY provider""",(rid,)).fetchall()
            show({'catalog_tasks_vs_distinct_identity':instruments})
        show({'database_size_bytes':c.execute('SELECT pg_database_size(current_database())').fetchone()[0],
              'bulk_bar_revisions':c.execute("SELECT count(*) FROM moex417.event WHERE namespace='bulk/bars'").fetchone()[0],
              'queue':c.execute('SELECT count(*) FROM moex476.task').fetchone()[0]})
if __name__=='__main__':run(main)
