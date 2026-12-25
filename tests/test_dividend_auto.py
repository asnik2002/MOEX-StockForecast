"""First-open enrolment and exact history contract using a transaction double."""
from types import SimpleNamespace
from contextlib import contextmanager
from dividends.service import Service
import unittest

class FakeDB:
    def __init__(self,paused=True,jobs=False):
        self.paused=paused;self.jobs=jobs;self.ins=[];self.calls=[]
    @contextmanager
    def connect(self): yield self
    def execute(self,sql,args=()):
        self.calls.append((sql,args))
        rows=[]
        if sql.startswith('SELECT paused'):rows=[(self.paused,)]
        if sql.startswith('SELECT EXISTS'):rows=[(self.jobs,)]
        if sql.startswith('INSERT INTO moex479.job'):
            self.ins.append(args);self.jobs=True
        if sql.startswith('UPDATE moex479.control SET paused=false'):self.paused=False
        if 'WITH latest AS' in sql and 'filtered AS' in sql:
            rows=[('SBER','Сбербанк','RU0009029540',2,'2023-01-01','2027-07-01',None,'2027-07-01',None,{'amount':'12','currency':'RUB','record':'2027-07-01','source':'MOEX ISS'},1)]
        return SimpleNamespace(fetchone=lambda:rows[0],fetchall=lambda:rows)
class AutoDividend(unittest.TestCase):
    def service(self,db):
        s=Service.__new__(Service);s.repo=db;s.adapters={'moex':object()};s.health='online';return s
    def test_first_open_enrols_and_unpauses(self):
        d=FakeDB();s=self.service(d);result=s.action('ensure',{})
        self.assertFalse(result['paused']);self.assertEqual(d.ins,[('moex',)])
        self.assertTrue(any('FOR UPDATE' in q for q,_ in d.calls))
        self.assertTrue(any('ON CONFLICT' in q and "interval '1 day'" in q for q,_ in d.calls))
    def test_existing_pause_respected(self):
        d=FakeDB(True,True);s=self.service(d);self.assertTrue(s.action('ensure',{})['paused']);self.assertEqual(d.ins,[])
    def test_active_existing_queue_safe_reenrolment(self):
        d=FakeDB(False,True);s=self.service(d);s.action('ensure',{});self.assertEqual(d.ins,[('moex',)])
        with self.assertRaises(ValueError):s.action('ensure',{'provider':'tbank'})
    def test_company_summary(self):
        d=FakeDB();r=self.service(d).action('companies',{})
        self.assertEqual(r['total'],1);self.assertEqual(r['rows'][0]['lastAmount'],'12');self.assertIsNone(r['rows'][0]['nextPayment'])
        self.assertEqual(r['rows'][0]['nextRecord'],'2027-07-01')
    def test_exact_history(self):
        d=FakeDB();self.service(d).action('read',{'symbol':'SBER'})
        q,args=d.calls[-1];self.assertIn('i.symbol=%s',q);self.assertEqual(args[2:4],('SBER','SBER'))
        with self.assertRaises(ValueError):self.service(d).action('read',{'symbol':"SBER' OR 1=1"})
if __name__=='__main__':unittest.main()
