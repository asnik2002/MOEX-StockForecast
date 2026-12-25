import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dividends.providers import Adapter,observation,amount,date
from dividends.service import hash_json
class Transport:
    def __init__(self,payload):self.payload=payload;self.calls=[]
    def call(self,*a,**k):self.calls.append((a,k));return self.payload
class Dividends(unittest.TestCase):
    def test_moex_contract(self):
        r=observation('moex','SBER',{'secid':'SBER','registryclosedate':'2024-07-11','value':'33.3','currencyid':'SUR'})
        self.assertEqual(r['record'],'2024-07-11');self.assertIsNone(r['payment']);self.assertIsNone(r['lastBuy']);self.assertEqual(r['currency'],'RUB')
        self.assertEqual(r['status'],'observed')
    def test_tbank_contract(self):
        r=observation('tbank','uid',{'dividendNet':{'units':'3','nano':100000001,'currency':'rub'},'recordDate':'2024-07-11T00:00:00Z','paymentDate':'2024-07-22T00:00:00Z','lastBuyDate':'2024-07-10T00:00:00Z','dividendType':'Cancelled'})
        self.assertEqual(r['amount'],'3.100000001');self.assertEqual(r['payment'],'2024-07-22');self.assertEqual(r['status'],'cancelled')
    def test_invalid(self):
        for x in ('NaN','Infinity',-1,True,{'units':'1.1','nano':0}):
            with self.assertRaises((ValueError,ArithmeticError)):amount(x)
        with self.assertRaises(ValueError):date('2024-02-30')
        with self.assertRaises(ValueError):observation('moex','SBER',{'secid':'GAZP','registryclosedate':'2024-07-11','value':1,'currencyid':'RUB'})
    def test_catalogue_page(self):
        a=Adapter('moex');a.t=Transport({'securities':{'columns':['SECID','SHORTNAME','ISIN'],'data':[['SBER','Сбербанк','RU0009029540']]}})
        rows,n=a.catalogue(0);self.assertEqual(n,1);self.assertEqual(rows[0][0],'SBER')
        self.assertEqual(a.t.calls[0][0][1]['start'],0)
    def test_moex_single_response(self):
        a=Adapter('moex');a.t=Transport({'dividends':{'columns':['secid','registryclosedate','value','currencyid'],'data':[['SBER','2024-07-11',33.3,'RUB']]}})
        rows,n=a.events('SBER','SBER',0);self.assertIsNone(n);self.assertEqual(len(rows),1)
    def test_tbank_year(self):
        a=Adapter('tbank','secret');a.t=Transport({'dividends':[]});rows,n=a.events('uid','uid',2024);self.assertEqual(n,2025)
        self.assertEqual(a.t.calls[0][1]['body']['instrumentId'],'uid')
        self.assertEqual(a.t.calls[0][1]['body']['from'],'2024-01-01T00:00:00Z')
    def test_hash(self):
        self.assertEqual(hash_json({'a':1,'b':2}),hash_json({'b':2,'a':1}))
    def test_routes(self):
        from start import dispatch476
        from server457 import allowed
        from types import SimpleNamespace
        repo=SimpleNamespace(dividends=SimpleNamespace(action=lambda a,x:(a,x)))
        for action in ('ensure','status','read','companies','start','pause','resume'):
            path='/archive/v1/dividends/'+action
            self.assertEqual(dispatch476(repo,path,{}),(action,{}));self.assertFalse(allowed('auditor',path))
    def test_schema_isolation(self):
        s=(Path(__file__).resolve().parents[1]/'dividends/schema.sql').read_text()
        self.assertNotIn('ALTER TABLE moex47',s);self.assertIn('GRANT SELECT,INSERT ON moex479.event',s)
        self.assertNotIn('DELETE',s.upper())
if __name__=='__main__':unittest.main()
