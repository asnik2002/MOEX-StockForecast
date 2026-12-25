import unittest
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
from chartpro.calendar import bounds,sessions_from_records
from chartpro.aggregation import aggregate_trading_days
from chartpro.service import chart_action
from chartpro.cache import identity

def ms(s):return int(datetime.fromisoformat(s+'+00:00').timestamp()*1000)
A=ms('2024-01-01T23:58:00');B=ms('2024-01-02T07:00:00');C=ms('2024-01-03T07:00:00')
M=60000
DAYS=[{'date':'2024-01-02','intervals':[[A,A+3*M],[B,B+2*M]]},
      {'date':'2024-01-03','intervals':[[C,C+M]]}]
def bar(t,n,v=1):return dict(t=t,o=n,h=n+2,l=n-1,c=n+1,v=v)
def rows():return [bar(A,10),bar(A+M,11),bar(A+2*M,12),bar(B,20),bar(B+M,21),bar(C,30)]

class TradingDayTests(unittest.TestCase):
    def test_multi_session_midnight_shortened_day(self):
        out,quality=aggregate_trading_days(rows(),DAYS,A,C)
        self.assertEqual(len(out),2)
        self.assertEqual((out[0]['t'],out[0]['tradingDate'],out[0]['o'],out[0]['h'],out[0]['l'],out[0]['c'],out[0]['v']),(A,'2024-01-02',10,23,9,22,5))
        self.assertEqual([d['expected'] for d in quality],[5,1])
        self.assertTrue(all(d['complete'] for d in quality))
    def test_clipped_late_session_and_empty_day(self):
        out,q=aggregate_trading_days(rows()[3:5],DAYS,B,C)
        self.assertEqual(len(out),1)
        self.assertEqual((out[0]['count'],out[0]['expected'],out[0]['requestExpected'],out[0]['missing']),(2,5,2,3))
        self.assertTrue(out[0]['requestComplete']);self.assertFalse(out[0]['complete'])
        self.assertEqual(q[1]['requestMissing'],1)
    def test_missing_session_and_unknown_volume(self):
        r=rows()[:3];r[1]['v']=None
        out,q=aggregate_trading_days(r,DAYS,A,C)
        self.assertIsNone(out[0]['v']);self.assertEqual(q[0]['requestMissing'],2)
        self.assertEqual(q[1]['count'],0)
    def test_reject_offsession_and_overlap(self):
        with self.assertRaisesRegex(ValueError,'outside'):aggregate_trading_days([bar(A+4*M,1)],DAYS,A,C)
        overlap=[DAYS[0],dict(DAYS[1],intervals=[[B,B+M]])]
        with self.assertRaises(ValueError):aggregate_trading_days([],overlap,A,C)
        with self.assertRaises(ValueError):aggregate_trading_days([],DAYS[::-1],A,C)
    def test_calendar_keeps_full_day_and_api_fence(self):
        lo,hi=B,C
        start,end=bounds(lo,hi)
        records=[]
        for i in range((end-start).days+1):
            d=(start+timedelta(days=i)).isoformat()
            sessions=next((v['intervals'] for v in DAYS if v['date']==d),[])
            records.append(dict(date=d,market='shares',board='TQBR',zone='Europe/Moscow',status='trading' if sessions else 'closed',id='a'*64,evidenceId='b'*64,publication=7,
                intervals=[dict(open=datetime.fromtimestamp(a/1000,timezone.utc).isoformat(),close=datetime.fromtimestamp(b/1000,timezone.utc).isoformat()) for a,b in sessions]))
        ss,proof=sessions_from_records(records,'shares','TQBR',lo,hi)
        self.assertEqual(proof['sessionDays'],DAYS)
        self.assertEqual(ss,[[B,B+2*M],[C,C+M]])
        queried=[]
        def read(k,a,b,limit,p):
            queried.append(p);return 7,[r for r in rows() if a<=r['t']<=b]
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='s',tf='M1',market='shares',board='TQBR')],bulk_read_fenced=read,chart_calendar=lambda *a:(7,ss,proof))
        x=dict(provider='moex',symbol='SBER',series='s',minutes=1440,calendarMode='reviewed-archive',**{'from':lo,'to':hi})
        result=chart_action(repo,'aggregate',x)
        self.assertEqual(queried,[7]);self.assertEqual(result['quality']['expectedMinutes'],3)
        self.assertEqual(result['tradingDays'][0]['expected'],5)
        self.assertEqual(result['rows'][0]['t'],A)
        self.assertNotEqual(identity('s',lo,hi,1440,ss),identity('s',lo,hi,1440,{'kind':'trading-day-v1','days':DAYS}))
    def test_outside_requested_range(self):
        with self.assertRaisesRegex(ValueError,'requested range'):aggregate_trading_days([bar(A,1)],DAYS,B,C)
    def test_volume_overflow_across_sessions(self):
        with self.assertRaisesRegex(ValueError,'overflow'):aggregate_trading_days([bar(A,1,1e308),bar(B,1,1e308)],DAYS,A,C)
