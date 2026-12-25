"""Structural contract tests; no SQL or live browser claims."""
import ast,hashlib,sys,re,unittest,inspect
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.common import *
from repository445 import ArchiveFileGapRepository
from repository453 import GuardedEngineRepository
from repository456 import PolicyRepository
from server457 import PITHandler,allowed,role_for
from start import IntegrationHandler
CHAIN=('server457.py','server448.py','server447.py','server446.py','server427.py')
def routes():
    out=set()
    for f in CHAIN:
        tree=ast.parse((ROOT/'pgarchive'/f).read_text(encoding='utf8'))
        out.update(x.value.removeprefix('/archive/v1/') for x in ast.walk(tree) if isinstance(x,ast.Constant) and isinstance(x.value,str) and x.value.startswith('/archive/v1/') and x.value!='/archive/v1/history/import-')
    return out
def expected():
    h=HTML.read_text(encoding='utf8')
    # Explicit pg416.request, pg417.req, common req aliases for SQL routes.
    direct=set(re.findall(r"(?:pg416\.request|pg417\.req|\breq)\(\s*['\"]([^'\"]+)['\"]",h))
    direct={x for x in direct if x in ('catalog','health','marker','migrate-all','migrate','ingest','read','revisions') or x.startswith(('history/','bonds/','ledger/','source/','portfolio/','bulk/','event/','execution/','reference/','notices/','ticks/','trades/','instrument/'))}
    direct-={'history/import-'}
    for x in re.findall(r"\b(?:api|readAudit)\(\s*['\"]([a-z][a-z-]+)['\"]",h):
        direct.add('history/import-'+x)
    direct |= {'health','ingest','migrate','read','revisions','history/daily-compare','history/calendar-compare'}
    direct |= set('financial/'+x for x in ('action','coverage','evidence','evidence/get','observations','origin','origins','reconciliation','snapshots','variant','variant/get'))
    return direct
class Contract(unittest.TestCase):
    def test_route_coverage(self):
        missing=expected()-routes();self.assertFalse(missing,missing)
        self.assertIn('history/import-commit',routes())
    def test_health_flags_and_migrations(self):
        h=HTML.read_text(encoding='utf8')
        self.assertIn('[15,16].includes(health.version)',h)
        self.assertIn("http://127.0.0.1:8786",h)
        for flag in REQUIRED:
            self.assertIn('health.'+flag,h)
            self.assertTrue(any(flag in inspect.getsource(c) for c in PolicyRepository.__mro__ if c is not object),flag)
        for f in MIGRATIONS:self.assertTrue((ROOT/'pgarchive'/f).is_file(),f)
        self.assertTrue(issubclass(GuardedEngineRepository,ArchiveFileGapRepository))
        self.assertTrue(issubclass(PolicyRepository,GuardedEngineRepository))
        self.assertEqual(IntegrationHandler.html_file,HTML)
        self.assertIsNot(IntegrationHandler.api_dispatch,PITHandler.api_dispatch)
        self.assertFalse(allowed('auditor','/archive/v1/downloader/start'))
        for route in ('status','read','symbols'):
            self.assertTrue(allowed('operator','/archive/v1/mt5/'+route))
            self.assertFalse(allowed('auditor','/archive/v1/mt5/'+route))
    def test_reject(self):
        with self.assertRaises(RuntimeError):health_ok({'version':13})
        with self.assertRaises(RuntimeError):health_ok({'version':16})
        with self.assertRaises(RuntimeError):health_ok({'version':15,**dict.fromkeys(REQUIRED,True)})
        self.assertIsNone(role_for('Bearer bad','x','y'))
        self.assertEqual(role_for('Bearer x','x','y'),'operator')
        self.assertEqual(role_for('Bearer y','x','y'),'auditor')
        self.assertFalse(allowed('auditor','/archive/v1/ingest'))
        self.assertTrue(allowed('auditor','/archive/v1/history/import-status'))
    def test_syntax(self):
        for f in (ROOT/'pgarchive').glob('*.py'):ast.parse(f.read_text(encoding='utf8'),filename=str(f))
        for f in [*ROOT.glob('*.py'),*(ROOT/'tools').glob('*.py'),*(ROOT/'tests').glob('*.py')]:ast.parse(f.read_text(encoding='utf8'),filename=str(f))
if __name__=='__main__':
    print('Static archive route count:',len(routes()),'recognized client routes:',len(expected()))
    unittest.main(verbosity=2)
