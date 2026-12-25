import sys,unittest,threading,time,logging
from pathlib import Path
from types import SimpleNamespace as O
from unittest.mock import patch
from urllib.error import HTTPError
from email.utils import formatdate
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from downloader.stability import FencedRepository,LeaseLost,transient,Samples,describe,DiskGuard
from downloader.engine import Engine,Queue
from downloader.providers import Transport,ProviderError,retry_seconds
class OperationalError(Exception):pass
class Fault(Exception):
    def __init__(self,state):self.sqlstate=state
class Result:
    def __init__(self,x=None):self.x=x
    def fetchone(self):return self.x
class Conn:
    def __init__(self,owned):self.owned=owned;self.calls=[]
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def execute(self,sql,args=()):
        self.calls.append((sql,args));return Result((self.owned,))
class Repo:
    def __init__(self,owned=True):self.c=Conn(owned)
    def connect(self):return self.c
class Tests(unittest.TestCase):
    def engine(self):
        with patch('downloader.engine.logger',return_value=logging.getLogger('fixture-hf1')):
            e=Engine(Repo(),{})
            e.provider_gates['moex']=threading.Lock()
        e.wait=lambda s:None
        return e
    def test_transient_codes(self):
        for s in ('08006','40P01','55P03','57014','57P01'):self.assertTrue(transient(Fault(s)))
        for s in ('23514','42501','53100'):self.assertFalse(transient(Fault(s)))
        self.assertTrue(transient(OperationalError('secret')))
        self.assertNotIn('secret',str(describe(OperationalError('secret'))))
    def test_fence_rejects_lost_lease(self):
        r=Repo(False)
        with self.assertRaises(LeaseLost):
            with FencedRepository(r,(42,'timestamp')).connect():self.fail('stale write allowed')
        self.assertIn('pg_advisory_xact_lock_shared',r.c.calls[0][0])
        self.assertEqual(r.c.calls[1][1],(42,'timestamp'))
    def test_fence_allows_owned_lease(self):
        with FencedRepository(Repo(True),(42,'timestamp')).connect() as c:self.assertTrue(c.owned)
    def test_recover_one_preserves_other_tasks(self):
        e=self.engine();q=O(repo=Repo())
        e.recover_one(q,'moex');sql,args=q.repo.c.calls[-1]
        self.assertIn("WHERE provider=%s AND state='running'",sql)
        self.assertEqual(args,('moex',));self.assertNotIn('payload=',sql)
    def test_uncertain_commit_recover_without_fail(self):
        e=self.engine();events=[];a=O(id='moex',net=O(count=0,cool_until=0))
        class Q:
            def claim(self,p):
                events.append('claim')
                if events.count('claim')>1:e.stop.set();return None
                return {'kind':'history'}
            def step(self,*args):events.append('step');raise OperationalError('credential should not be logged')
            def fail(self,*args):raise AssertionError('uncertain transaction blindly marked failed')
            def finish_if_done(self):pass
        e.recover_one=lambda q,p:events.append('recover')
        e.worker(a,Q())
        self.assertEqual(events,['claim','step','recover','claim'])
    def test_permanent_failure_does_not_stop_other_workers(self):
        e=self.engine()
        class Q:
            def claim(self,p):raise Fault('42501')
        e.worker(O(id='moex',net=O(cool_until=0)),Q())
        self.assertEqual(e.health['moex']['state'],'blocked')
        self.assertFalse(e.stop.is_set());self.assertFalse(e.generation.is_set())
    def test_lease_lost_requests_generation_recovery(self):
        e=self.engine()
        class Q:
            def claim(self,p):raise LeaseLost('old')
        e.worker(O(id='moex',net=O(cool_until=0)),Q())
        self.assertTrue(e.generation.is_set());self.assertFalse(e.stop.is_set())
    def test_retry_after_header(self):
        self.assertEqual(retry_seconds('120'),120)
        self.assertGreaterEqual(retry_seconds(formatdate(1120,usegmt=True),1000),120)
    def test_provider_wide_cooldown(self):
        n=Transport('alor')
        n.opener=O(open=lambda *a,**k:(_ for _ in ()).throw(HTTPError('https://api.alor.ru',429,'limit',{'Retry-After':'120'},None)))
        with self.assertRaises(ProviderError):n.call('history')
        self.assertGreaterEqual(n.cool_until-time.monotonic(),119)
        count=n.count
        with self.assertRaises(ProviderError):n.call('Securities')
        self.assertEqual(n.count,count)
        e=self.engine();e.wait=lambda s:e.stop.set()
        e.worker(O(id='alor',net=n),O())
        self.assertEqual(e.health['alor']['state'],'rate_limited')
    def test_rates_eta_no_false_estimate_during_discovery(self):
        s=Samples()
        def r(req,pending,kind):return {'id':'a','state':'running','stats':[dict(kind=kind,state='pending',requests=req,tasks=pending)]}
        s.update(r(10,100,'discover'),0)
        self.assertEqual(s.update(r(70,90,'discover'),60)['requests_per_min']['1'],60)
        self.assertIsNone(s.update(r(310,80,'discover'),300)['eta_seconds_estimate'])
        self.assertIsNotNone(s.update(r(370,70,'history'),360)['eta_seconds_estimate'])
        self.assertIsNone(s.update({**r(1,100,'history'),'id':'b'},370)['requests_per_min']['1'])
    def test_low_disk_waits_without_claim(self):
        e=self.engine();e.disk=O(status=lambda:{'state':'low'});e.wait=lambda s:e.stop.set()
        e.worker(O(id='moex',net=O()),O())
        self.assertEqual(e.health['moex']['state'],'waiting_disk')
        self.assertEqual(DiskGuard().status()['state'],'not_configured')
    def test_stale_state_safe_on_db_outage(self):
        e=self.engine();e.raw=O(status=lambda:(_ for _ in ()).throw(OperationalError()))
        e.cache={'state':'running','stats':[]}
        r=e.status();self.assertTrue(r['stale']);self.assertEqual(r['state'],'running');self.assertIsNone(r['rates'])
    def test_exact_page_duplicates_not_inserted_twice(self):
        q=Queue(Repo());x={'ticker':'A','symbol':'A','board':'Q'}
        with patch('downloader.engine.jsonb',lambda x:x):
            # Return value for rowcount is not material for inspection.
            c=O(execute=lambda sql,args:O(rowcount=len(args[2])))
            self.assertEqual(q.add_catalog_items(c,'r','moex',[x,x]),1)
if __name__=='__main__':unittest.main(verbosity=2)
