"""Local-only connection helpers; secrets never written to files or CLI args."""
from pathlib import Path
import os, sys, getpass, json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pgarchive'))
DB='db_moex_stockforecast'
OWNER='moex_owner'
RUNTIME='moex416_runtime'
HOST='127.0.0.1'
PORT=5432
BIN=Path(r'C:\Program Files\PostgreSQL\19\bin')
REQUIRED=('brokerBondBatchPreview','archiveDailyComparison','archiveCalendarComparison','archiveD1ReviewPlan','archiveD1GapFill','archiveD1FileFill','archiveD1CsvFill','archiveD1CsvBatch','archiveImportEvidence','archiveImportLifecycle','archiveReconciliation','archiveRemediation','archiveModelGate','archiveGuardedEngine')
MIGRATIONS=['schema.sql','grants.sql']+[f'{x}_{i}.sql' for i in (*range(417,427),430,431,448,449,456) for x in ('upgrade','grants')]
HTML=ROOT/'dist'/'MOEX_StockForecast_040_4_78.html'
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def password(label,confirm=False):
    x=getpass.getpass(label+': ')
    need(bool(x),'Empty password not allowed')
    if confirm:
        need(len(x)>=12,'Minimum 12 characters')
        need(getpass.getpass('Repeat password: ')==x,'Passwords do not match')
    return x
def dsn(user,pw,db=DB,port=PORT):
    from psycopg.conninfo import make_conninfo
    # Disallow environment overrides that can change routing, role or options.
    bad=[k for k in os.environ if k.upper().startswith('PG')]
    need(not bad,'Remove PostgreSQL environment overrides from this CMD: '+', '.join(bad))
    return make_conninfo(host=HOST,port=port,dbname=db,user=user,password=pw,sslmode='disable')
def cli_path():
    if BIN.is_dir():os.environ['PATH']=str(BIN)+os.pathsep+os.environ.get('PATH','')
def health_ok(h,version=16):
    need(h.get('version')==version,'Unexpected archive schema version')
    need(all(h.get(k) is True for k in REQUIRED),'Required archive capability missing')
    if version==16:need(h.get('policyRegistry456') is True and h.get('policySchema')==16,'Policy schema 16 not available')
def show(x): print(json.dumps(x,ensure_ascii=False,indent=2),flush=True)
def run(fn):
    try:fn()
    except KeyboardInterrupt: print('Cancelled. No automatic rollback of already committed setup steps.');sys.exit(130)
    except Exception as e:
        # Avoid printing DSNs, passwords, SQL or database exception detail.
        message=str(e) if type(e) is RuntimeError else type(e).__name__
        print('BLOCKED: '+message,file=sys.stderr);sys.exit(1)
