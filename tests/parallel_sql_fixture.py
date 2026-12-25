"""Real PostgreSQL 19 fixture; ONLY called by isolated_pg.py on temporary cluster."""
from downloader.engine import Engine, options
from downloader.parallel import Page,commit_pages
from downloader.providers import item
from queue_sql_fixture import Synthetic
from tools.common import need

def test_parallel(repo):
    engine=Engine(repo,{})
    engine.acquire(False)
    try:
        q=engine.q
        opt=options({'providers':['moex','tbank'],'from':'2024-02-02','to':'2024-02-02'},['moex','tbank'])
        q.create(opt)
        adapters={p:Synthetic(p) for p in opt['providers']}
        for a in adapters.values():a.instrument=item('QA480','QA480','QA','shares','stock')
        batch=[]
        for p,a in adapters.items():
            t=q.claim(p);fn,weight=q.prepare(t,a)
            batch.append(Page(t,fn,weight,0))
        def fail(c):
            batch[1].commit(c)
            raise RuntimeError('deliberate transaction rollback')
        try:commit_pages(q.repo,[batch[0],Page(batch[1].task,fail,0,0)])
        except RuntimeError as e:need(str(e)=='deliberate transaction rollback','unexpected failure')
        else:raise RuntimeError('batch rollback not triggered')
        with q.repo.connect() as c:
            for b in batch:need(c.execute('SELECT state,updated_at FROM moex476.task WHERE id=%s',(b.task['id'],)).fetchone()==('running',b.task['stamp']),'partial commit')
        need(commit_pages(q.repo,batch)==2,'batch commit')
        need(commit_pages(q.repo,batch)==0,'replay guard')
        for _ in range(40):
            next_batch=[]
            for p,a in adapters.items():
                t=q.claim(p)
                if t:
                    fn,n=q.prepare(t,a)
                    next_batch.append(Page(t,fn,n,0))
            if not next_batch:break
            need(commit_pages(q.repo,next_batch)==len(next_batch),'page commit')
        else:raise RuntimeError('synthetic queue never drained')
        q.finish_if_done()
        need(q.status()['state']=='done','parallel fixture incomplete')
        print('PASS PostgreSQL 19 fenced multi-page atomic rollback, claim/replay guard, cursor progression')
    finally:engine.close()
