import unittest
from types import SimpleNamespace
from chartpro.service import chart_action
class FenceTests(unittest.TestCase):
    def test_forward(self):
        calls=[]
        def read(*args):
            calls.append(args);return 42,[{'t':1},{'t':2}]
        repo=SimpleNamespace(bulk_lookup=lambda *a:[{'series':'exact'}],bulk_read_fenced=read)
        x=dict(provider='moex',symbol='SBER',series='exact',**{'from':0,'to':10},limit=1)
        self.assertEqual(chart_action(repo,'forward',x),dict(rows=[{'t':1}],series='exact',hasNewer=True,publication=42))
        chart_action(repo,'forward',{**x,'publication':42});self.assertEqual(calls[-1],('exact',0,10,2,42))
        for bad in (True,-1,1.5,'42',2**53):
            with self.assertRaises(ValueError):chart_action(repo,'forward',{**x,'publication':bad})
