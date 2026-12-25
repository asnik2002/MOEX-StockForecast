"""Schema 15 PostgreSQL archive backup and guarded test restore. Only restore backups you created and trust."""
import argparse,getpass,hashlib,json,os,pathlib,re,shutil,subprocess,tempfile
from backup448 import fingerprint as historical_fingerprint, TABLES as OLD_TABLES, filehash, cli_env
from model import need

FORMAT='moex449-schema15-backup-v1'
TABLES={**OLD_TABLES,'moex449.schema_version':'version','moex449.retention_receipt':'job_id'}
SCHEMAS=tuple(sorted({n.split('.')[0] for n in TABLES}))
SHA=re.compile(r'[a-f0-9]{64}')
TARGET=re.compile(r'moex449_test_restore_[a-z0-9_]{1,39}')
ROUTING={'PGHOSTADDR','PGSERVICE','PGSERVICEFILE','PGOPTIONS','PGTARGETSESSIONATTRS','PGLOADBALANCEHOSTS'}
TOO_LARGE=256*1024
def validate_dsn(dsn):
    from psycopg.conninfo import conninfo_to_dict
    s=conninfo_to_dict(dsn)
    need(all(s.get(k) for k in ('host','port','dbname','user')),'explicit host, port, dbname and user required')
    need(',' not in s['host'] and re.fullmatch(r'[0-9]{1,5}',s['port']) and 1<=int(s['port'])<=65535,'single PostgreSQL endpoint required')
    need(not any(os.environ.get(k) for k in ROUTING),'remove PostgreSQL routing overrides first')
    cli_env(dsn)
    return s

def open_db(dsn):
    import psycopg
    return psycopg.connect(dsn,connect_timeout=5)

def fingerprint(c):
    # Catalog must match this release; unknown tables are never reported as verified.
    rows=c.execute("""SELECT n.nspname||'.'||t.relname FROM pg_class t JOIN pg_namespace n ON n.oid=t.relnamespace
      WHERE n.nspname=ANY(%s::text[]) AND t.relkind IN ('r','p','f','m')""",(list(SCHEMAS),)).fetchall()
    need({r[0] for r in rows}==set(TABLES),'schema contains missing or unexpected tables')
    need(c.execute('SELECT version FROM moex449.schema_version').fetchall()==[(15,)],'schema 15 required')
    need(c.execute("SELECT NOT has_table_privilege('moex416_runtime','moex449.retention_receipt','INSERT,UPDATE,DELETE,TRUNCATE')").fetchone()[0],'unsafe retention grants')
    result=historical_fingerprint(c)
    for name in ('moex449.schema_version','moex449.retention_receipt'):
        h=hashlib.sha256();n=0
        with c.cursor(name='fingerprint449') as cur:
            cur.execute(f'SELECT row_to_json(t)::text FROM {name} t ORDER BY {TABLES[name]}')
            for (raw,) in cur:h.update((raw+'\n').encode());n+=1
        result[name]={'count':n,'sha256':h.hexdigest()}
    from model import digest
    from datetime import timezone
    with c.cursor(name='retention_integrity449') as cur:
        cur.execute("""SELECT r.job_id,r.request_sha,r.raw_sha,r.cutoff,r.receipt_sha,
          e.request_sha,e.raw_text IS NULL,e.payload_text
          FROM moex449.retention_receipt r LEFT JOIN moex448.import_event e ON e.job_id=r.job_id AND e.phase='prepared'""")
        for i,h,raw,t,d,source,absent,payload in cur:
            need(h==source and absent and json.loads(payload)['rawStored'] and digest([i,h,raw,t.astimezone(timezone.utc).isoformat()])==d,'retention receipt mismatch')
    need(not c.execute("""SELECT 1 FROM moex448.import_event e WHERE phase='prepared' AND raw_text IS NULL
      AND (payload_text::jsonb->>'rawStored')::boolean AND NOT EXISTS(SELECT 1 FROM moex449.retention_receipt r WHERE r.job_id=e.job_id) LIMIT 1""").fetchone(),'missing retention evidence')
    return result

def pair(path):
    p=pathlib.Path(path)
    need(p.suffix.lower()=='.dump' and p.name not in ('.dump','..dump'),'choose a .dump filename')
    return p,p.with_suffix(p.suffix+'.json')

def json_no_duplicate(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,'duplicated backup manifest key')
        d[k]=v
    return d

def read_manifest(side):
    need(side.is_file() and side.stat().st_size<=TOO_LARGE,'missing or oversized verification manifest')
    with side.open('rb') as f:raw=f.read(TOO_LARGE+1)
    need(len(raw)<=TOO_LARGE,'manifest limit')
    d=json.loads(raw,object_pairs_hook=json_no_duplicate)
    need(isinstance(d,dict) and set(d)=={'format','schemaVersion','sha256','size','tables'} and
      d['format']==FORMAT and d['schemaVersion']==15 and isinstance(d['sha256'],str) and SHA.fullmatch(d['sha256']) and
      type(d['size']) is int and d['size']>0 and isinstance(d['tables'],dict) and set(d['tables'])==set(TABLES),'invalid schema 15 manifest')
    for x in d['tables'].values():
        need(isinstance(x,dict) and set(x)=={'count','sha256'} and type(x['count']) is int and 0<=x['count'] and
          isinstance(x['sha256'],str) and SHA.fullmatch(x['sha256']),'invalid table fingerprint')
    return d

