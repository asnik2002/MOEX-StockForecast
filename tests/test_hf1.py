"""HF1 deterministic fairness, cursor compatibility, and UI regressions; no real DB."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from downloader.engine import Queue,FAIR_LANES,lane_order,catalog_mark,initial_d1_tail,remaining_hi
from downloader.providers import D,frame,item
class Result:
    def __init__(self,value=None):self.value=value
    def fetchone(self):return self.value
class FakeConnection:
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def execute(self,sql,args=()):
        if sql.startswith('SELECT id::text,options'):return Result(('fixture-run',{}))
        if 'FROM moex476.task' in sql:
            if "kind='catalog'" in sql:k='catalog';p={}
            elif "kind='discover'" in sql:k='discover';p={}
            elif "priority=0" in sql:k='history';p={'frame':{'tf':'D1'}}
            else:k='history';p={'frame':{'tf':'M1'}}
            return Result((args[2]+1,k,p,0,"claim-stamp"))
        return Result()
class Repo:
    def connect(self):return FakeConnection()
class HF(unittest.TestCase):
    def test_fair_actual_claim_saturated(self):
        q=Queue(Repo());out=[]
        for _ in range(80):
            t=q.claim('alor');out.append(t['payload'].get('frame',{}).get('tf',t['kind']))
        self.assertEqual(out.count('D1'),50);self.assertEqual(out.count('discover'),10)
        self.assertEqual(out.count('catalog'),10);self.assertEqual(out.count('M1'),10)
        self.assertEqual(out[0:4],['D1','discover','D1','catalog'])
    def test_lanes_fallback(self):
        for i in range(8):self.assertEqual(set(lane_order(i)),{'catalog','discover','d1','other'})
    def test_catalog_page_order_independent(self):
        a=item('SBER','SBER','TQBR','MOEX');b=item('GAZP','GAZP','TQBR','MOEX')
        self.assertEqual(catalog_mark([a,b]),catalog_mark([b,a,a]))
        self.assertNotEqual(catalog_mark([a]),catalog_mark([b]))
    def test_tail_preserves_original_history(self):
        f=frame('D1','D',730*D,1,3650*D,'fixture');p={'frame':f,'cursor':1,'offset':0,'earliest':None}
        lo,hi=initial_d1_tail('alor',p)
        self.assertEqual(hi,f['hi']);self.assertEqual(hi-lo+1,365*D)
        saved={**p,'hf1_tail_lo':lo}
        self.assertEqual(remaining_hi(saved)+1,lo);self.assertEqual(saved['cursor'],f['lo'])
        self.assertIsNone(initial_d1_tail('alor',saved))
        self.assertIsNone(initial_d1_tail('moex',p))
        self.assertIsNone(initial_d1_tail('alor',{**p,'cursor':10}))
        self.assertIsNone(initial_d1_tail('alor',{**p,'hf1_tail_skip':True}))
    def test_ui_contract(self):
        h=(Path(__file__).resolve().parents[1]/'dist/MOEX_StockForecast_040_4_78.html').read_text(encoding='utf8')
        for x in ['id="bg476Global"','setInterval(()=>{void bg476Poll()},12000)','grid-column:1/-1!important','Экспортировать только IndexedDB','python backup478.py backup MOEX_478_full.dump','if(!result.total)throw Error']:
            self.assertIn(x,h)
if __name__=='__main__':unittest.main(verbosity=2)
