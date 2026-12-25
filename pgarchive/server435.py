"""Loopback-only bridge for schema 13 (backup-ready candidate). Same HTTP safety rules as server427."""
import argparse, getpass, os, secrets
from server427 import Handler, ThreadingHTTPServer, ROOT, ORIGIN, dispatch
from repository435 import BondNominalRepository

def dispatch435(repo,path,x):
    if path=='/archive/v1/bonds/nominal-preview':return repo.nominal_preview(x)
    return dispatch(repo,path,x)

class BondNominalHandler(Handler):
    api_dispatch=staticmethod(dispatch435)
    html_file=ROOT/'dist/MOEX_StockForecast_040_4_35.html'

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    a=ap.parse_args()
    dsn=os.environ.get('MOEX435_DSN') or getpass.getpass('PostgreSQL DSN (hidden): ')
    repo=BondNominalRepository(dsn)
    print(repo.health(),flush=True)
    if a.check:return
    server=ThreadingHTTPServer(('127.0.0.1',8786),BondNominalHandler)
    server.repo=repo;server.token=secrets.token_urlsafe(32)
    print('Open '+ORIGIN+' / Session token: '+server.token,flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=='__main__':main()
