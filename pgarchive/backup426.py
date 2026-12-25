"""Verified dump + restoration to NEW empty test DB only, never uses --clean."""
import argparse,hashlib,json,os,pathlib,subprocess,getpass,tempfile
from model import canonical,digest,row,need
TABLES={'moex416.series':'key','moex416.batch':'id','moex416.revision':'batch_id,market_day','moex417.publication':'id','moex417.event':'id','moex417.trade':'provider,market,ticker,session,trade_id','moex416.schema_version':'version','moex417.schema_version':'version','moex418.reference':'id','moex418.schema_version':'version','moex419.schema_version':'version','moex419.evidence':'id','moex419.observation':'evidence_id,ordinal','moex419.action':'publication','moex419.origin':'id','moex419.variant':'id','moex420.schema_version':'version','moex420.reconciliation':'id','moex420.coverage':'id','moex421.schema_version':'version','moex421.record':'id','moex422.schema_version':'version','moex422.batch':'id','moex422.event':'account,event_id','moex422.notice':'id','moex423.schema_version':'version','moex423.account_context':'account','moex423.replay_receipt':'batch_id','moex423.compensation':'account,original_id','moex423.mark':'id','moex424.schema_version':'version','moex424.source_packet':'id','moex424.context_revision':'account,id','moex424.expected_tax':'id','moex425.schema_version':'version','moex425.sync_receipt':'id','moex426.schema_version':'version','moex426.verified_link':'sync_id'}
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
    for k in list(env):
        if k.startswith('PG'):env.pop(k,None)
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
    with c.cursor(name='reference_integrity') as cur:
        cur.execute('SELECT payload_text,digest FROM moex418.reference')
        for raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h,'reference corruption')
    need(not c.execute('SELECT 1 FROM moex416.batch b LEFT JOIN moex416.revision r ON b.id=r.batch_id GROUP BY b.id,b.row_count HAVING count(r.batch_id)<>b.row_count LIMIT 1').fetchone(),'batch count mismatch')
    with c.cursor(name='trade_integrity') as cur:
        cur.execute('SELECT payload_text,digest FROM moex417.trade')
        for raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h,'trade corruption')
    with c.cursor(name='d1_integrity') as cur:
        cur.execute('SELECT r.payload,r.row_hash,s.meta FROM moex416.revision r JOIN moex416.series s ON s.key=r.series_key')
        for payload,h,m in cur:need(digest(row(payload,m))==h,'D1 corruption')
    with c.cursor(name='evidence419_integrity') as cur:
        cur.execute('SELECT id,provider,raw,sha256,context_text FROM moex419.evidence')
        for i,provider,raw,h,ctx in cur:
            need(hashlib.sha256(raw).hexdigest()==h and digest([provider,h,json.loads(ctx)])==i,'evidence corruption')
    for table in ('observation','action','variant'):
        with c.cursor(name='verify419_'+table) as cur:
            cur.execute('SELECT payload_text,digest FROM moex419.'+table)
            for raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h,'419 payload corruption')
    for table in ('reconciliation','coverage'):
        with c.cursor(name='verify420_'+table) as cur:
            cur.execute('SELECT id,payload_text,digest FROM moex420.'+table)
            for i,raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h and digest(json.loads(raw))==i,'420 review corruption')
    with c.cursor(name='verify421_record') as cur:
        cur.execute('SELECT id,kind,scope,logical_key,payload_text,digest FROM moex421.record')
        for i,k,s,l,raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h and digest([k,s,l,json.loads(raw)])==i,'421 record corruption')
    with c.cursor(name="verify422_event") as cur:
        cur.execute("SELECT payload_text,digest FROM moex422.event")
        for raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h,"422 event corruption")
    need(not c.execute("SELECT 1 FROM moex422.batch b LEFT JOIN moex422.event e ON e.batch_id=b.id GROUP BY b.id,b.event_count HAVING count(e.event_id)<>b.event_count LIMIT 1").fetchone(),"422 batch count mismatch")
    with c.cursor(name="verify422_notice") as cur:
        cur.execute("SELECT id,payload_text,digest FROM moex422.notice")
        for i,raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h==i,"422 notice corruption")
    with c.cursor(name="verify422_batch") as cur:
        cur.execute("SELECT b.id,b.account,b.previous, array_agg(e.payload_text ORDER BY e.happened_at,((e.payload_text::jsonb)->>'sequence')::int) FROM moex422.batch b JOIN moex422.event e ON b.id=e.batch_id GROUP BY b.id,b.account,b.previous")
        for i,a,p,raw in cur:need(digest([a,p,[json.loads(v) for v in raw]])==i,"422 batch hash mismatch")
    for table in ('account_context','replay_receipt','mark'):
        with c.cursor(name='scan423_'+table) as cur:
            cur.execute(f'SELECT payload_text,digest FROM moex423.{table}')
            for raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h,'423 payload corruption')
    with c.cursor(name='verify423_receipt') as cur:
        cur.execute('SELECT batch_id,account,payload_text FROM moex423.replay_receipt')
        for i,a,raw in cur:
            q=json.loads(raw);state=q['state'];h=state.pop('stateHash');need(q['batchId']==i and q['account']==a and digest(state)==h,'423 receipt/state hash mismatch')
    for table in ('source_packet','context_revision','expected_tax'):
        with c.cursor(name='scan424_'+table) as cur:
            cur.execute(f'SELECT payload_text,digest FROM moex424.{table}')
            for raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h,'424 payload corruption')
    with c.cursor(name='verify424_raw') as cur:
        cur.execute('SELECT raw,raw_hash FROM moex424.source_packet')
        for raw,h in cur:need(hashlib.sha256(raw).hexdigest()==h,'424 raw corruption')
    with c.cursor(name='verify425') as cur:
        cur.execute('SELECT id,payload_text,digest,request_text,request_digest FROM moex425.sync_receipt')
        for i,raw,h,req,rh in cur:
            need(hashlib.sha256(raw.encode()).hexdigest()==h and hashlib.sha256(req.encode()).hexdigest()==rh==i,'425 sync integrity')
    with c.cursor(name='verify426') as cur:
        cur.execute('SELECT payload_text,digest FROM moex426.verified_link')
        for raw,h in cur:need(hashlib.sha256(raw.encode()).hexdigest()==h,'426 link integrity')
    # Sequences are non-MVCC: verify safety independently, not equality across backup snapshot.
    for t in ('moex416.batch','moex417.publication','moex417.event','moex418.reference','moex419.origin'):
        schema,name=t.split('.');seq=f'{schema}.{name}_id_seq'
        maximum=c.execute(f'SELECT coalesce(max(id),0) FROM {t}').fetchone()[0]
        last,called=c.execute(f'SELECT last_value,is_called FROM {seq}').fetchone()
        need(maximum==0 or last>maximum or (last==maximum and called),'unsafe identity sequence: '+t)
    return result
