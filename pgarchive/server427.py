"""Loopback-only single-user bridge. No CORS, no SQL exposure, no provider credentials."""
import argparse, getpass, hmac, json, os, pathlib, secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from model import batch,migration,need
from repository426 import VerifiedRepository
from extended_model import uint,record

ROOT=pathlib.Path(__file__).resolve().parents[1]
ORIGIN='http://127.0.0.1:8786'
MAX=32*1024*1024
HTML=ROOT/'dist/MOEX_StockForecast_040_4_27.html'
def dispatch(repo,path,x):
    if path=='/archive/v1/source/verified-sync':return repo.verified_sync(x)
    if path=='/archive/v1/source/sync':return repo.sync(x)
    if path=='/archive/v1/source/head':return repo.sync_head(x)
    if path=='/archive/v1/source/parity':return repo.sync_snapshot(x)
    if path=='/archive/v1/source/import':return repo.source_import(x)
    if path=='/archive/v1/source/snapshot':return repo.source_snapshot(x)
    if path=='/archive/v1/ledger/context/revise':return repo.context_revise(x)
    if path=='/archive/v1/portfolio/tax':return repo.tax_append(x)
    if path=='/archive/v1/ledger/context':return repo.account_register(x)
    if path=='/archive/v1/ledger/preview':return repo.ledger_preview(x)
    if path=='/archive/v1/ledger/compensate':return repo.ledger_compensate(x)
    if path=='/archive/v1/portfolio/marks':return repo.mark_append(x)
    if path=='/archive/v1/portfolio/snapshot':return repo.portfolio_snapshot(x)
    if path=='/archive/v1/notices/append':return repo.notice_append(x)
    if path=='/archive/v1/notices/snapshot':return repo.notice_snapshot(x)
    if path=='/archive/v1/ledger/append':return repo.ledger_append(x)
    if path=='/archive/v1/ledger/snapshot':return repo.ledger_snapshot(x)
    if path=='/archive/v1/execution/register':return repo.execution_register(x)
    if path=='/archive/v1/execution/snapshots':return repo.execution_snapshots(x)
    if path=='/archive/v1/financial/origins':return repo.origins(x)
    if path=='/archive/v1/financial/snapshots':return repo.snapshots(x)
    if path=='/archive/v1/financial/reconciliation':return repo.review('reconciliation',x)
    if path=='/archive/v1/financial/coverage':return repo.review('coverage',x)
    if path=='/archive/v1/financial/evidence':return repo.evidence_import(x)
    if path=='/archive/v1/financial/evidence/get':return repo.evidence_get(x['evidenceId'])
    if path=='/archive/v1/financial/observations':return repo.observation_list(x)
    if path=='/archive/v1/financial/action':return repo.action_review(x)
    if path=='/archive/v1/financial/origin':return repo.origin_capture()
    if path=='/archive/v1/financial/variant/get':return repo.variant_get(x)
    if path=='/archive/v1/financial/variant':return repo.variant(x)
    if path=='/archive/v1/health': return repo.health()
    if path=='/archive/v1/read':
        p=x.get('publication')
        if p is not None:
            with repo.connect() as c:repo.check_marker(c,p)
        return repo.read(x['key'],x.get('asOf'),p) if p is not None else repo.read(x['key'],x.get('asOf'))
    if path=='/archive/v1/reference/register':return repo.register_reference(x['kind'],x['record'])
    if path=='/archive/v1/reference/revisions':return repo.reference_revisions(x['kind'],x['key'],x.get('after',0),x.get('limit',100))
    if path=='/archive/v1/reference/list':return repo.references(x['kind'],x.get('isin'),x.get('publication'),x.get('after',''),x.get('limit',100))
    if path=='/archive/v1/marker':return repo.marker()
    if path=='/archive/v1/event/get':return repo.get_event(x['namespace'],x['key'],x.get('publication'))
    if path=='/archive/v1/event/list':return repo.list_events(x['namespace'],x.get('publication'),x.get('after',''),x.get('limit',100))
    if path=='/archive/v1/event/revisions':return repo.event_revisions(x['namespace'],x['key'],x.get('after',0),x.get('limit',100))
    if path=='/archive/v1/event/snapshots':return repo.market_batch(x['records'])
    if path=='/archive/v1/event/put':return repo.market_put(x['record'])
    if path=='/archive/v1/instrument/register':return repo.register_instrument(x['instrument'])
    if path=='/archive/v1/trades/read':return repo.trade_page(x['provider'],x['market'],x['ticker'],x['session'],x.get('after','0'),x.get('limit',100),x.get('publication'))
    if path=='/archive/v1/ticks/commit':return repo.tick_commit(x.get('expected'),x['next'],x['chunk'])
    if path=='/archive/v1/bulk/get':return repo.bulk_get()
    if path=='/archive/v1/bulk/lookup':return repo.bulk_lookup(x['id'],x['ticker'])
    if path=='/archive/v1/bulk/read':return repo.bulk_read(x['series'],x['from'],x['to'],x.get('limit',5001))
    if path=='/archive/v1/bulk/commit':return repo.bulk_commit(x['job'],x.get('meta'),x.get('rows',[]),x.get('completed',False),x.get('covered'))
    if path=='/archive/v1/bulk/pair':return repo.bulk_pair(x['groups'])
    if path=='/archive/v1/migrate-all':
        need(type(x.get('preview')) is bool,'preview flag required')
        return repo.migrate_all(x['backup'],x['preview'],x.get('sha256'))
    if path=='/archive/v1/catalog': return repo.catalog()
    if path=='/archive/v1/revisions': return repo.revisions(x['key'],x['date'],x.get('limit',100),x.get('after',0))
    if path=='/archive/v1/ingest':
        b=batch(x); result=repo.write([b]);return {'receipt':result,'series':repo.read(b['key'])}
    if path=='/archive/v1/migrate':
        need(type(x.get('preview')) is bool,'preview flag required')
        batches,report=migration(x['backup'])
        if report['rejected']: return {**report,'committed':False,'receipts':[]}
        if not x['preview']: need(x.get('sha256')==report['sha256'],'preview hash mismatch')
        receipts=repo.write(batches,preview=x['preview'])
        return {**report,'committed':not x['preview'],'receipts':receipts}
    raise ValueError('unknown endpoint')
