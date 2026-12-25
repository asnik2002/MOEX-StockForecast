import sys,json,re,hashlib,unittest
from pathlib import Path
from types import SimpleNamespace
from contextlib import nullcontext
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'pgarchive')]
from downloader.newsarchive481 import normalize,action
from extended_model import record
from server457 import allowed
from start import dispatch476
HTML=next((ROOT/'dist').glob('*.html'))
SEED=json.loads((ROOT/'evidence/NEWS_481_SEED.json').read_text(encoding='utf8'))
class Fake:
    def __init__(self): self.events={}
    def connect(self):return nullcontext(self)
    def lock(self,c):pass
    def execute(self,sql,args):
        if 'logical_key=ANY' in sql:
            rows=[(k,json.dumps(v),'mock') for k,v in self.events.items() if k in args[0]]
        else:
            lo,hi,t,_=args
            rows=[(json.dumps(v),'mock') for v in self.events.values() if lo<=v['payload']['date']<=hi and (t=='all' or t in v['payload']['tickers'])]
        return SimpleNamespace(fetchall=lambda:rows)
    def decode(self,r):return json.loads(r[0])
    def put_many(self,c,events):
        for e in events:self.events[e['key']]=e['payload']
        return ['inserted']*len(events)
class Archive481(unittest.TestCase):
    def test_seed(self):
        h=HTML.read_text(encoding='utf8')
        seed=h[h.index('const SEED='):h.index('const SEED=')+2500].split('];',1)[0]
        tickers=set(re.findall(r"\['([A-Z0-9]+)',",seed))
        self.assertEqual(len(tickers),20)
        self.assertEqual(tickers,{t for e in SEED for t in normalize(e)['tickers']})
        self.assertGreaterEqual(len(SEED),18)
    def test_put_idempotent_and_read(self):
        r=Fake();x=SEED[0]
        self.assertEqual(action(r,'put',{'rows':[x]})['inserted'],1)
        self.assertEqual(action(r,'put',{'rows':[x]})['inserted'],0)
        self.assertEqual(action(r,'read',{'from':'1900-01-01','to':'2099-01-01','ticker':x['tickers'][0]})['rows'],[normalize(x)])
        self.assertEqual(action(r,'read',{'from':'1900-01-01','to':'2099-01-01','ticker':'UNKNOWN'})['rows'],[])
    def test_invalid(self):
        for changed in ({'date':'2024-02-30'},{'url':'https://u:p@host.example/'},{'url':'https://host.example/?token=secret'},{'url':'javascript:alert(1)'},{'tickers':['bad ticker']}):
            with self.assertRaises(ValueError):normalize({**SEED[0],**changed})
    def test_operator_route(self):
        self.assertTrue(allowed('operator','/archive/v1/news-archive/put'))
        self.assertFalse(allowed('auditor','/archive/v1/news-archive/put'))
    def test_server_signatures(self):
        h=HTML.read_text(encoding='utf8')
        for p in ('moex','alor','finam','tbank'):
            sig=hashlib.sha256(json.dumps(['background476-v1',p],separators=(',',':')).encode()).hexdigest()
            self.assertIn('"'+p+'":"'+sig+'"',h)
if __name__=='__main__':unittest.main()