def backup(dsn,path):
    p=pathlib.Path(path);side=p.with_suffix(p.suffix+'.json')
    need(not p.exists() and not side.exists(),'refusing to overwrite backup')
    fd,name=tempfile.mkstemp(prefix=p.name+'.',suffix='.partial',dir=p.parent);os.close(fd);part=pathlib.Path(name)
    with connection(dsn) as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        snapshot=c.execute('SELECT pg_export_snapshot()').fetchone()[0]
        counts=fingerprint(c)
        subprocess.run(['pg_dump','--format=custom','--no-password','--snapshot='+snapshot,'--file='+str(part)],env=cli_env(dsn),check=True)
    h=filehash(part)
    manifest={'format':'moex421-backup-v1','sha256':h,'size':part.stat().st_size,'tables':counts}
    # No overwrite even if another process created a destination during pg_dump.
    os.link(part,p)
    with side.open('x',encoding='utf-8') as f:
        json.dump(manifest,f,indent=2);f.flush();os.fsync(f.fileno())
    part.unlink()
    return {'sha256':h,'tables':counts}
def restore(dsn,path):
    p=pathlib.Path(path);side=p.with_suffix(p.suffix+'.json')
    manifest=json.loads(side.read_text());need(filehash(p)==manifest['sha256'],'dump checksum mismatch');need(manifest.get('format')=='moex421-backup-v1' and manifest.get('size')==p.stat().st_size and set(manifest.get('tables',{}))==set(TABLES),'invalid backup manifest')
    with connection(dsn) as c:
        name=c.execute('SELECT current_database()').fetchone()[0]
        need(name.startswith('moex426_test_restore'),'restore only to NEW moex426_test_restore* DB')
        need(c.execute('SELECT pg_try_advisory_lock(417,417)').fetchone()[0],'maintenance lock busy')
        need(not c.execute("SELECT 1 FROM pg_namespace WHERE nspname NOT IN ('public','information_schema','pg_catalog') AND nspname NOT LIKE 'pg_%' LIMIT 1").fetchone(),'target must be empty')
        need(not c.execute("SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' LIMIT 1").fetchone(),'target public schema not empty')
        need(not c.execute('SELECT 1 FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid() LIMIT 1').fetchone(),'other target sessions exist')
        # End the check transaction; session-level lock remains held. Restore into the checked DB only.
        c.commit()
        subprocess.run(['pg_restore','--single-transaction','--exit-on-error','--no-password','--dbname='+name,str(p)],env=cli_env(dsn),check=True)
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        actual=fingerprint(c);need(actual==manifest['tables'],'restored content fingerprint mismatch')
    return {'restored':True,'database':name,'tables':actual}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('operation',choices=['backup','restore']);ap.add_argument('path');a=ap.parse_args()
    dsn=os.environ.get('MOEX421_MAINT_DSN') or getpass.getpass('Maintenance DSN: ')
    print(json.dumps((backup if a.operation=='backup' else restore)(dsn,a.path),indent=2))
