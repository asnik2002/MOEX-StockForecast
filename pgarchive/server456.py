"""Loopback operator and read-only journal auditor session tokens."""
import argparse,getpass,os,secrets,hmac,json
from server448 import EvidenceHandler,dispatch448,ThreadingHTTPServer,ROOT,ORIGIN
from server427 import MAX
from repository456 import PolicyRepository
from model import need
AUDIT=frozenset('/archive/v1/history/import-'+p for p in ('status','history','page','verify','reconcile','coverage','export','batch-integrity','remediation','remediation-delta','model-readiness','model-run','guarded-input','pit-input','policy-history','policy-pit'))
def role_for(auth,operator,auditor):
    if hmac.compare_digest(auth.encode(),('Bearer '+operator).encode()):return 'operator'
    if auditor and hmac.compare_digest(auth.encode(),('Bearer '+auditor).encode()):return 'auditor'
    return None
def allowed(role,path):return role=='operator' or role=='auditor' and path in AUDIT
def dispatch456(repo,path,x):
    if path=='/archive/v1/history/import-page':return repo.import_page(x)
    if path=='/archive/v1/history/import-verify':return repo.import_verify(x)
    if path=='/archive/v1/history/import-reconcile':return repo.import_reconcile(x)
    if path=='/archive/v1/history/import-coverage':return repo.import_coverage(x)
    if path=='/archive/v1/history/import-export':return repo.import_export(x)
    if path=='/archive/v1/history/import-batch-integrity':return repo.import_batch_integrity(x)
    if path=='/archive/v1/history/import-remediation':return repo.import_remediation(x)
    if path=='/archive/v1/history/import-remediation-delta':return repo.import_remediation_delta(x)
    if path=='/archive/v1/history/import-model-readiness':return repo.import_model_readiness(x)
    if path=='/archive/v1/history/import-model-run':return repo.import_model_run(x)
    if path=='/archive/v1/history/import-guarded-input':return repo.import_guarded_input(x)
    if path=='/archive/v1/history/import-pit-input':return repo.import_pit_input(x)
    if path=='/archive/v1/history/import-execution-reference':return repo.import_execution_reference(x)
    if path=='/archive/v1/history/import-policy-history':return repo.policy_history(x)
    if path=='/archive/v1/history/import-policy-append':return repo.policy_append(x)
    if path=='/archive/v1/history/import-policy-pit':return repo.policy_pit(x)
    if path=='/archive/v1/history/import-policy-execution':return repo.policy_execution(x)
    return dispatch448(repo,path,x)
class PITHandler(EvidenceHandler):
    api_dispatch=staticmethod(dispatch456)
    html_file=ROOT/'dist/MOEX_StockForecast_040_4_56.html'
    def do_POST(self):
        if not self.valid_host() or self.headers.get('Origin')!=ORIGIN or self.headers.get('Sec-Fetch-Site') not in (None,'same-origin'):
            self.reply(403,{'error':'origin rejected'});return
        role=role_for(self.headers.get('Authorization',''),self.server.token,getattr(self.server,'audit_token',None))
        if not role:self.reply(401,{'error':'authorization required'});return
        if not allowed(role,self.path):self.reply(403,{'error':'auditor read-only journal access'});return
        try:
            need(self.headers.get_content_type()=='application/json' and not self.headers.get('Transfer-Encoding'),'JSON only')
            n=int(self.headers.get('Content-Length','0'));need(0<n<=MAX,'body limit')
            raw=self.rfile.read(n);need(len(raw)==n,'incomplete body')
            x=json.loads(raw,parse_constant=lambda s: (_ for _ in ()).throw(ValueError('non-finite JSON')))
            need(isinstance(x,dict),'object required')
            self.reply(200,self.api_dispatch(self.server.repo,self.path,x))
        except (ValueError,TypeError,KeyError,OverflowError) as e:self.reply(400,{'error':str(e)[:200]})
        except Exception:self.reply(503,{'error':'PostgreSQL operation failed; inspect local database diagnostics'})
def main():
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');a=p.parse_args()
    repo=PolicyRepository(os.environ.get('MOEX456_DSN') or getpass.getpass('PostgreSQL DSN (hidden): '))
    print(repo.health(),flush=True)
    if a.check:return
    s=ThreadingHTTPServer(('127.0.0.1',8786),PITHandler);s.repo=repo;s.token=secrets.token_urlsafe(32);s.audit_token=secrets.token_urlsafe(32)
    print('Open '+ORIGIN+' / Operator token: '+s.token+' / Audit token: '+s.audit_token,flush=True)
    try:s.serve_forever()
    except KeyboardInterrupt:pass
    finally:s.server_close()
if __name__=='__main__':main()
