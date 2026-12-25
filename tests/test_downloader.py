"""Deterministic API contract and queue unit tests: no market data/network, no working DB."""
import sys,unittest,datetime as dt
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.common import ROOT
from downloader.providers import *
from downloader.engine import options,Queue,key
from extended_model import record
from start import dispatch476
class FakeNet:
    def __init__(self,*responses):self.responses=list(responses);self.calls=[];self.count=0;self.token='fixture';self.delay=.5
    def call(self,path,params=None,body=None,auth=True):
        self.count+=1;self.calls.append((path,params,body))
        return self.responses.pop(0)
def blk(k,cols,rows):return {k:{'columns':cols,'data':rows}}
def sample(t):return dict(time=t,open=10,high=11,low=9,close=10,volume=5)
class Tests(unittest.TestCase):
    def test_old_invalid_queue(self):
        o=options({'providers':['moex'],'from':'','to':'2024-01-03'},['moex'])
        self.assertEqual(o['lo'],0);self.assertGreater(o['hi'],0)
        with self.assertRaises(ValueError):options({'providers':['moex'],'from':'1970-01-01'},['moex'])
        self.assertGreater(options({'providers':['moex'],'from':'1970-01-02'},['moex'])['lo'],0)
    def test_moex_market_and_listings(self):
        n=FakeNet({**blk('engines',['id','name'],[[1,'stock']]),**blk('markets',['trade_engine_id','market_name'],[[1,'shares'],[1,'bonds']])},blk('securities',['SECID','BOARDID'],[['SBER','TQBR']]),blk('listing',['SECID','BOARDID'],[['OLD','TQBR']]))
        a=Adapter('moex',transport=n);plan=a.plan();self.assertEqual(plan,[['stock','bonds'],['stock','shares']])
        x,nxt,bad=a.catalog(dict(group=1,offset=0,plan=plan,single=True));self.assertEqual(x[0]['ticker'],'SBER');self.assertEqual(nxt['offset'],1)
        x,_,_=a.catalog(dict(group=1,offset=0,plan=plan,single=True,historic=True));self.assertEqual(x[0]['ticker'],'OLD')
        self.assertIn('history/',n.calls[-1][0])
    def test_moex_borders_pages(self):
        x=item('SBER','SBER','TQBR','shares','stock');date='2024-01-02'
        t=ms(date+'T00:00:00+03:00')
        n=FakeNet(blk('borders',['begin','end','interval'],[[date+' 00:00:00',date+' 23:59:59',24],[date+' 10:00:00',date+' 18:00:00',1]]),
            blk('candles',['begin','open','high','low','close','volume'],[[date+' 00:00:00',10,11,9,10,5]]),blk('candles',['begin'],[]))
        a=Adapter('moex',transport=n);f=a.frames(x,0,epoch());self.assertEqual(f[0]['tf'],'D1');self.assertEqual(f[0]['lo'],t)
        rows,size,more,split=a.page(x,f[0],t,t+D-1);self.assertEqual(len(rows),1);self.assertTrue(more);self.assertFalse(split)
        self.assertEqual(a.page(x,f[0],t,t+D-1,1),([],0,False,False))
        self.assertEqual(n.calls[-1][1]['start'],1)
    def test_alor_independent_timeframes(self):
        a=Adapter('alor',transport=FakeNet());x=item('SBER','SBER','TQBR','MOEX');earliest=ms('2020-01-01')
        self.assertGreater(len(a.frames(x,FLOOR,epoch())),10)
        frames=a.frames(x,FLOOR,epoch(),earliest=earliest)
        self.assertEqual(frames[0]['tf'],'D1');self.assertEqual(next(f for f in frames if f['tf']=='S15')['lo'],FLOOR)
        self.assertEqual(next(f for f in a.frames(x,FLOOR,epoch(),exhaustive=True) if f['tf']=='S15')['lo'],FLOOR)
    def test_alor_next_hint(self):
        a=Adapter('alor',transport=FakeNet({'history':[],'next':1704240000}))
        x=item('SBER','SBER','TQBR','MOEX');f=frame('D1','D',D,0,epoch(),'test')
        self.assertEqual(a.page(x,f,1704067200000,1704153600000),([],0,False,False))
        self.assertEqual(a.next_hint,1704240000000)
    def test_tbank_catalog_and_limit(self):
        r={'ticker':'SBER','uid':'uid1','classCode':'TQBR','first1minCandleDate':'2024-01-02T07:00:00Z','first1dayCandleDate':'2020-01-01T00:00:00Z'}
        a=Adapter('tbank',transport=FakeNet({'instruments':[r]},{'candles':[sample(1704067200)]*1000}))
        x,_,_=a.catalog(dict(group=0,offset=0,single=True));self.assertEqual(x[0]['symbol'],'uid1')
        fs=a.frames(x[0],FLOOR,epoch());self.assertEqual(fs[0]['tf'],'D1')
        self.assertTrue(a.page(x[0],fs[0],1704067200000,1704153600000)[3])
    def test_finam_decimal(self):
        self.assertEqual(num({'value':'123.45'}),123.45)
        self.assertEqual(num({'units':'12','nano':500000000}),12.5)
        with self.assertRaises(ValueError):num({'unexpected':123})
    def test_finam_empty(self):
        a=Adapter('finam',transport=FakeNet({'bars':[]}));a.jwt_time=__import__('time').monotonic()
        x=item('SBER','SBER@MISX','MISX','assets');f=a.frames(x,0,epoch())[0]
        self.assertEqual(a.page(x,f,f['lo'],f['hi']),([],0,False,False))
    def test_malformed_rejected(self):
        with self.assertRaises(ProviderError):normalize([dict(sample(1704067200),low=12)],0,epoch())
        with self.assertRaises(ProviderError):normalize([sample(1704067200),dict(sample(1704067200),close=10.5)],0,epoch())
        with self.assertRaises(ProviderError):normalize([None],0,epoch())
    def test_schema16_contract(self):
        x=item('SBER','SBER','TQBR','shares','stock');f=frame('D1','24',D,0,epoch(),'test')
        m=meta('moex',x,f);s=series(m)
        b=normalize([sample(1704067200)],0,epoch())[0]
        self.assertEqual(record('bulk/bars',{**b,'series':s})['series'],s)
        self.assertNotEqual(s,series(meta('alor',x,f)))
        self.assertEqual(record('bulk/meta',{**m,'series':s,'seen':1,'from':b['t'],'to':b['t'],'covered':[[b['t'],b['t']]]})['key'],s)
    def test_options_validation(self):
        for p in [[],['moex','moex'],['other'],[{}]]:
            with self.assertRaises(ValueError):options({'providers':p},['moex'])
        with self.assertRaises(ValueError):options({'providers':['moex'],'exhaustive':'yes'},['moex'])
    def test_dispatch(self):
        class R:
            class background:
                @staticmethod
                def action(p,x):return p,x
        self.assertEqual(dispatch476(R(),'/archive/v1/downloader/status',{}),('status',{}))
if __name__=='__main__':unittest.main(verbosity=2)
