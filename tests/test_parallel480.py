"""Offline fixtures for actual prepare, pacer and batch commit code."""
import copy
import sys
import threading
import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from downloader.parallel import Pacer, Deferred, Page, commit_pages, ParallelEngine
from downloader.engine import Queue
from downloader.providers import ProviderError, item, frame, D

class Repo:
    def __init__(self,stamps=(1,2)):
        self.rows={i:('running',i) for i in stamps}
        self.events=[]
        self.lock=threading.Lock()
        self.commits=0
        self.ambiguous=False
    @contextmanager
    def connect(self):
        with self.lock:
            before=copy.deepcopy((self.rows,self.events))
            try:yield self
            except BaseException:
                self.rows,self.events=before
                raise
            else:
                self.commits+=1
                if self.ambiguous:
                    self.ambiguous=False
                    raise ConnectionError('committed, response lost')
    def execute(self,sql,args):
        assert 'FOR UPDATE' in sql
        return SimpleNamespace(fetchone=lambda:self.rows.get(args[0]))

def page(i,stamp=None,fail=False):
    def commit(c):
        c.events.append(i)
        c.rows[i]=('pending',i+100)
        if fail:raise RuntimeError('fixture failure')
    return Page(dict(id=i,stamp=i if stamp is None else stamp),commit,1,0.)

class Parallel(unittest.TestCase):
    def test_batch_one_transaction(self):
        r=Repo()
        self.assertEqual(commit_pages(r,[page(1),page(2)]),2)
        self.assertEqual((r.commits,r.events),(1,[1,2]))
    def test_batch_atomic_failure(self):
        r=Repo()
        with self.assertRaises(RuntimeError):commit_pages(r,[page(1),page(2,fail=True)])
        self.assertEqual(r.events,[])
        self.assertEqual(r.rows,{1:('running',1),2:('running',2)})
    def test_ambiguous_commit_no_duplicate(self):
        r=Repo()
        r.ambiguous=True
        with self.assertRaises(ConnectionError):commit_pages(r,[page(1),page(2)])
        self.assertEqual(commit_pages(r,[page(1),page(2)]),0)
        self.assertEqual(r.events,[1,2])
    def test_reclaimed_running_stamp(self):
        r=Repo()
        self.assertEqual(commit_pages(r,[page(1,stamp=99),page(2)]),1)
        self.assertEqual(r.events,[2])
    def test_shared_pacing_and_concurrency(self):
        p=Pacer(.018,2)
        starts=[]
        maximum=[0]
        lock=threading.Lock()
        def work():
            p.enter()
            with lock:
                starts.append(time.monotonic())
                maximum[0]=max(maximum[0],p.active)
            time.sleep(.06)
            p.leave()
        ts=[threading.Thread(target=work) for _ in range(6)]
        for t in ts:t.start()
        for t in ts:t.join()
        self.assertEqual(maximum[0],2)
        self.assertTrue(all(b-a>=.015 for a,b in zip(sorted(starts),sorted(starts)[1:])))
        self.assertEqual(p.status()['active'],0)
    def test_retry_after_shared_no_request(self):
        p=Pacer(.001,4)
        p.enter()
        p.leave(ProviderError('HTTP 429',429,90))
        with self.assertRaises(Deferred):p.enter()
        self.assertEqual(p.status()['http_starts'],1)
        self.assertEqual(p.status()['effective_http'],1)
        self.assertGreaterEqual(p.status()['cooldown_seconds'],89)
    def test_adaptive_recovers(self):
        p=Pacer(.001,2)
        p.enter();p.leave(ProviderError('network timeout'))
        self.assertEqual(p.limit,1)
        for _ in range(20):p.enter();p.leave()
        self.assertEqual(p.limit,2)
        self.assertGreaterEqual(p.delay,p.floor)
    def test_prepare_frozen_request_and_hint(self):
        class Q(Queue):
            def advance(self,c,t,a,p,start,end,rows,added,requests,record_coverage,cached):
                c.append((requests,a.next_hint,rows))
        q=Q(None)
        class A:
            id='alor'
            net=SimpleNamespace(count=10)
            next_hint=None
            def page(self,*args):
                self.net.count+=1
                self.next_hint=5
                return [],0,False,False
        a=A()
        x=item('SBER','SBER','TQBR','MOEX')
        t={'kind':'history','payload':{'instrument':x,'frame':frame('M1','60',D,1,D,'fixture'),'cursor':1,'offset':0,'earliest':None},'options':{'lo':1,'hi':D,'exhaustive':False,'incremental':True}}
        class Read:
            @contextmanager
            def connect(self):yield None
            def lock(self,c):pass
        q.repo=Read()
        commit,weight=q.prepare(t,a)
        a.net.count=50;a.next_hint=999
        seen=[];commit(seen)
        self.assertEqual(seen,[(1,5,[])])
        self.assertEqual(weight,0)
    def test_prepare_catalog_no_sql_until_commit(self):
        a=SimpleNamespace(id='alor',net=SimpleNamespace(count=0),plan=lambda:['MOEX','SPBX'])
        class Q(Queue):
            def add(self,c,*args):c.append(args)
            def save(self,c,t,p,requests,done):c.append(('save',done))
        q=Q(None)
        t={'kind':'catalog','run':'fixture','payload':{'root':True},'options':{'lo':0,'hi':D}}
        commit,weight=q.prepare(t,a)
        self.assertEqual(weight,2)
        out=[];commit(out)
        self.assertEqual(len(out),3)
    def test_real_pipeline_threads(self):
        r=Repo(range(12))
        class Q:
            repo=r
            todo={'finam':list(range(0,6)),'tbank':list(range(6,12))}
            def claim(self,p):
                with r.lock:
                    if not self.todo[p]:return None
                    i=self.todo[p].pop(0)
                    return dict(id=i,stamp=i,kind='history')
            def prepare(self,t,a):
                time.sleep(.025)
                a.net.count+=1
                return page(t['id']).commit,1
            def finish_if_done(self):pass
        adapters={p:SimpleNamespace(id=p,net=SimpleNamespace(count=0)) for p in ('finam','tbank')}
        engine=ParallelEngine(r,adapters,batch_pages=4,slots=4)
        engine.q=Q()
        try:
            engine.launch()
            deadline=time.monotonic()+5
            while len(r.events)<12 and time.monotonic()<deadline:time.sleep(.02)
            self.assertEqual(sorted(r.events),list(range(12)))
            self.assertLess(r.commits,12)
            self.assertFalse(engine.blocked)
        finally:engine.close()
        self.assertFalse(any(t.is_alive() for t in engine.threads))
    def test_bounds(self):
        with self.assertRaises(ValueError):ParallelEngine(None,{},workers=5)
        with self.assertRaises(ValueError):ParallelEngine(None,{},batch_pages=9)

if __name__=='__main__':unittest.main()
