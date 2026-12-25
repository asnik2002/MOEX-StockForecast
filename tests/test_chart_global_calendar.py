import unittest
from datetime import datetime,date,timedelta,timezone
from types import SimpleNamespace
from chartpro.global_calendar import profile_document,imported_calendar,local_ms,zone,period_bounds
from chartpro.aggregation import aggregate_trading_periods
from chartpro.service import chart_action
from chartpro.cache import identity

M=60000
def ms(s):return int(datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()*1000)
def row(t,n=1,v=2):return dict(t=t,o=n,h=n+1,l=n-1,c=n+.5,v=v)
def doc_for(start,end,active,series='s',venue='TEST',tz='UTC'):
    a=date.fromisoformat(start);b=date.fromisoformat(end);records=[]
    while a<=b:
        d=a.isoformat();intervals=active.get(d,[])
        records.append(dict(date=d,status='trading' if intervals else 'closed',intervals=[dict(open=x,close=y) for x,y in intervals]))
        a+=timedelta(days=1)
    return dict(schema=1,series=series,venue=venue,zone=tz,source='Fixture, not exchange data',records=records)
def short(d):return [(d+'T10:00Z',d+'T10:02Z')]

class GlobalCalendarTests(unittest.TestCase):
    def test_profiles(self):
        for name in ('NYSE-CORE-2026','NASDAQ-CORE-2026'):
            d=profile_document(name,'s');r={x['date']:x for x in d['records']}
            self.assertEqual(len(r),365);self.assertEqual(r['2026-12-25']['status'],'closed')
            self.assertEqual(r['2026-11-27']['intervals'][0]['close'],'2026-11-27T13:00:00-05:00')
            self.assertTrue(r['2026-03-06']['intervals'][0]['open'].endswith('-05:00'))
            self.assertTrue(r['2026-03-09']['intervals'][0]['open'].endswith('-04:00'))
        d=profile_document('JPX-CASH-2026','s');r={x['date']:x for x in d['records']}
        self.assertEqual(r['2026-09-22']['status'],'closed');self.assertEqual(len(r['2026-09-24']['intervals']),2)
        d=profile_document('HKEX-CONTINUOUS-2026','s');r={x['date']:x for x in d['records']}
        self.assertEqual(len(r['2026-12-24']['intervals']),1);self.assertEqual(r['2026-04-07']['status'],'closed')
    def test_dst_invalid_and_ambiguous(self):
        z=zone('America/New_York')
        for s in ('2026-03-08T02:30-05:00','2026-03-09T09:30-05:00','2026-03-09T09:30','2026-03-09T09:30:30-04:00'):
            with self.assertRaises(ValueError):local_ms(s,z)
        a=local_ms('2026-11-01T01:30-04:00',z)[0];b=local_ms('2026-11-01T01:30-05:00',z)[0]
        self.assertEqual(b-a,60*M)
    def test_month_full_and_clipped(self):
        active={d:short(d) for d in ('2026-02-02','2026-02-03','2026-02-27')}
        d=doc_for('2026-01-31','2026-03-01',active)
        lo=ms('2026-02-02T10:00Z');hi=ms('2026-02-03T10:01Z')
        ss,p=imported_calendar(d,'s',lo,hi,'MN1')
        self.assertEqual(len(ss),2);self.assertEqual(len(p['sessionDays']),3)
        rows=[row(t,n) for n,t in enumerate([lo,lo+M,hi-M,hi],1)]
        out,days,q=aggregate_trading_periods(rows,p['sessionDays'],lo,hi,'MN1')
        self.assertEqual((out[0]['o'],out[0]['c'],out[0]['expected'],out[0]['requestExpected'],out[0]['missing']),(1,4.5,6,4,2))
        self.assertTrue(q[0]['requestComplete']);self.assertFalse(q[0]['complete'])
        self.assertEqual(days[-1]['count'],0)
    def test_week_year_boundary(self):
        d=date(2026,1,1);a,b=period_bounds(d,'W1')
        self.assertEqual((a.isoformat(),b.isoformat()),('2025-12-29','2026-01-04'))
        doc=doc_for('2025-12-28','2026-01-05',{'2025-12-31':short('2025-12-31'),'2026-01-02':short('2026-01-02')})
        lo=ms('2025-12-31T10:00Z');hi=ms('2026-01-02T10:01Z');ss,p=imported_calendar(doc,'s',lo,hi,'W1')
        out,_,q=aggregate_trading_periods([row(lo),row(lo+M),row(hi-M),row(hi)],p['sessionDays'],lo,hi,'W1')
        self.assertEqual(out[0]['periodStart'],'2025-12-29');self.assertTrue(q[0]['complete'])
    def test_fail_closed(self):
        d=doc_for('2026-02-01','2026-02-05',{'2026-02-03':short('2026-02-03')})
        lo=ms('2026-02-03T10:00Z');hi=lo+M
        with self.assertRaisesRegex(ValueError,'entire trading period'):imported_calendar(d,'s',lo,hi,'MN1')
        with self.assertRaisesRegex(ValueError,'series mismatch'):imported_calendar(d,'other',lo,hi)
        d['records'].pop(1)
        with self.assertRaisesRegex(ValueError,'contiguous'):imported_calendar(d,'s',lo,hi)
        with self.assertRaises(ValueError):imported_calendar(profile_document('NYSE-CORE-2026','s'),'s',ms('2025-12-01T10:00Z'),ms('2025-12-01T11:00Z'),'D1','NYSE-CORE-2026')
    def test_overnight_and_coverage(self):
        d=doc_for('2026-02-01','2026-02-05',{'2026-02-03':[('2026-02-02T23:59Z','2026-02-03T00:01Z')]})
        lo=ms('2026-02-02T23:59Z');hi=lo+M
        ss,p=imported_calendar(d,'s',lo,hi)
        self.assertEqual(p['sessionDays'][0]['date'],'2026-02-03')
        d['records']=d['records'][1:]
        with self.assertRaisesRegex(ValueError,'coverage incomplete'):imported_calendar(d,'s',lo,hi)
    def test_api_profile_and_cache_scope(self):
        lo=ms('2026-11-27T14:30Z');hi=lo+M
        class Cache:
            recoverable_errors=(TimeoutError,)
            def __init__(self):self.items={}
            def get(self,k,a,b,m,s,p):return 9,self.items.get(identity(k,a,b,m,s))
            def put(self,k,a,b,m,s,r):self.items[identity(k,a,b,m,s)]=r
        cache=Cache();calls=[]
        def read(k,a,b,n,p):calls.append(p);return 9,[row(lo),row(hi)]
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='s',tf='M1')],bulk_read_fenced=read,chart_aggregate_cache=cache)
        x=dict(provider='alpaca',symbol='MSFT',series='s',minutes=1440,calendarMode='published-schedule',calendarProfile='NASDAQ-CORE-2026',**{'from':lo,'to':hi})
        r=chart_action(repo,'aggregate',x)
        self.assertEqual(r['calendar'],'published-schedule');self.assertEqual(r['rows'][0]['expected'],210)
        self.assertEqual(chart_action(repo,'aggregate',x)['derivedCache'],'hit')
        self.assertEqual(chart_action(repo,'aggregate',{**x,'calendarProfile':'NYSE-CORE-2026'})['derivedCache'],'miss')
        self.assertEqual(calls,[9,9])
        with self.assertRaises(ValueError):chart_action(repo,'aggregate',{**x,'provider':'binance'})
    def test_crypto_month_long_cursor(self):
        d=doc_for('2026-01-31','2026-03-01',{})
        for r in d['records'][1:-1]:
            a=date.fromisoformat(r['date']);b=a+timedelta(days=1)
            r.update(status='trading',intervals=[dict(open=a.isoformat()+'T00:00Z',close=b.isoformat()+'T00:00Z')])
        lo=ms('2026-02-01T00:00Z');hi=ms('2026-02-28T23:59Z');count=(hi-lo)//M+1
        def pages(k,a,b,p):
            for offset in range(0,count,2000):
                yield 9,[row(lo+i*M) for i in range(offset,min(offset+2000,count))]
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='s',tf='M1')],bulk_aggregate_pages=pages)
        x=dict(provider='binance',symbol='BTC/USDT',series='s',minutes=1440,period='MN1',calendarMode='operator-calendar',calendarDocument=d,**{'from':lo,'to':hi})
        r=chart_action(repo,'aggregate',x);self.assertEqual(r['sourceCount'],40320);self.assertEqual(r['rows'][0]['count'],40320);self.assertTrue(r['rows'][0]['complete'])
        with self.assertRaises(ValueError):chart_action(repo,'aggregate',{**x,'period':'D1'})
    def test_offsession_not_silently_discarded(self):
        lo=ms('2026-11-27T14:29Z');hi=lo+M
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='s',tf='M1')],bulk_read_fenced=lambda *a:(9,[row(lo)]))
        with self.assertRaisesRegex(ValueError,'outside declared sessions'):
            chart_action(repo,'aggregate',dict(provider='alpaca',symbol='MSFT',series='s',minutes=1440,calendarMode='published-schedule',calendarProfile='NASDAQ-CORE-2026',**{'from':lo,'to':hi}))

    def test_holiday_no_synthetic_candle(self):
        lo=ms('2026-12-25T00:00Z');hi=lo+1439*M
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='s',tf='M1')],bulk_read_fenced=lambda *a:(9,[]))
        x=dict(provider='alpaca',symbol='MSFT',series='s',minutes=1440,calendarMode='published-schedule',calendarProfile='NASDAQ-CORE-2026',**{'from':lo,'to':hi})
        r=chart_action(repo,'aggregate',x)
        self.assertTrue(r['noTradingSessions']);self.assertEqual(r['rows'],[]);self.assertEqual(r['quality']['expectedMinutes'],0)
        repo.bulk_read_fenced=lambda *a:(9,[row(lo)])
        with self.assertRaisesRegex(ValueError,'outside declared sessions'):chart_action(repo,'aggregate',x)

    def test_moex_period_expands_calendar_without_widening_sql_data(self):
        from chartpro.calendar import bounds,sessions_from_records
        lo=ms('2026-02-03T07:00Z');hi=lo+M;calls=[]
        def calendar(m,b,a,z,p):
            self.assertLess(a,lo);self.assertGreater(z,hi)
            start,end=bounds(a,z);records=[]
            for n in range((end-start).days+1):
                d=(start+timedelta(days=n)).isoformat()
                trading=d in ('2026-02-03','2026-02-06')
                records.append(dict(date=d,market=m,board=b,zone='Europe/Moscow',status='trading' if trading else 'closed',intervals=[dict(open=d+'T10:00+03:00',close=d+'T10:02+03:00')] if trading else [],id='a'*64,evidenceId='b'*64,publication=9))
            sess,proof=sessions_from_records(records,m,b,a,z)
            return 9,sess,proof
        def read(k,a,b,n,p):calls.append((a,b,p));return 9,[row(lo),row(hi)]
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='s',tf='M1',market='shares',board='TQBR')],bulk_read_fenced=read,chart_calendar=calendar)
        x=dict(provider='moex',symbol='SBER',series='s',minutes=1440,period='W1',calendarMode='reviewed-archive',**{'from':lo,'to':hi})
        r=chart_action(repo,'aggregate',x)
        self.assertEqual(calls,[(lo,hi,9)])
        self.assertEqual(r['rows'][0]['expected'],4);self.assertFalse(r['rows'][0]['complete']);self.assertTrue(r['rows'][0]['requestComplete'])

    def test_xetra_special_day_unverified(self):
        d=profile_document('XETRA-CORE-2026-PARTIAL','s');r={x['date']:x for x in d['records']}
        self.assertEqual(r['2026-12-24']['status'],'closed')
        self.assertEqual(d['records'][-1]['date'],'2026-12-29')
        self.assertTrue(r['2026-07-01']['intervals'][0]['open'].endswith('+02:00'))
        self.assertTrue(r['2026-01-05']['intervals'][0]['open'].endswith('+01:00'))
        with self.assertRaisesRegex(ValueError,'coverage incomplete'):imported_calendar(d,'s',ms('2026-12-30T08:00Z'),ms('2026-12-30T10:00Z'),'D1','XETRA-CORE-2026-PARTIAL')
