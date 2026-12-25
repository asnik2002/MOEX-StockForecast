import sys,unittest,datetime as dt
from pathlib import Path
from types import SimpleNamespace as O
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mt5archive.adapter import MT5,FRAMES,normalize_bars,normalize_ticks,date_ms
from mt5archive.store import Worker
from downloader.providers import Adapter,item,FLOOR,epoch
T=date_ms('2024-01-01')
B=dict(time=T//1000,open=1,high=2,low=.5,close=1.5,tick_volume=4,spread=2,real_volume=0)
K=dict(time_msc=T+1,bid=1,ask=1.1,last=0,volume_real=0,volume=0,flags=6)
class Fake:
    COPY_TICKS_ALL=0
    def __init__(self):
        self.server='Fixture';self.closed=False
        for i,f in enumerate(FRAMES):setattr(self,'TIMEFRAME_'+f,i)
    def initialize(self,*a,**k):return True
    def terminal_info(self):return O(connected=True,maxbars=10000,company='Fixture')
    def account_info(self):return O(server=self.server)
    def symbols_get(self):return [O(name='EURUSD'),O(name='XAUUSD')]
    def symbol_select(self,*a):return True
    def copy_rates_from(self,s,tf,date,count):
        assert date.tzinfo==dt.timezone.utc
        return [B]
    def copy_ticks_from(self,*a):return [K]
    def copy_ticks_range(self,*a):return [K,K]
    def shutdown(self):self.closed=True
class Conn:
    def __init__(self):self.calls=[]
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def execute(self,*a):self.calls.append(a)
class Repo:
    def __init__(self):self.c=Conn()
    def connect(self):return self.c
class Tests(unittest.TestCase):
    def test_all_frames(self):
        self.assertEqual(len(FRAMES),21)
        a=MT5(Fake(),'terminal','Fixture','a').connect()
        for f in FRAMES:self.assertEqual(a.bars('EURUSD',f,T,T+5000)[0][0][0],T)
        self.assertEqual(len(a.symbols()),2)
        self.assertEqual(a.first_tick('EURUSD',T),T+1)
        a.close();self.assertTrue(a.a.closed)
    def test_server_guard(self):
        f=Fake()
        with self.assertRaises(RuntimeError):MT5(f,'terminal','Wrong','a').connect()
        self.assertTrue(f.closed)
        a=MT5(Fake(),'terminal','Fixture','a').connect();a.a.server='Other'
        with self.assertRaises(RuntimeError):a.ticks('EURUSD',T,T+5000)
    def test_tick_duplicate_and_millisecond_window(self):
        a=MT5(Fake(),'terminal','Fixture','a').connect()
        r,n=a.ticks('EURUSD',T,T+1);self.assertEqual(n,2)
        self.assertEqual([x[2] for x in r],[1,2]);self.assertEqual(r[0][1],r[1][1])
        self.assertEqual(normalize_ticks([K],T+2,T+9),[])
    def test_invalid_bar(self):
        with self.assertRaises(ValueError):normalize_bars([{**B,'high':.2}],T,T)
    def test_independent_alor_and_tbank(self):
        x=item('SBER','SBER','TQBR','MOEX');x.update(firstD=T,first1=T)
        for source in ('alor','tbank'):
            f=Adapter(source).frames(x,FLOOR,epoch(),earliest=T)
            self.assertGreater(len(f),10)
            self.assertEqual(next(r for r in f if r['tf']==('S15' if source=='alor' else 'S10'))['lo'],FLOOR)
    def test_atomic_tick_and_bar_cursor(self):
        a=MT5(Fake(),'terminal','Fixture','a').connect();r=Repo();w=Worker(r,a,'r')
        with patch('mt5archive.store.jb',lambda x:x):
            w.step((1,'EURUSD','TICK',T+10,3600000,None,0,T,T+10))
            self.assertEqual(r.c.calls[-1][1][3],T+1)
            r.c.calls.clear()
            w.step((1,'EURUSD','TICK',T+10,3600000,T+1,0,T,T+10))
            self.assertIn('INSERT INTO moex477.tick',r.c.calls[0][0]);self.assertIn('coverage',r.c.calls[1][0]);self.assertEqual(r.c.calls[2][1][0],'done')
            r.c.calls.clear()
            w.step((2,'EURUSD','D1',T+10,3600000,None,0,T,T+10))
            self.assertIn('INSERT INTO moex477.bar',r.c.calls[0][0]);self.assertEqual(r.c.calls[-1][1][0],'done')
    def test_dense_split(self):
        a=MT5(Fake(),'terminal','Fixture','a').connect();a.ticks=lambda *x:([],100000)
        r=Repo();w=Worker(r,a,'r')
        w.step((1,'EURUSD','TICK',T+999,1000,T,0,T,T+999))
        self.assertEqual(len(r.c.calls),1);self.assertEqual(r.c.calls[0][1][2],500)
if __name__=='__main__':unittest.main(verbosity=2)
