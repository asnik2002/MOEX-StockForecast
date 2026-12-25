import sys,pathlib,unittest,copy
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'pgarchive'))
from execution455 import estimate
from model import digest
from server455 import allowed
def fixture():
    s={'provider':'moex','board':'TQBR','ticker':'QA'};a={'state':'READY','source':s,'request':{'adjustment':'raw','base':{'isin':'US0378331005','originId':1,'to':'2025-01-01'}},'origin':{'cutoff':'2025-01-01T20:00:00Z','publication':1},'rows':[{'date':'2025-01-01'}],'rawReport':{'rows':[{'currency':'RUB'}]}}
    b=copy.deepcopy(a);b['request']['base'].update(originId=2,to='2025-01-02');b['origin']={'cutoff':'2025-01-02T20:00:00Z','publication':2};b['rows'].append({'date':'2025-01-02'});b['rawReport']['calendarProof']=[{'date':'2025-01-02','intervals':[{'open':'2025-01-02T07:00:00Z','close':'2025-01-02T15:00:00Z'}]}]
    t=[]
    for i,tm,px in [('1','10:00:01','100'),('2','17:59:59','110')]:
        v={'id':i,'board':'TQBR','time':tm,'price':px,'quantity':1000};t.append({'trade':v,'sha256':digest(v),'publication':2,'knownAt':'2025-01-02T16:00:00Z'})
    terms=dict(quantity=10,lotSize=10,participationBps=1000,slippageBps=10,feeBps=10,capitalMinor=200000,windowMinutes=5)
    return a,b,t,terms
class Test(unittest.TestCase):
    def test_reference(self):
        a,b,t,k=fixture();r=estimate(a,b,t,k);p=r['packet'];self.assertEqual(p['state'],'REFERENCE_ONLY');self.assertEqual(p['buy']['grossMinor'],100100);self.assertEqual(p['sell']['grossMinor'],109890);self.assertEqual(r['packetSha256'],digest(p));self.assertFalse(p['productionReady'])
    def test_limits(self):
        for key,value in [('quantity',11),('participationBps',1),('capitalMinor',1),('lotSize',0)]:
            a,b,t,k=fixture();k[key]=value
            with self.assertRaises(ValueError):estimate(a,b,t,k)
    def test_integrity_and_visibility(self):
        for change in ('hash','future','empty','wrong_board','outside'):
            a,b,t,k=fixture()
            if change=='hash':t[0]['sha256']='0'*64
            if change=='future':t[0]['publication']=3
            if change=='empty':t=[]
            if change=='wrong_board':t[0]['trade']['board']='X';t[0]['sha256']=digest(t[0]['trade'])
            if change=='outside':t[0]['trade']['time']='09:59:59';t[0]['sha256']=digest(t[0]['trade'])
            with self.assertRaises(ValueError):estimate(a,b,t,k)
    def test_decision_before_open(self):
        a,b,t,k=fixture();a['origin']['cutoff']='2025-01-02T08:00:00Z'
        with self.assertRaises(ValueError):estimate(a,b,t,k)
    def test_ledger(self):
        a,b,t,k=fixture();events=[dict(id=str(i),type=kind,isin=a['request']['base']['isin'],currency='RUB',sessionDate='2025-01-02',quantity='10',price='100',fee='1') for i,kind in enumerate(('BUY','SELL'))];s=dict(events=events,head='x',origin=b['origin'],account='A')
        self.assertEqual(estimate(a,b,t,k,(s,['0','1']))['packet']['reconciliation']['events'],events)
        with self.assertRaises(ValueError):estimate(a,b,t,k,(s,['1','0']))
    def test_access(self):
        self.assertFalse(allowed('auditor','/archive/v1/history/import-execution-reference'))
        self.assertTrue(allowed('operator','/archive/v1/history/import-execution-reference'))
if __name__=='__main__':unittest.main(verbosity=2)
