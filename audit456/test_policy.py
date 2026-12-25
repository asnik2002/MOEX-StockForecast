import pathlib,sys,unittest,copy
sys.path[:0]=[str(pathlib.Path(__file__).resolve().parents[1]/'pgarchive'),str(pathlib.Path(__file__).resolve().parents[1]/'audit455')]
from model import key,digest
from policy456 import envelope,validate_chain,effective
from execution455 import estimate
from execution456 import convert_reference
from server456 import allowed
from test_execution import fixture
from backup456 import TABLES,FORMAT,TARGET
K=key(dict(provider='moex',ticker='QA',group='shares',board='TQBR',variant='a'*64,interval='D1'))
def config():
    return dict(enabled=True,isin='US0378331005',allowedProviders=['moex'],minBars=80,maxJumpPct=30,horizon=1,trainBars=[80,120],lotSize=10,lotValidFrom='2025-01-01',lotValidTo='2025-01-31',currency='RUB',accountCurrency='USD',fx=dict(rate='0.01',observedAt='2025-01-01T10:00:00Z',validUntil='2025-01-02T00:00:00Z',sourceRef='synthetic-reviewed-FX'),reviewRef='synthetic lot review')
def rev(p=None):
    e=envelope(K,1,None,p or config());return dict(document=e,sha256=digest(e),publication=1,knownAt='2025-01-01T18:00:00Z')
def native():
    a,b,t,k=fixture()
    for x in (a,b):
        x['request']['base'].update(key=K,policy={'minBars':80,'maxJumpPct':30,'mode':'forecast'});x['request']['allowedProviders']=['moex']
        x['rawReport']['rows'][-1]['volume']=2000
    w=estimate(a,b,t,k);return {**w,'inputs':dict(prior=a,later=b,tape=t,ledger=None)}
class Test(unittest.TestCase):
    def test_chain(self):
        a=rev();p=config();p['lotSize']=20;e=envelope(K,2,a['sha256'],p);b=dict(document=e,sha256=digest(e))
        self.assertEqual(validate_chain([a,b]),b['sha256'])
        with self.assertRaises(ValueError):validate_chain([b])
        b['document']['policy']['lotSize']=30
        with self.assertRaises(ValueError):validate_chain([a,b])
    def test_strict(self):
        for field,value in [('allowedProviders',['finam']),('trainBars',[100,80]),('lotSize',True),('isin','BAD'),('lotValidTo','2024-01-01'),('fx',None)]:
            p=config();p[field]=value
            with self.assertRaises(ValueError):rev(p)
    def test_fx(self):
        w=native();r=convert_reference(w,rev(),2000);p=r['packet']
        self.assertEqual((p['buyMinor'],p['buyFeeMinor'],p['sellMinor'],p['sellFeeMinor']),(1001,2,1098,2))
        self.assertEqual(p['pnlMinor'],93);self.assertFalse(p['productionReady']);self.assertEqual(p['tapeCoverage']['state'],'UNVERIFIED')
    def test_future_stale_and_cash(self):
        w=native()
        for field,v in [('observedAt','2025-01-01T21:00:00Z'),('validUntil','2025-01-01T19:00:00Z')]:
            p=config();p['fx'][field]=v
            with self.assertRaises(ValueError):convert_reference(w,rev(p),2000)
        a=rev();a['publication']=2
        with self.assertRaises(ValueError):convert_reference(w,a,2000)
        with self.assertRaises(ValueError):convert_reference(w,rev(),1000)
    def test_policy_effective(self):
        w=native();a=w['inputs']['prior']['request']
        self.assertEqual(effective(rev(),a,'2025-01-02')['lotSize'],10)
        with self.assertRaises(ValueError):effective(rev(),a,'2025-02-01')
        p=config();p['enabled']=False
        with self.assertRaises(ValueError):effective(rev(p),a,'2025-01-02')
        a['allowedProviders']=['finam']
        with self.assertRaises(ValueError):effective(rev(),a,'2025-01-02')
    def test_native_integrity(self):
        w=native();w['inputs']['tape'][0]['trade']['quantity']=999
        with self.assertRaises(ValueError):convert_reference(w,rev(),2000)
    def test_access_and_backup_contract(self):
        self.assertTrue(allowed('auditor','/archive/v1/history/import-policy-history'))
        self.assertFalse(allowed('auditor','/archive/v1/history/import-policy-append'))
        self.assertFalse(allowed('auditor','/archive/v1/history/import-policy-execution'))
        self.assertIn('moex456.policy_revision',TABLES);self.assertEqual(len(TABLES),46)
        self.assertFalse(TARGET.fullmatch('production'));self.assertTrue(TARGET.fullmatch('moex456_test_restore_qa'))
if __name__=='__main__':unittest.main(verbosity=2)
