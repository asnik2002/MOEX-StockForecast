"""Schema 14 loopback bridge."""
import argparse,getpass,os,secrets
from server447 import BatchGapHandler,dispatch447,ThreadingHTTPServer,ROOT,ORIGIN
from repository448 import ImportEvidenceRepository
def dispatch448(repo,path,x):
    routes={'/archive/v1/history/import-prepare':repo.import_prepare,
            '/archive/v1/history/import-commit':repo.import_commit,
            '/archive/v1/history/import-status':repo.import_status,
            '/archive/v1/history/import-history':repo.import_history}
    if path in routes:return routes[path](x)
    if path=='/archive/v1/history/csv-batch-append':raise ValueError('use durable import-prepare and import-commit in 448')
    return dispatch447(repo,path,x)
class EvidenceHandler(BatchGapHandler):
    api_dispatch=staticmethod(dispatch448)
    html_file=ROOT/'dist/MOEX_StockForecast_040_4_48.html'
def main():
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');a=p.parse_args()
    repo=ImportEvidenceRepository(os.environ.get('MOEX448_DSN') or getpass.getpass('PostgreSQL DSN (hidden): '))
    print(repo.health(),flush=True)
    if a.check:return
    s=ThreadingHTTPServer(('127.0.0.1',8786),EvidenceHandler);s.repo=repo;s.token=secrets.token_urlsafe(32)
    print('Open '+ORIGIN+' / Session token: '+s.token,flush=True)
    try:s.serve_forever()
    except KeyboardInterrupt:pass
    finally:s.server_close()
if __name__=='__main__':main()
