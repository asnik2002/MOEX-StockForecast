"""Verified dump + restoration to NEW empty test DB only, never uses --clean."""
import argparse,hashlib,json,os,pathlib,subprocess,getpass
from model import canonical,digest,row,need
TABLES={'moex416.series':'key','moex416.batch':'id','moex416.revision':'batch_id,market_day','moex417.publication':'id','moex417.event':'id','moex417.trade':'provider,market,ticker,session,trade_id','moex416.schema_version':'version','moex417.schema_version':'version'}
def filehash(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def connection(dsn):
    import psycopg
    return psycopg.connect(dsn,connect_timeout=5)
def cli_env(dsn):
    from psycopg.conninfo import conninfo_to_dict
    m=conninfo_to_dict(dsn);env=os.environ.copy()
    keys={'host':'PGHOST','port':'PGPORT','dbname':'PGDATABASE','user':'PGUSER','password':'PGPASSWORD','sslmode':'PGSSLMODE','sslrootcert':'PGSSLROOTCERT','sslcert':'PGSSLCERT','sslkey':'PGSSLKEY'}
    need(set(m)<=set(keys),'unsupported DSN parameter for backup CLI')
    for k in keys.values():env.pop(k,None)
    env.update({keys[k]:v for k,v in m.items()});return env
def fingerprint(c):
    c.execute("SET LOCAL timezone='UTC'");c.execute("SET LOCAL datestyle='ISO, YMD'")
    result={}
    for t,order in TABLES.items():
        h=hashlib.sha256();n=0
        with c.cursor(name='scan_'+t.replace('.','_')) as cur:
            cur.execute(f'SELECT row_to_json(x)::text FROM {t} x ORDER BY {order}')
            for (raw,) in cur:h.update(raw.encode()+b'\n');n+=1
        result[t]={'count':n,'sha256':h.hexdigest()}
    with c.cursor(name='event_integrity') as cur:
        cur.execute('SELECT payload_text,digest FROM moex417.event')
        for raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h,'event corruption')
    with c.cursor(name='trade_integrity') as cur:
        cur.execute('SELECT payload_text,digest FROM moex417.trade')
        for raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h,'trade corruption')
    with c.cursor(name='d1_integrity') as cur:
        cur.execute('SELECT r.payload,r.row_hash,s.meta FROM moex416.revision r JOIN moex416.series s ON s.key=r.series_key')
        for payload,h,m in cur:need(digest(row(payload,m))==h,'D1 corruption')
    return result
def backup(dsn,path):
    p=pathlib.Path(path);side=p.with_suffix(p.suffix+'.json')
    need(not p.exists() and not side.exists(),'refusing to overwrite backup')
    part=p.with_suffix(p.suffix+'.partial');need(not part.exists(),'partial backup exists')
    with connection(dsn) as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        snapshot=c.execute('SELECT pg_export_snapshot()').fetchone()[0]
        counts=fingerprint(c)
        subprocess.run(['pg_dump','--format=custom','--no-password','--snapshot='+snapshot,'--file='+str(part)],env=cli_env(dsn),check=True)
    h=filehash(part);part.rename(p)
    side.write_text(json.dumps({'sha256':h,'tables':counts},indent=2),encoding='utf-8')
    return {'sha256':h,'tables':counts}
def restore(dsn,path):
    p=pathlib.Path(path);side=p.with_suffix(p.suffix+'.json')
    manifest=json.loads(side.read_text());need(filehash(p)==manifest['sha256'],'dump checksum mismatch')
    with connection(dsn) as c:
        name=c.execute('SELECT current_database()').fetchone()[0]
        need(name.startswith('moex417_test_restore'),'restore only to NEW moex417_test_restore* DB')
        need(not c.execute("SELECT 1 FROM pg_namespace WHERE nspname NOT IN ('public','information_schema','pg_catalog') AND nspname NOT LIKE 'pg_%' LIMIT 1").fetchone(),'target must be empty')
        need(not c.execute("SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' LIMIT 1").fetchone(),'target public schema not empty')
    subprocess.run(['pg_restore','--single-transaction','--exit-on-error','--no-password','--dbname='+name,str(p)],env=cli_env(dsn),check=True)
    with connection(dsn) as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        actual=fingerprint(c);need(actual==manifest['tables'],'restored content fingerprint mismatch')
    return {'restored':True,'database':name,'tables':actual}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('operation',choices=['backup','restore']);ap.add_argument('path');a=ap.parse_args()
    dsn=os.environ.get('MOEX417_MAINT_DSN') or getpass.getpass('Maintenance DSN: ')
    print(json.dumps((backup if a.operation=='backup' else restore)(dsn,a.path),indent=2))
