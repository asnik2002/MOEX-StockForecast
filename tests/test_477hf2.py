import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from downloader.stability import transient,describe
class ConnectionTimeout(Exception):pass
class Tests(unittest.TestCase):
 def test_connection_timeout(self):self.assertTrue(transient(ConnectionTimeout('secret')))
 def test_stack_redaction(self):
  try:raise ConnectionTimeout('secret')
  except Exception as e:self.assertNotIn('secret',str(describe(e)));self.assertTrue(describe(e)['stack'])
 def test_permanent(self):self.assertFalse(transient(ValueError('bad schema')))
if __name__=='__main__':unittest.main()
