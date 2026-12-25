"""Loopback bridge with persistent server-side downloader; local QA candidate."""
from tools.common import *
import argparse,secrets
from server457 import PITHandler,ThreadingHTTPServer,ORIGIN,dispatch456
from repository456 import PolicyRepository
from downloader.engine import Engine,Queue,PROVIDERS
from downloader.providers import Adapter
from downloader.global_ids import GLOBAL
from downloader.global_adapters import build,KEYED
from downloader.global_store import check as global_check
from mt5archive import store as mt5store
from chartpro.service import chart_action
from chartpro.codec import BinaryChartResponse,HTTP_TYPE
from dividends.service import Service as DividendService,check as dividend_check
def dispatch476(repo,path,x):
    if path.startswith('/archive/v1/news-archive/'):
        from downloader.newsarchive481 import action
        return action(repo,path.rsplit('/',1)[1],x)
    if path.startswith('/archive/v1/charts/'):
        action=path.rsplit('/',1)[1]
        gate=getattr(repo,'chart_admission',None)
        if gate is not None and action in ('lookup','read','window','forward','aggregate'):
            with gate.request(heavy=action in ('aggregate','read')):return chart_action(repo,action,x)
        return chart_action(repo,action,x)
    if path.startswith('/archive/v1/dividends/'):return repo.dividends.action(path.rsplit('/',1)[1],x)
    if path=='/archive/v1/mt5/status':return mt5store.status(repo)
    if path=='/archive/v1/mt5/read':return mt5store.read(repo,x)
    if path=='/archive/v1/mt5/symbols':return mt5store.symbols(repo,x)
    prefix='/archive/v1/downloader/'
    if path.startswith(prefix):return repo.background.action(path[len(prefix):],x)
    # Prevent legacy browser writes while a server run is active; legacy rows untouched.
    if path=='/archive/v1/bulk/commit' and repo.background.q.active_run():
        raise ValueError('Use PostgreSQL background queue; legacy browser queue is read-only during active run')
    return dispatch456(repo,path,x)
class IntegrationHandler(PITHandler):
    html_file=HTML
    api_dispatch=staticmethod(dispatch476)
    def reply(self,status,value,html=False):
        if not isinstance(value,BinaryChartResponse):return super().reply(status,value,html)
        # Only authenticated chart dispatch can produce a typed binary response.
        if status!=200 or self.path not in ('/archive/v1/charts/read','/archive/v1/charts/window','/archive/v1/charts/forward'):
            return super().reply(400,{'error':'invalid binary route'})
        body=value.body
        self.send_response(status);self.send_header('Content-Type',HTTP_TYPE)
        self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer');self.end_headers();self.wfile.write(body)
    def do_GET(self):
        if getattr(self.server,'custom_html',None) is not None and self.valid_host() and self.path=='/':
            self.reply(200,self.server.custom_html,True)
        else:super().do_GET()

