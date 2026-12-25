import unittest
from chartpro.aggregation import aggregate_trading_days,aggregate_trading_periods
from chartpro.calendar_tiles import aggregate_calendar_tiles,partition,valid_day
from chartpro.tiles import TileCache,TileRevisionUnavailable
from chartpro.service import chart_action
from test_chart_tiles_admission import Fixture,MemoryDisk,row,M,DAY

class CalendarFixture(Fixture):
    def __init__(self):
        super().__init__(0)
        self.days=[dict(date='2026-12-21',intervals=[[100*M,200*M],[300*M,400*M]]),
                   dict(date='2026-12-22',intervals=[[DAY+100*M,DAY+350*M]]),
                   dict(date='2026-12-23',intervals=[[2*DAY+100*M,2*DAY+200*M]]),
                   dict(date='2026-12-24',intervals=[[3*DAY+100*M,3*DAY+150*M]])]
        for d in self.days:
            for a,b in d['intervals']:
                for t in range(a,b,M):self.bars[t]=[(1,row(t,t/M+10,None if t==300*M else 2))]
    def bulk_calendar_revisions(self,k,lo,hi,ranges,p):
        self.revision_calls+=1;p=self.marker if p is None else p
        return p,[max((rev for _,(rev,_) in self.latest(a,b,p)),default=0) for a,b in ranges]
    def bulk_lookup(self,*args):return [dict(series='s',tf='M1',market='shares',board='TQBR')]
    def chart_calendar(self,market,board,lo,hi,p):
        return self.marker if p is None else p,[pair for d in self.days for pair in d['intervals'] if pair[0]<=hi and pair[1]>lo],{'sessionDays':self.days,'fingerprint':'test'}

class TestCalendarTiles(unittest.TestCase):
    def setUp(self):
        self.r=CalendarFixture();self.disk=MemoryDisk();self.cache=TileCache(self.r,self.disk,recoverable_errors=(TimeoutError,))
        self.lo=0;self.hi=4*DAY-1
    def call(self,period='D1',p=None,lo=None,hi=None,days=None,cache=None):
        return aggregate_calendar_tiles(cache or self.cache,'s',self.lo if lo is None else lo,self.hi if hi is None else hi,
            self.r.days if days is None else days,period,p,90000)
    def parity(self,period='D1',p=None,lo=None,hi=None):
        lo=self.lo if lo is None else lo;hi=self.hi if hi is None else hi
        marker,rows,coverage,periods,count,metrics=self.call(period,p,lo,hi)
        data=[v for _,(_,v) in self.r.latest(lo,hi,marker)]
        expected=aggregate_trading_days(data,self.r.days,lo,hi) if period=='D1' else aggregate_trading_periods(data,self.r.days,lo,hi,period)
        self.assertEqual((rows,coverage) if period=='D1' else (rows,coverage,periods),expected)
        self.assertEqual(count,len(data));return metrics
    def test_cold_warm_period_reuse(self):
        self.assertEqual(self.parity()['tiles']['scannedMinutes'],600)
        self.assertEqual(len(self.r.scans),1)
        for period in ('D1','W1','MN1'):
            self.assertEqual(self.parity(period)['tiles']['scannedMinutes'],0)
        self.assertEqual(len(self.r.scans),1)
    def test_revision_and_historical_replay(self):
        self.parity();self.r.edit(DAY+120*M)
        self.assertEqual(self.parity('W1')['tiles']['scannedMinutes'],250)
        self.assertEqual(self.parity('MN1',1)['tiles']['scannedMinutes'],0)
        self.assertEqual(self.r.scans[-1],(DAY+100*M,DAY+350*M-1,2))
    def test_edges_and_empty_day(self):
        self.parity(lo=150*M+1,hi=2*DAY+140*M+1)
        self.parity(lo=200*M,hi=300*M-1)
        for t in list(self.r.bars):
            if t>=3*DAY:del self.r.bars[t]
        self.parity()
    def test_restart_disk_reuse(self):
        self.parity()
        result=self.call(cache=TileCache(self.r,self.disk))
        self.assertEqual(result[-1]['tiles']['sqlHits'],4)
        self.assertEqual(len(self.r.scans),1)
    def test_offsession_gap_rejected(self):
        self.parity();self.r.edit(500*M)
        with self.assertRaisesRegex(ValueError,'outside declared sessions'):self.call()
    def test_lunch_gap_rejected(self):
        self.parity();self.r.edit(250*M)
        with self.assertRaisesRegex(ValueError,'outside declared sessions'):self.call()
    def test_changed_session_no_reuse(self):
        self.parity()
        days=[*self.r.days];days[-1]={**days[-1],'intervals':[[3*DAY+100*M,3*DAY+160*M]]}
        result=self.call(days=days)
        self.assertEqual(result[-1]['tiles']['misses'],1)
        self.assertEqual(result[2][-1]['missing'],10)
    def test_optional_failure_and_corrupt_cache(self):
        self.parity()
        self.disk.fail=True
        self.assertEqual(self.call(cache=TileCache(self.r,self.disk))[-1]['tiles']['scannedMinutes'],600)
        self.r.bulk_calendar_revisions=lambda *a:(_ for _ in ()).throw(TimeoutError())
        with self.assertRaises(TileRevisionUnavailable):self.call()
    def test_malformed_disk_cache_recomputed(self):
        self.parity()
        import json
        for key,raw in list(self.disk.data.items()):
            value=json.loads(raw);value['coverage']['count']+=1
            self.disk.data[key]=json.dumps(value)
        actual=self.call(cache=TileCache(self.r,self.disk))
        self.assertEqual(actual[-1]['tiles']['sqlHits'],0)
        self.assertEqual(actual[-1]['tiles']['scannedMinutes'],600)
    def test_source_isolation(self):
        self.parity()
        result=aggregate_calendar_tiles(self.cache,'other',self.lo,self.hi,self.r.days,'D1',None,20000)
        self.assertEqual(result[-1]['tiles']['ramHits'],0)
        self.assertEqual(result[-1]['tiles']['scannedMinutes'],600)
    def test_clipped_edges_reuse_middle_days(self):
        self.parity()
        metrics=self.parity(lo=150*M,hi=3*DAY+110*M)
        self.assertEqual(metrics['tiles']['ramHits'],2)
        self.assertEqual(metrics['tiles']['misses'],2)
    def test_incomplete_partition_rejected(self):
        self.r.bulk_calendar_revisions=lambda *a:(1,[1])
        with self.assertRaisesRegex(ValueError,'Invalid calendar revisions'):self.call()
    def test_service_parity_and_fallback(self):
        x=dict(provider='moex',symbol='SBER',series='s',**{'from':self.lo,'to':self.hi},minutes=1440,calendarMode='reviewed-archive')
        expected=chart_action(self.r,'aggregate',x)
        self.r.chart_tile_cache=self.cache
        actual=chart_action(self.r,'aggregate',x)
        self.assertEqual({k:v for k,v in actual.items() if k not in ('tiles','readMs','derivedCache')},expected)
        self.r.bulk_calendar_revisions=lambda *a:(_ for _ in ()).throw(TimeoutError())
        self.assertEqual(chart_action(self.r,'aggregate',x),expected)
    def test_interleaved_not_tiled(self):
        days=[dict(date='2026-12-21',intervals=[[0,M],[3*M,4*M]]),dict(date='2026-12-22',intervals=[[M,2*M]])]
        self.assertIsNone(partition(days,0,5*M))
        with self.assertRaises(TileRevisionUnavailable):self.call(days=days)

if __name__=='__main__':unittest.main()
