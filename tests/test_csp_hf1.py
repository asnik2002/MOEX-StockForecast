import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from csp_audit import HTML,check,policy
from browser_origin import validate_origin,extend_policy
class CSPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.s=HTML.read_text(encoding='utf8')
    def test_exact(self):self.assertEqual(check(self.s),{'script-src':55,'style-src':14})
    def test_mutation(self):
        with self.assertRaises(AssertionError):check(self.s.replace('<script id="sf4-iss-source">','<script id="sf4-iss-source"> ',1))
    def test_reject(self):
        for x in ('https:','http://example.org','https://*.example.org','https://user@example.org','https://example.org/path','https://example.org?x=1','https://corsproxy.io','https://example.org:99999'):
            with self.subTest(x=x),self.assertRaises(ValueError):validate_origin(x)
    def test_extend(self):
        new=policy(extend_policy(self.s,['https://api.example.org']))
        old=policy(self.s)
        self.assertEqual(set(new.pop('connect-src')),set(old.pop('connect-src'))|{'https://api.example.org'})
        self.assertEqual(new,old)
if __name__=='__main__':unittest.main()
