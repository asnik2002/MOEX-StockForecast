import threading,time,unittest,json,hashlib
from contextlib import nullcontext
from types import SimpleNamespace
from chartpro.tiles import TileCache,DAY,tile_ranges,valid_tile
from chartpro.admission import ChartAdmission
from chartpro.cache import AggregateCache
from chartpro.service import chart_action
from chartpro.aggregation import aggregate_intervals
from downloader.parallel import ParallelEngine

M=60000
def row(t,n=1,v=2):return dict(t=t,o=n,h=n+1,l=n-1,c=n+.5,v=v)

class Fixture:
    def __init__(self,days=4):
        self.marker=1;self.bars={i*M:[(1,row(i*M))] for i in range(days*1440)}
        self.scans=[];self.revision_calls=0
    def bulk_lookup(self,*a):return [dict(series='s',tf='M1')]
    def latest(self,a,b,p):
        return [(t,r) for t,history in sorted(self.bars.items()) if a<=t<=b for r in [next(((rev,v) for rev,v in reversed(history) if rev<=p),None)] if r is not None]
    def bulk_tile_revisions(self,k,a,b,p):
        self.revision_calls+=1;p=self.marker if p is None else p;d={}
        for t,(rev,_) in self.latest(a,b,p):d[t//DAY]=max(d.get(t//DAY,0),rev)
        return p,d
    def bulk_aggregate_pages(self,k,a,b,p):
        p=self.marker if p is None else p;self.scans.append((a,b,p))
        rows=[v for _,(_,v) in self.latest(a,b,p)]
        for i in range(0,len(rows),2000):yield p,rows[i:i+2000]
        if not rows:yield p,[]
    def edit(self,t):
        self.marker+=1;self.bars.setdefault(t,[]).append((self.marker,row(t,10)))
    def direct(self,a,b,p,minutes):
        return aggregate_intervals([v for _,(_,v) in self.latest(a,b,p)],minutes)

class MemoryDisk:
    recoverable_errors=(TimeoutError,)
    def __init__(self):self.data={};self.gets=0;self.puts=0;self.fail=False
    def get_tiles(self,keys):
        self.gets+=1
        if self.fail:raise TimeoutError()
        return {(key,rev):json.loads(raw) for _,key,rev in keys if (raw:=self.data.get((key,rev))) is not None}
    def put_tiles(self,rows):
        self.puts+=1
        if self.fail:raise TimeoutError()
        for _,key,rev,value in rows:self.data[key,rev]=json.dumps(value)

class Tiles(unittest.TestCase):
    def make(self):
        r=Fixture();r.chart_tile_cache=TileCache(r);return r
    def query(self,r,a=0,b=3*DAY-1,m=60,**kw):
        return chart_action(r,'aggregate',dict(provider='moex',symbol='SBER',series='s',minutes=m,**{'from':a,'to':b},**kw))
    def test_incremental_revision_and_extension(self):
        r=self.make();a=self.query(r)
        self.assertEqual(a['tiles'],dict(total=3,ramHits=0,sqlHits=0,misses=3,scannedMinutes=4320))
        self.assertEqual(len(r.scans),1)
        b=self.query(r);self.assertEqual(b['derivedCache'],'hit');self.assertEqual(b['tiles']['scannedMinutes'],0)
        r.edit(DAY+M);c=self.query(r)
        self.assertEqual(c['derivedCache'],'partial');self.assertEqual(c['tiles']['scannedMinutes'],1440)
        self.assertEqual(r.scans[-1],(DAY,2*DAY-1,2))
        self.assertEqual(c['rows'][24]['h'],11)
        d=self.query(r,b=4*DAY-1);self.assertEqual(d['tiles']['scannedMinutes'],1440)
        self.assertEqual(d['tiles']['ramHits'],3)
        replay=self.query(r,publication=1);self.assertEqual(replay['rows'],a['rows'])
        self.assertEqual(self.query(r)['rows'],c['rows'])
    def test_exact_old_reducer_all_intervals_and_partial_edges(self):
        r=self.make();lo=DAY-3*M+1;hi=DAY+7*M+200
        for m in (5,15,30,60,240,1440):
            with self.subTest(m=m):
                a=self.query(r,lo,hi,m)
                plain=r.direct(lo,hi,1,m)
                self.assertEqual([{k:v for k,v in v.items() if not k.startswith('request')} for v in a['rows']],plain)
                self.assertEqual(a['quality']['expectedMinutes'],10)
                self.assertTrue(a['quality']['complete'])
    def test_empty_day_then_insert(self):
        r=self.make();r.bars={};a=self.query(r,0,DAY-1)
        self.assertEqual(a['sourceCount'],0);self.assertEqual(a['rows'],[])
        self.assertEqual(self.query(r,0,DAY-1)['tiles']['ramHits'],1)
        r.edit(0);self.assertEqual(self.query(r,0,DAY-1)['sourceCount'],1)
    def test_unrelated_publication_does_not_invalidate(self):
        r=self.make();self.query(r);r.marker+=1
        a=self.query(r);self.assertEqual(a['publication'],2);self.assertEqual(a['tiles']['ramHits'],3)
    def test_mutation_isolation_and_eviction(self):
        r=Fixture();c=TileCache(r,max_entries=1);r.chart_tile_cache=c
        a=self.query(r,0,DAY-1);a['rows'][0]['o']=999
        self.assertEqual(self.query(r,0,DAY-1)['rows'][0]['o'],1)
        self.query(r,DAY,2*DAY-1)
        self.assertEqual(c.status()['entries'],1);self.assertGreater(c.status()['evictions'],0)
    def test_persistent_restart_and_error_fallback(self):
        r=Fixture();p=MemoryDisk();r.chart_tile_cache=TileCache(r,p)
        a=self.query(r);self.assertEqual(p.puts,1)
        r.chart_tile_cache=TileCache(r,p);b=self.query(r)
        self.assertEqual(b['tiles']['sqlHits'],3);self.assertEqual(b['rows'],a['rows'])
        r.chart_tile_cache=TileCache(r,p);p.fail=True;c=self.query(r)
        self.assertEqual(c['rows'],a['rows']);self.assertEqual(r.chart_tile_cache.status()['sqlFailures'],2)
    def test_corrupt_tile_and_wrong_marker(self):
        r=Fixture();p=MemoryDisk();r.chart_tile_cache=TileCache(r,p)
        a=self.query(r,0,DAY-1)
        for k in p.data:p.data[k]='{"rows":[],"sourceCount":1440}'
        r.chart_tile_cache=TileCache(r,p)
        b=self.query(r,0,DAY-1);self.assertEqual(b['tiles']['misses'],1);self.assertEqual(b['rows'],a['rows'])
        r.chart_tile_cache=TileCache(r)
        r.bulk_aggregate_pages=lambda *args:(x for x in [(99,[])])
        with self.assertRaisesRegex(ValueError,'Publication changed'):self.query(r,0,DAY-1)
    def test_invalid_revision(self):
        r=self.make();r.bulk_tile_revisions=lambda *a:(1,{0:2})
        with self.assertRaisesRegex(ValueError,'Invalid tile revisions'):self.query(r)
    def test_fallback_on_revision_query_timeout(self):
        r=Fixture();r.chart_tile_cache=TileCache(r,recoverable_errors=(TimeoutError,))
        def fail(*a):raise TimeoutError()
        r.bulk_tile_revisions=fail
        result=self.query(r,0,DAY-1);self.assertEqual(result['sourceCount'],1440);self.assertNotIn('tiles',result)
    def test_payload_timeout_not_replayed_as_optional_cache_failure(self):
        r=Fixture();r.chart_tile_cache=TileCache(r,recoverable_errors=(TimeoutError,))
        calls=[]
        def pages(*a):
            calls.append(1)
            raise TimeoutError('payload read timeout')
            yield
        r.bulk_aggregate_pages=pages
        with self.assertRaises(TimeoutError):self.query(r,0,DAY-1)
        self.assertEqual(calls,[1])
    def test_calendars_stay_on_original_path(self):
        r=self.make();result=self.query(r,0,4*M,5,sessions=[[0,5*M]])
        self.assertEqual(result['sourceCount'],5);self.assertNotIn('tiles',result)
    def test_sql_batch_contract(self):
        class Conn:
            def __init__(self):self.rows={};self.calls=[]
            def execute(self,sql,args=None):
                self.calls.append(sql)
                if 'INSERT INTO' in sql:
                    for x in json.loads(args[0]):
                        old=self.rows.get(x['slot'])
                        if old is None or old['publication']<=x['publication']:self.rows[x['slot']]=x
                if 'SELECT slot,' in sql:
                    return SimpleNamespace(fetchall=lambda:[tuple(x[k] for k in ('slot','cache_key','publication','body','checksum')) for i,x in self.rows.items() if i in args[0]])
                return None
        c=Conn();p=AggregateCache.__new__(AggregateCache);p.repo=SimpleNamespace(connect=lambda:nullcontext(c))
        value={'rows':[],'sourceCount':0}
        p.put_tiles([(1,'a'*64,2,value),(1,'b'*64,3,value),(2,'c'*64,1,value)])
        p.put_tiles([(1,'a'*64,2,value)])
        self.assertEqual(p.get_tiles([(1,'a'*64,2),(1,'b'*64,3),(2,'c'*64,1)]),{('b'*64,3):value,('c'*64,1):value})
        c.rows[2]['checksum']='bad';self.assertEqual(p.get_tiles([(2,'c'*64,1)]),{})
        self.assertEqual(sum('INSERT INTO' in q for q in c.calls),2)

class Admission(unittest.TestCase):
    def test_heavy_limit_and_short_slot(self):
        g=ChartAdmission(limit=2,heavy_limit=1,wait_seconds=.04)
        errors=[]
        def heavy():
            try:
                with g.request(heavy=True):pass
            except ValueError:errors.append('busy')
        with g.request(heavy=True):
            t=threading.Thread(target=heavy);t.start()
            with g.request():self.assertEqual(g.status()['active'],2)
            t.join()
        self.assertEqual(errors,['busy']);self.assertEqual(g.status()['active'],0)
    def test_grace_bounded_and_released_on_exception(self):
        g=ChartAdmission(yield_seconds=.02)
        with self.assertRaises(RuntimeError):
            with g.request():
                start=time.monotonic();g.background_yield()
                self.assertLess(time.monotonic()-start,.5);self.assertEqual(g.status()['backgroundYields'],1)
                raise RuntimeError()
        self.assertEqual(g.status()['active'],0)
        g.background_yield();self.assertEqual(g.status()['backgroundYields'],1)
    def test_writer_smaller_batch_only_when_foreground_active(self):
        g=ChartAdmission();e=ParallelEngine.__new__(ParallelEngine)
        e.repo=SimpleNamespace(chart_admission=g);e.batch_pages=4;calls=[];e.metric=lambda **kw:calls.append(kw)
        self.assertEqual(e.foreground_batch_limit(),4)
        with g.request():self.assertEqual(e.foreground_batch_limit(),2)
        self.assertEqual(e.foreground_batch_limit(),4);self.assertEqual(calls,[{'foreground_batches':1}])

    def test_bounded_wait_queue(self):
        g=ChartAdmission(limit=1,heavy_limit=1,wait_seconds=.5,max_waiting=1)
        entered=threading.Event()
        def waiting():
            entered.set()
            with g.request():pass
        with g.request():
            t=threading.Thread(target=waiting);t.start();entered.wait(1)
            until=time.monotonic()+.2
            while not g.status()['waiting'] and time.monotonic()<until:time.sleep(.001)
            self.assertEqual(g.status()['waiting'],1)
            with self.assertRaisesRegex(ValueError,'busy'):
                with g.request():pass
        t.join(1);self.assertFalse(t.is_alive())
