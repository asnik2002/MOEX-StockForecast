"""Loopback-only bridge for schema 13. Same HTTP safety rules as server427."""
import argparse, getpass, os, secrets
from server427 import Handler, ThreadingHTTPServer, ROOT, ORIGIN
from repository431 import AmortizationRepository

class AmortizationHandler(Handler):
    html_file=ROOT/'dist/MOEX_StockForecast_040_4_31.html'

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    a=ap.parse_args()
    dsn=os.environ.get('MOEX431_DSN') or getpass.getpass('PostgreSQL DSN (hidden): ')
    repo=AmortizationRepository(dsn)
    print(repo.health(),flush=True)
    if a.check:return
    server=ThreadingHTTPServer(('127.0.0.1',8786),AmortizationHandler)
    server.repo=repo;server.token=secrets.token_urlsafe(32)
    print('Open '+ORIGIN+' / Session token: '+server.token,flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=='__main__':main()