class Handler(BaseHTTPRequestHandler):
    html_file=HTML
    api_dispatch=staticmethod(dispatch)
    def log_message(self,*args): pass
    def reply(self,status,value,html=False):
        body=value if html else json.dumps(value,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(status);self.send_header('Content-Type','text/html; charset=utf-8' if html else 'application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Referrer-Policy','no-referrer');self.end_headers();self.wfile.write(body)
    def valid_host(self): return self.headers.get('Host')=='127.0.0.1:8786'
    def do_GET(self):
        if self.valid_host() and self.path=='/': self.reply(200,self.html_file.read_bytes(),True)
        else: self.reply(404,{'error':'not found'})
    def do_POST(self):
        if not self.valid_host() or self.headers.get('Origin')!=ORIGIN or self.headers.get('Sec-Fetch-Site') not in (None,'same-origin'):
            self.reply(403,{'error':'origin rejected'});return
        if not hmac.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+self.server.token).encode()):
            self.reply(401,{'error':'authorization required'});return
        try:
            need(self.headers.get_content_type()=='application/json' and not self.headers.get('Transfer-Encoding'),'JSON only')
            n=int(self.headers.get('Content-Length','0'));need(0<n<=MAX,'body limit')
            raw=self.rfile.read(n);need(len(raw)==n,'incomplete body')
            x=json.loads(raw,parse_constant=lambda s: (_ for _ in ()).throw(ValueError('non-finite JSON')))
            need(isinstance(x,dict),'object required')
            self.reply(200,self.api_dispatch(self.server.repo,self.path,x))
        except (ValueError,TypeError,KeyError,OverflowError) as e: self.reply(400,{'error':str(e)[:200]})
        except Exception: self.reply(503,{'error':'PostgreSQL operation failed; inspect local database diagnostics'})
    def setup(self):
        super().setup();self.connection.settimeout(60)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--check',action='store_true');a=ap.parse_args()
    dsn=os.environ.get('MOEX426_DSN') or getpass.getpass('PostgreSQL DSN (hidden): ')
    repo=VerifiedRepository(dsn);print(repo.health())
    if a.check:return
    server=ThreadingHTTPServer(('127.0.0.1',8786),Handler);server.repo=repo;server.token=secrets.token_urlsafe(32)
    print('Open '+ORIGIN+' / Session token: '+server.token,flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':main()
