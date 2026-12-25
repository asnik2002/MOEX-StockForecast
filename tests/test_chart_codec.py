import unittest,base64,struct,math
from types import SimpleNamespace
from chartpro.codec import encode_columns
from chartpro.service import chart_action
class CodecTests(unittest.TestCase):
 def test_roundtrip(self):
    rows=[dict(t=1,o=2,h=4,l=1,c=3,v=None),dict(t=2,o=3,h=5,l=2,c=4,v=0)]
    x=encode_columns(rows);v=struct.unpack('<12d',base64.b64decode(x['data']));self.assertEqual(v[:10],(1,2,2,3,4,5,1,2,3,4));self.assertTrue(math.isnan(v[10]));self.assertEqual(v[11],0)
    repo=SimpleNamespace(bulk_lookup=lambda *a:[{'series':'x'}],bulk_read=lambda *a:rows)
    q=dict(provider='moex',symbol='SBER',series='x',**{'from':0,'to':2})
    self.assertEqual(chart_action(repo,'read',q)['rows'],rows)
    self.assertEqual(chart_action(repo,'read',{**q,'format':'ohlcv-f64le-v1'})['columns'],x)
    with self.assertRaises(ValueError):chart_action(repo,'read',{**q,'format':'bad'})
 def test_invalid(self):
    with self.assertRaises(ValueError):encode_columns([dict(t=1,o=float('inf'),h=4,l=1,c=3,v=None)])
 def test_order_and_bounds(self):
    r=dict(t=1,o=2,h=4,l=1,c=3,v=None)
    for rows in ([r,r],[r,{**r,'t':0}],[{**r,'h':1}],[{**r,'l':4}]):
        with self.assertRaises(ValueError):encode_columns(rows)
