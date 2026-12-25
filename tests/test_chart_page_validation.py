import unittest
from chartpro.service import validate_page,chart_action
from types import SimpleNamespace
class PageValidation(unittest.TestCase):
    def test_boundaries(self):
        validate_page([{'t':0},{'t':10}],0,10,2)
        for rows in ([{'t':-1}],[{'t':11}],[{'t':1},{'t':1}],[{'t':2},{'t':1}],[{'t':True}],[{}]):
            with self.assertRaises(ValueError):validate_page(rows,0,10,2)
        with self.assertRaises(ValueError):validate_page([{'t':0},{'t':1}],0,10,1)
    def test_fence(self):
        repo=SimpleNamespace(bulk_lookup=lambda *a:[{'series':'x'}],bulk_read_fenced=lambda *a:(8,[{'t':0}]))
        x=dict(provider='moex',symbol='SBER',series='x',publication=7,**{'from':0,'to':10})
        with self.assertRaisesRegex(ValueError,'Publication changed'):chart_action(repo,'forward',x)
