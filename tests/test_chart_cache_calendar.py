import unittest
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
from chartpro.cache import identity,SLOTS
from chartpro.calendar import bounds,sessions_from_records
from chartpro.service import chart_action

def stamp(s):return int(datetime.fromisoformat(s).timestamp()*1000)
LO=stamp('2024-01-02T07:00:00+00:00')
HI=LO+4*60000

class FakeCache:
    recoverable_errors=(TimeoutError,)
    def __init__(self):self.values={};self.marker=1;self.fail=False
    def get(self,k,lo,hi,m,s,p):
        if self.fail:raise TimeoutError()
        p=self.marker if p is None else p
        return p,self.values.get((identity(k,lo,hi,m,s),p))
    def put(self,k,lo,hi,m,s,r):
        if self.fail:raise TimeoutError()
        self.values[(identity(k,lo,hi,m,s),r['publication'])]=r

class CacheCalendarTests(unittest.TestCase):
    def records(self):
        a,b=bounds(LO,HI)
        return [dict(date=(a+timedelta(days=i)).isoformat(),market='shares',board='TQBR',zone='Europe/Moscow',
            status='trading' if a+timedelta(days=i)==datetime(2024,1,2).date() else 'closed',
            intervals=[dict(open='2024-01-02T10:00:00+03:00',close='2024-01-02T10:05:00+03:00')] if a+timedelta(days=i)==datetime(2024,1,2).date() else [],
            id='a'*64,evidenceId='b'*64,publication=1) for i in range((b-a).days+1)]
    def test_calendar(self):
        records=self.records()
        sessions,proof=sessions_from_records(records,'shares','TQBR',LO,HI)
        self.assertEqual(sessions,[[LO,HI+60000]])
        self.assertEqual(proof['zone'],'Europe/Moscow')
        for variant in (records[1:], [dict(records[0],board='wrong'),*records[1:]]):
            with self.assertRaises(ValueError):sessions_from_records(variant,'shares','TQBR',LO,HI)
        with self.assertRaises(ValueError):bounds(0,1000)
    def test_cache_identity(self):
        keys=[identity(k,LO,HI,m,s) for k in ('a','b') for m in (5,15) for s in (None,[[LO,HI+60000]])]
        self.assertEqual(len({k for _,k in keys}),8)
        self.assertTrue(all(0<=n<SLOTS for n,_ in keys))
    def test_cache_and_calendar_api(self):
        cache=FakeCache();calls=[]
        rows=[dict(t=LO+i*60000,o=1,h=2,l=0,c=1,v=3) for i in range(5)]
        def read(k,lo,hi,limit,p):
            calls.append(p);return (cache.marker if p is None else p),rows
        def reviewed(m,b,lo,hi,p):
            sess,proof=sessions_from_records(self.records(),m,b,lo,hi)
            return (cache.marker if p is None else p),sess,proof
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='s',tf='M1',market='shares',board='TQBR')],
            bulk_read_fenced=read,chart_aggregate_cache=cache,chart_calendar=reviewed)
        x=dict(provider='moex',symbol='SBER',series='s',minutes=5,**{'from':LO,'to':HI})
        self.assertEqual(chart_action(repo,'aggregate',x)['derivedCache'],'miss')
        self.assertEqual(chart_action(repo,'aggregate',x)['derivedCache'],'hit')
        self.assertEqual(calls,[1])
        cache.marker=2
        self.assertEqual(chart_action(repo,'aggregate',x)['publication'],2)
        self.assertEqual(calls,[1,2])
        r=chart_action(repo,'aggregate',{**x,'calendarMode':'reviewed-archive'})
        self.assertEqual(r['calendar'],'reviewed-archive')
        self.assertEqual(r['rows'][0]['v'],15)
        self.assertEqual(chart_action(repo,'aggregate',{**x,'calendarMode':'reviewed-archive'})['derivedCache'],'hit')
        self.assertNotIn('calendarEvidence',chart_action(repo,'aggregate',x))
        cache.fail=True
        self.assertEqual(chart_action(repo,'aggregate',x)['rows'][0]['count'],5)
        with self.assertRaises(ValueError):chart_action(repo,'aggregate',{**x,'calendarMode':'unknown'})
        daily=chart_action(repo,'aggregate',{**x,'calendarMode':'reviewed-archive','minutes':1440})
        self.assertEqual(daily['rows'][0]['tradingDate'],'2024-01-02')
        self.assertTrue(daily['rows'][0]['complete'])

    def test_single_scan_lifecycle_and_fence(self):
        rows=[dict(t=i*60000,o=1,h=2,l=0,c=1,v=1) for i in range(2005)]
        closed=[]
        def pages(k,lo,hi,p):
            try:
                yield 7,rows[:2000]
                yield 7,rows[2000:]
            finally:closed.append(True)
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='x',tf='M1')],bulk_aggregate_pages=pages)
        x=dict(provider='moex',symbol='SBER',series='x',minutes=5,**{'from':0,'to':2004*60000})
        self.assertEqual(chart_action(repo,'aggregate',x)['sourceCount'],2005)
        self.assertEqual(closed,[True])
        def bad(*a):
            try:
                yield 7,rows[:2000]
                yield 8,rows[2000:]
            finally:closed.append(True)
        repo.bulk_aggregate_pages=bad
        with self.assertRaisesRegex(ValueError,'Publication changed'):chart_action(repo,'aggregate',x)
        self.assertEqual(closed,[True,True])

    def test_real_cache_algorithm_without_pg(self):
        # Execute actual storage algorithm against a minimal deterministic SQL double.
        from chartpro.cache import AggregateCache
        from contextlib import nullcontext
        class Cursor:
            def __init__(self,row=None):self.row=row
            def fetchone(self):return self.row
        class Connection:
            def __init__(self):self.rev=2;self.saved=None
            def execute(self,sql,args=None):
                if 'max(publication)' in sql:return Cursor((min(self.rev,args[-1]),))
                if 'SELECT body,checksum' in sql:
                    return Cursor(self.saved[3:] if self.saved and tuple(args)==tuple(self.saved[:3]) else None)
                if 'INSERT INTO' in sql:
                    if not self.saved or self.saved[2]<=args[2]:self.saved=args
                return Cursor()
        c=Connection()
        repo=SimpleNamespace(connect=lambda:nullcontext(c),check_marker=lambda conn,p:4 if p is None else p)
        cache=AggregateCache.__new__(AggregateCache);cache.repo=repo
        result={'series':'s','minutes':5,'publication':3,'rows':[]}
        cache.put('s',LO,HI,5,None,result)
        mark,hit=cache.get('s',LO,HI,5,None,None)
        self.assertEqual((mark,hit['publication']),(4,4))
        c.rev=4
        self.assertIsNone(cache.get('s',LO,HI,5,None,None)[1])
        cache.put('s',LO,HI,5,None,{**result,'publication':4})
        cache.put('s',LO,HI,5,None,result)
        self.assertEqual(c.saved[2],4)
        self.assertEqual(cache.get('s',LO,HI,5,None,None)[1]['publication'],4)