def main():
    version=json.loads((ROOT/'VERSION.json').read_text(encoding='utf-8'))
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');p.add_argument('--chart-derived-cache',action='store_true')
    p.add_argument('--engine',choices=('parallel','classic'),default='parallel');p.add_argument('--workers-per-provider',type=int,choices=range(1,5),default=2);p.add_argument('--batch-pages',type=int,choices=range(1,9),default=4);p.add_argument('--pipeline-slots',type=int,choices=range(2,25),default=12)
    p.add_argument('--providers',default='moex,alor');p.add_argument('--alor-token',action='store_true');p.add_argument('--pg-data-dir',type=Path);p.add_argument('--min-free-gb',type=float,default=10);p.add_argument('--accept-global-terms',action='store_true');p.add_argument('--allow-browser-origin',action='append',default=[]);p.add_argument('--global-config',type=Path,default=ROOT/'global_sources.json');p.add_argument('--dividend-tbank',action='store_true');a=p.parse_args()
    need(0<a.min_free_gb<=100000,'Invalid disk reserve')
    if a.pg_data_dir:need(a.pg_data_dir.is_dir(),'PostgreSQL data directory not accessible')
    selected=a.providers.split(',')
    need(selected and len(set(selected))==len(selected) and all(x in PROVIDERS for x in selected),'Invalid provider selection')
    need(HTML.is_file(),'HTML missing')
    repo=PolicyRepository(dsn(RUNTIME,password('moex416_runtime password')))
    with repo.connect() as c:
        need(c.info.server_version//10000==19,'PostgreSQL 19 required')
        need(c.execute('SELECT current_database(),current_user').fetchone()==(DB,RUNTIME),'Unexpected runtime database or role')
    h=repo.health();health_ok(h);show(h);Queue(repo).check();mt5store.check(repo);global_check(repo);dividend_check(repo)
    if a.chart_derived_cache:
        from chartpro.cache import AggregateCache
        repo.chart_aggregate_cache=AggregateCache(repo)
        repo.chart_aggregate_cache.check()
    from chartpro.admission import ChartAdmission
    from chartpro.tiles import TileCache
    import psycopg
    repo.chart_admission=ChartAdmission()
    repo.chart_tile_cache=TileCache(repo,getattr(repo,'chart_aggregate_cache',None),recoverable_errors=(psycopg.Error,))
    if a.check:
        print(f"PASS {version['version']}; dividend schema {version['dividendSchema']}, archive schema {version['databaseSchema']}, queue {version['queueSchema']}, MT5 schema {version['mt5Schema']}, global schema {version['globalSchema']}; Release Gate {version['releaseGate']}");return
    cfg=json.loads(a.global_config.read_text(encoding="utf-8")) if a.global_config.is_file() else {}
    need(isinstance(cfg,dict) and all(k in GLOBAL and isinstance(v,dict) and not set(v)-{"symbols","from","contact"} for k,v in cfg.items()),"Invalid global source config; no credentials allowed")
    need(a.accept_global_terms or not any(x in GLOBAL for x in selected),'Review provider terms and authorize local use with --accept-global-terms')
    from tools.browser_origin import confirm,extend_policy
    origins=confirm(a.allow_browser_origin)
    custom_html=extend_policy(HTML.read_text(encoding='utf8'),origins).encode('utf8') if origins else None
    adapters={};dividend_token=''
    for x in selected:
        secret=password('Finam API secret' if x=='finam' else 'T-Invest read-only API token' if x=='tbank' else 'Alor access token') if x in ('finam','tbank') or (x=='alor' and a.alor_token) else ''
        if x in GLOBAL:
            if x in KEYED:secret=password(x+" API key (authorized free tier only)")
            if x=="alpaca":secret=(secret,password("Alpaca data API secret (read only)"))
            adapters[x]=build(x,secret,cfg.get(x))
        else:adapters[x]=Adapter(x,secret)
        if x=='tbank':dividend_token=secret
    from downloader.stability import DiskGuard
    disk=DiskGuard(a.pg_data_dir,a.min_free_gb)
    if a.engine=='parallel':
        from downloader.parallel import ParallelEngine
        engine=ParallelEngine(repo,adapters,disk,a.workers_per_provider,a.batch_pages,a.pipeline_slots)
    else:engine=Engine(repo,adapters,disk)
    repo.background=engine
    if a.dividend_tbank and not dividend_token:dividend_token=password('T-Invest read-only dividend API token')
    dividends=DividendService(repo,dividend_token);repo.dividends=dividends
    if a.engine=='parallel':engine.bind_dividends(dividends)
    with ThreadingHTTPServer((HOST,8786),IntegrationHandler) as s:
        s.custom_html=custom_html;s.repo=repo;s.token=secrets.token_urlsafe(32);s.audit_token=secrets.token_urlsafe(32)
        try:
            engine.start();dividends.start()
            print(f"{version['status']} {version['version']} / Release Gate {version['releaseGate']}")
            print('Open '+ORIGIN+'/')
            print('Configured providers: '+', '.join(adapters))
            print('Engine: '+a.engine+'; MOEX/Alor workers: '+str(a.workers_per_provider if a.engine=='parallel' else 1))
            print('Operator token: '+s.token,flush=True)
            print('Audit token (read-only journal, NOT for main connection): '+s.audit_token,flush=True)
            print('Ctrl+C to stop; tokens are per process. Do not share them.')
            s.serve_forever()
        except KeyboardInterrupt:pass
        finally:dividends.close();engine.close()
if __name__=='__main__':run(main)
