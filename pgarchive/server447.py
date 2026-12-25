"""Loopback bridge; schema 13, new atomic CSV batch endpoints."""
import argparse,getpass,os,secrets
from server446 import BrokerBondDraftHandler,dispatch435,ThreadingHTTPServer,ROOT,ORIGIN
from repository447 import ArchiveBatchGapRepository
def dispatch447(repo,path,x):
    if path=='/archive/v1/history/csv-batch-preview':return repo.csv_batch_preview(x)
    if path=='/archive/v1/history/csv-batch-append':return repo.csv_batch_append(x)
    return dispatch435(repo,path,x)
class BatchGapHandler(BrokerBondDraftHandler):
    api_dispatch=staticmethod(dispatch447)
    html_file=ROOT/'dist/MOEX_StockForecast_040_4_47.html'
def main():
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');a=p.parse_args()
    repo=ArchiveBatchGapRepository(os.environ.get('MOEX447_DSN') or getpass.getpass('PostgreSQL DSN (hidden): '))
    print(repo.health(),flush=True)
    if a.check:return
    server=ThreadingHTTPServer(('127.0.0.1',8786),BatchGapHandler);server.repo=repo;server.token=secrets.token_urlsafe(32)
    print('Open '+ORIGIN+' / Session token: '+server.token,flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':main()