def archive_matches(p,d):
    need(p.is_file() and p.stat().st_size==d['size'] and filehash(p)==d['sha256'],'backup size or SHA-256 mismatch')

def verify(path):
    p,side=pair(path);d=read_manifest(side);archive_matches(p,d)
    return {'consistent':True,'schemaVersion':15,'sha256':d['sha256'],'tables':len(d['tables']),'note':'Size and SHA-256 only; source authenticity not established.'}

def run_tool(argv,env):
    subprocess.run(argv,env=env,check=True,shell=False)

def publish_files(part,meta,dest,side):
    # Each hard link is atomic/no-replace. A visible sidecar is the completion marker.
    os.link(part,dest)
    try:
        os.link(meta,side)
    except BaseException:
        # Never remove a file another process has substituted.
        if dest.exists() and os.path.samefile(part,dest):dest.unlink()
        raise

def backup(dsn,path):
    validate_dsn(dsn);env=cli_env(dsn)
    dest,side=pair(path)
    need(dest.parent.is_dir(),'destination directory missing')
    need(not os.path.lexists(dest) and not os.path.lexists(side),'refusing to overwrite backup or manifest')
    with tempfile.TemporaryDirectory(prefix='.moex449-',dir=dest.parent) as tmp:
        part=pathlib.Path(tmp)/'data.dump';meta=pathlib.Path(tmp)/'data.dump.json'
        # Precreate with private permissions before pg_dump truncates and writes it.
        fd=os.open(part,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        with open_db(dsn) as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            snapshot=c.execute('SELECT pg_export_snapshot()').fetchone()[0]
            counts=fingerprint(c)
            run_tool(['pg_dump','--format=custom','--no-password','--snapshot='+snapshot,'--file='+str(part),
                      *('--schema='+n for n in SCHEMAS)],env)
        need(part.stat().st_size>0,'pg_dump returned no data')
        with part.open('rb+') as f:os.fsync(f.fileno())
        d={'format':FORMAT,'schemaVersion':15,'sha256':filehash(part),'size':part.stat().st_size,'tables':counts}
        fd=os.open(meta,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,'w',encoding='utf8') as f:
            json.dump(d,f,indent=2);f.flush();os.fsync(f.fileno())
        publish_files(part,meta,dest,side)
    return {'created':True,**verify(dest)}

def restore(dsn,path,*,trusted_backup=False,confirm_database=None):
    need(trusted_backup is True,'restore only a locally created and trusted backup')
    cfg=validate_dsn(dsn);db=cfg['dbname']
    need(TARGET.fullmatch(db) and confirm_database==db,'confirm the exact name of a NEW moex449_test_restore_* database')
    p,side=pair(path);d=read_manifest(side)
    need(p.is_file() and p.stat().st_size==d['size'],'backup size mismatch')
    env=cli_env(dsn)
    with tempfile.TemporaryDirectory(prefix='moex432-restore-') as tmp:
        private=pathlib.Path(tmp)/'verified.dump'
        shutil.copyfile(p,private);archive_matches(private,d)
        with open_db(dsn) as c:
            need(c.execute('SELECT current_database()').fetchone()[0]==db,'database identity changed')
            need(c.execute('SELECT pg_try_advisory_lock(417,417)').fetchone()[0],'maintenance lock busy')
            need(not c.execute("""SELECT 1 FROM pg_namespace WHERE nspname NOT IN ('public','information_schema','pg_catalog')
                AND nspname NOT LIKE 'pg_%' LIMIT 1""").fetchone(),'target must be empty')
            need(not c.execute("""SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname='public' LIMIT 1""").fetchone(),'target public schema not empty')
            need(not c.execute("""SELECT 1 FROM pg_depend WHERE refclassid='pg_namespace'::regclass
                AND refobjid='public'::regnamespace LIMIT 1""").fetchone(),'target public namespace contains objects')
            need(not c.execute("""SELECT 1 FROM pg_stat_activity WHERE datname=current_database()
                AND pid<>pg_backend_pid() LIMIT 1""").fetchone(),'other target sessions exist')
            c.commit()
            # The environment is reconstructed from the same explicit DSN; no --clean and no --create.
            run_tool(['pg_restore','--single-transaction','--exit-on-error','--no-password','--dbname='+db,str(private)],env)
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            actual=fingerprint(c)
            need(actual==d['tables'],'restored fingerprints differ; TEST database is NOT VERIFIED')
    return {'restored':True,'database':db,'schemaVersion':15,'sha256':d['sha256'],'tables':len(actual)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation',choices=['backup','verify','restore']);p.add_argument('path')
    p.add_argument('--trusted-backup',action='store_true');p.add_argument('--confirm-database')
    a=p.parse_args()
    if a.operation=='verify':answer=verify(a.path)
    else:
        dsn=os.environ.get('MOEX449_MAINT_DSN') or getpass.getpass('Dedicated owner DSN (hidden): ')
        if a.operation=='backup':answer=backup(dsn,a.path)
        else:answer=restore(dsn,a.path,trusted_backup=a.trusted_backup,confirm_database=a.confirm_database)
    print(json.dumps(answer,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
