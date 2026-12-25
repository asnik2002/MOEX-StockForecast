import unittest
from types import SimpleNamespace
from chartpro.service import chart_action
class WindowTests(unittest.TestCase):
 def test_window(self):
  calls=[]
  def read(*args):
   calls.append(args);return [{'t':i} for i in range(501)]
  repo=SimpleNamespace(bulk_lookup=lambda *a:[{'series':'s'}],bulk_read_latest=read)
  x=dict(provider='moex',symbol='SBER',series='s',**{'from':0,'to':1000})
  result=chart_action(repo,'window',x)
  self.assertEqual(calls,[('s',0,1000,501)])
  self.assertEqual(len(result['rows']),500);self.assertEqual(result['rows'][0]['t'],1);self.assertTrue(result['hasOlder'])
  for limit in (0,2001,True,'500'):
   with self.assertRaises(ValueError):chart_action(repo,'window',dict(x,limit=limit))
  with self.assertRaises(ValueError):chart_action(repo,'window',dict(x,series='wrong'))
 def test_short(self):
  repo=SimpleNamespace(bulk_lookup=lambda *a:[{'series':'s'}],bulk_read_latest=lambda *a:[{'t':1}])
  self.assertFalse(chart_action(repo,'window',dict(provider='moex',symbol='SBER',series='s',**{'from':0,'to':1000}))['hasOlder'])
