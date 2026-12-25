import unittest
from types import SimpleNamespace
from chartpro.aggregation import aggregate_utc
from chartpro.service import chart_action
class Aggregation(unittest.TestCase):
    def test_values(self):
        rows=[dict(t=i*60000,o=i,h=i+2,l=i-1,c=i+1,v=2) for i in range(7)]
        a=aggregate_utc(rows,5);self.assertEqual((a[0]['o'],a[0]['h'],a[0]['l'],a[0]['c'],a[0]['v']),(0,6,-1,5,10));self.assertTrue(a[0]['complete']);self.assertEqual(a[1]['missing'],3)
        rows[2]['v']=None;self.assertIsNone(aggregate_utc(rows,5)[0]['v'])
        with self.assertRaises(ValueError):aggregate_utc(rows[::-1],5)
    def test_api(self):
        calls=[];rows=[dict(t=i*60000,o=1,h=2,l=0,c=1,v=1) for i in range(2005)]
        def read(k,lo,hi,limit,marker):
            calls.append(marker);return 7,[r for r in rows if lo<=r['t']<=hi][:limit]
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='x',tf='M1')],bulk_read_fenced=read)
        x=dict(provider='moex',symbol='SBER',series='x',minutes=5,**{'from':0,'to':2004*60000})
        r=chart_action(repo,'aggregate',x);self.assertEqual(r['sourceCount'],2005);self.assertEqual(len(r['rows']),401);self.assertEqual(calls,[None,7]);self.assertEqual(r['publication'],7)
        with self.assertRaises(ValueError):chart_action(repo,'aggregate',{**x,'minutes':True})
    def test_sessions(self):
        from chartpro.aggregation import aggregate_intervals
        rows=[dict(t=i*60000,o=1,h=2,l=0,c=1,v=1) for i in (2,3,4,5,6,7,8,12,13)]
        a=aggregate_intervals(iter(rows),5,[[120000,540000],[720000,840000]])
        self.assertEqual([b['expected'] for b in a],[5,2,2]);self.assertTrue(all(b['complete'] for b in a))
        with self.assertRaises(ValueError):aggregate_intervals(rows,5,[[0,60000]])
        with self.assertRaises(ValueError):aggregate_intervals(rows,5,[[0,600000],[120000,900000]])
    def test_fence_change(self):
        rows=[dict(t=i*60000,o=1,h=2,l=0,c=1,v=1) for i in range(2005)]
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='x',tf='M1')],bulk_read_fenced=lambda k,lo,hi,limit,marker:(7 if marker is None else 8,[r for r in rows if lo<=r['t']<=hi][:limit]))
        with self.assertRaisesRegex(ValueError,'Publication changed'):chart_action(repo,'aggregate',dict(provider='moex',symbol='SBER',series='x',minutes=5,**{'from':0,'to':2004*60000}))

    def test_overflow(self):
        rows=[dict(t=i*60000,o=1,h=2,l=0,c=1,v=1e308) for i in range(2)]
        with self.assertRaisesRegex(ValueError,'overflow'):aggregate_utc(rows,5)
    def test_unordered_lookahead(self):
        rows=[dict(t=i*60000,o=1,h=2,l=0,c=1,v=1) for i in range(2001)]
        rows[-1]=rows[-2]
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='x',tf='M1')],bulk_read_fenced=lambda *a:(7,rows))
        with self.assertRaisesRegex(ValueError,'unordered'):chart_action(repo,'aggregate',dict(provider='moex',symbol='SBER',series='x',minutes=5,**{'from':0,'to':2000*60000}))
    def test_whole_missing_bucket(self):
        rows=[dict(t=i*60000,o=1,h=2,l=0,c=1,v=1) for i in (0,1,10,11)]
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='x',tf='M1')],bulk_read_fenced=lambda *a:(7,rows))
        x=dict(provider='moex',symbol='SBER',series='x',minutes=5,**{'from':0,'to':11*60000})
        self.assertEqual(chart_action(repo,'aggregate',x)['quality'],dict(expectedMinutes=12,observedMinutes=4,missingMinutes=8,complete=False,scope='requested-range'))
        self.assertEqual(chart_action(repo,'aggregate',{**x,'sessions':[[0,120000],[600000,720000]]})['quality']['missingMinutes'],0)
        with self.assertRaises(ValueError):chart_action(repo,'aggregate',{**x,'to':2**53})

    def test_clipped_bucket_and_replay(self):
        rows=[dict(t=i*60000,o=1,h=2,l=0,c=1,v=1) for i in (2,3)]
        calls=[]
        def read(k,lo,hi,limit,marker):
            calls.append(marker);return 7,rows
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='x',tf='M1')],bulk_read_fenced=read)
        x=dict(provider='moex',symbol='SBER',series='x',minutes=5,publication=7,**{'from':120000,'to':180000})
        b=chart_action(repo,'aggregate',x)['rows'][0]
        self.assertEqual(calls,[7]);self.assertFalse(b['complete']);self.assertTrue(b['requestComplete']);self.assertEqual(b['requestMissing'],0)
        with self.assertRaises(ValueError):chart_action(repo,'aggregate',{**x,'publication':8})
        with self.assertRaises(ValueError):chart_action(repo,'aggregate',{**x,'publication':True})

    def test_inclusive_range_limit(self):
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='x',tf='M1')],bulk_read_fenced=lambda *a:(7,[]))
        x=dict(provider='moex',symbol='SBER',series='x',minutes=5,**{'from':0,'to':19999*60000})
        self.assertEqual(chart_action(repo,'aggregate',x)['quality']['expectedMinutes'],20000)
        with self.assertRaises(ValueError):chart_action(repo,'aggregate',{**x,'to':20000*60000})

    def test_invalid_lookahead_values(self):
        rows=[dict(t=i*60000,o=1,h=2,l=0,c=1,v=1) for i in range(2001)]
        rows[-1]['h']=-1
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='x',tf='M1')],bulk_read_fenced=lambda *a:(7,rows))
        with self.assertRaisesRegex(ValueError,'OHLC'):chart_action(repo,'aggregate',dict(provider='moex',symbol='SBER',series='x',minutes=5,**{'from':0,'to':2000*60000}))
    def test_invalid_page_type(self):
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='x',tf='M1')],bulk_read_fenced=lambda *a:(7,None))
        with self.assertRaisesRegex(ValueError,'page type'):chart_action(repo,'aggregate',dict(provider='moex',symbol='SBER',series='x',minutes=5,**{'from':0,'to':60000}))

    def test_unaligned_lookahead(self):
        rows=[dict(t=i*60000,o=1,h=2,l=0,c=1,v=1) for i in range(2001)]
        rows[-1]['t']+=1
        repo=SimpleNamespace(bulk_lookup=lambda *a:[dict(series='x',tf='M1')],bulk_read_fenced=lambda *a:(7,rows))
        with self.assertRaisesRegex(ValueError,'Unaligned'):chart_action(repo,'aggregate',dict(provider='moex',symbol='SBER',series='x',minutes=5,**{'from':0,'to':2001*60000}))
