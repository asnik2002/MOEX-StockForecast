import sys,unittest,threading
from pathlib import Path
from types import SimpleNamespace as O
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from chartpro.service import chart_action,ident
from downloader.providers import epoch,D
class ChartTests(unittest.TestCase):
 def test_identifier(self):
    for v in ('https://evil.org/?x=1','A|B','A\nB','',None):
        with self.assertRaises(ValueError):ident(v)
    self.assertEqual(ident('msft.us'),'msft.us')
 def test_read_source(self):
    r=O(bulk_lookup=lambda p,s:[{'series':'exact'}] if (p,s)==('stooq','MSFT.US') else [],bulk_read=lambda *x:[{'t':1}])
    self.assertEqual(chart_action(r,'read',{'provider':'stooq','symbol':'msft.us','series':'exact','from':0,'to':2})['rows'],[{'t':1}])
    with self.assertRaises(ValueError):chart_action(r,'read',{'provider':'alpaca','symbol':'MSFT','series':'exact','from':0,'to':2})
 def test_operator_only(self):
    from server457 import allowed
    self.assertFalse(allowed('auditor','/archive/v1/charts/fetch'))
 def test_busy_no_call(self):
    g=threading.Lock();g.acquire();e=O(adapters={'alpaca':None},interrupted=lambda:False,blocked=False,disk=O(status=lambda:{'state':'ok'}),provider_gates={'alpaca':g})
    try:
        with self.assertRaisesRegex(ValueError,'busy'):chart_action(O(background=e),'fetch',{'provider':'alpaca','symbol':'MSFT','tf':'D1','from':epoch()-D,'to':epoch()})
    finally:g.release()
 def test_unknown_provider(self):
    with self.assertRaises(ValueError):chart_action(O(),'lookup',{'provider':'untrusted','symbol':'MSFT'})
if __name__=='__main__':unittest.main()
