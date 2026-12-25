"""Loopback-only bridge for schema 13 (backup-ready candidate). Same HTTP safety rules as server427."""
import argparse, getpass, os, secrets
from server427 import Handler, ThreadingHTTPServer, ROOT, ORIGIN, dispatch
from repository446 import ArchiveCsvGapRepository

def dispatch435(repo,path,x):
    if path=='/archive/v1/history/csv-template':return repo.csv_template(x)
    if path=='/archive/v1/history/csv-preview':return repo.csv_preview(x)
    if path=='/archive/v1/history/csv-append':return repo.csv_append(x)
    if path=='/archive/v1/history/file-template':return repo.file_template(x)
    if path=='/archive/v1/history/file-preview':return repo.file_preview(x)
    if path=='/archive/v1/history/file-append':return repo.file_append(x)
    if path=='/archive/v1/history/gap-preview':return repo.gap_preview(x)
    if path=='/archive/v1/history/gap-append':return repo.gap_append(x)
    if path=='/archive/v1/history/calendar-compare':return repo.archive_calendar_comparison(x)
    if path=='/archive/v1/history/daily-compare':return repo.archive_daily_comparison(x)
    if path=='/archive/v1/bonds/broker-batch-preview':return repo.broker_bond_batch(x)
    if path=='/archive/v1/bonds/broker-draft-preview':return repo.broker_bond_draft(x)
    if path=='/archive/v1/bonds/trade-preview':return repo.bond_trade_preview(x)
    if path=='/archive/v1/bonds/coupon-accrual-preview':return repo.coupon_accrual_preview(x)
    if path=='/archive/v1/bonds/nominal-preview':return repo.nominal_preview(x)
    return dispatch(repo,path,x)

class BrokerBondDraftHandler(Handler):
    api_dispatch=staticmethod(dispatch435)
    html_file=ROOT/'dist/MOEX_StockForecast_040_4_46.html'

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    a=ap.parse_args()
    dsn=os.environ.get('MOEX446_DSN') or getpass.getpass('PostgreSQL DSN (hidden): ')
    repo=ArchiveCsvGapRepository(dsn)
    print(repo.health(),flush=True)
    if a.check:return
    server=ThreadingHTTPServer(('127.0.0.1',8786),BrokerBondDraftHandler)
    server.repo=repo;server.token=secrets.token_urlsafe(32)
    print('Open '+ORIGIN+' / Session token: '+server.token,flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=='__main__':main()
