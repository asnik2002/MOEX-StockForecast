"""Append-only raw observations/ticks; exact identities preserved, no PIT assertion."""
import hashlib,json
def check(repo):
    from .global_ids import GLOBAL
    import re
    with repo.connect() as c:
        if c.execute("SELECT to_regclass('moex478.version')").fetchone()[0] is None:raise RuntimeError('Apply upgrade478.py first')
        con=c.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid='moex476.task'::regclass AND conname='task_provider_check'").fetchone()
        if not con or set(re.findall(r"'([a-z]+)'",con[0]))!=set(GLOBAL)|{'moex','alor','finam','tbank'}:raise RuntimeError('Unexpected global provider constraint')
        if c.execute('SELECT version FROM moex478.version').fetchall()!=[(1,)]:raise RuntimeError('Unexpected global schema')
        if c.execute("SELECT has_table_privilege(current_user,'moex478.observation','SELECT'),has_table_privilege(current_user,'moex478.observation','INSERT'),has_table_privilege(current_user,'moex478.observation','UPDATE,DELETE,TRUNCATE'),has_schema_privilege(current_user,'moex478','CREATE')").fetchone()!=(True,True,False,False):raise RuntimeError('Unsafe global grants')
        if c.execute("SELECT has_table_privilege(current_user,'moex478.scan_window','SELECT'),has_table_privilege(current_user,'moex478.scan_window','INSERT'),has_table_privilege(current_user,'moex478.scan_window','UPDATE,DELETE,TRUNCATE')").fetchone()!=(True,True,False):raise RuntimeError('Unsafe global scan grants')
def coverage(repo,provider,symbol):
    with repo.connect() as c:
        r=c.execute("SELECT min(lo),max(hi),count(*),coalesce(sum(rows),0),count(*) FILTER(WHERE rows=0) FROM moex478.scan_window WHERE provider=%s AND upper(symbol)=%s",(provider,symbol.upper())).fetchone()
    return dict(zip(('first_scan','last_scan','windows','observations','empty_windows'),r),note='Requested windows and returned records; not proof of uninterrupted or complete history.')
def insert(c,provider,symbol,records):
    from psycopg.types.json import Jsonb
    n=0
    for off in range(0,len(records),2000):
        data=[]
        for key,period,raw in records[off:off+2000]:
            encoded=json.dumps(raw,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
            if len(key)>1000 or len(period)>120 or len(encoded.encode('utf8'))>16*1024*1024:raise ValueError('raw observation size limit')
            data.append(dict(record_key=key,period=period,digest=hashlib.sha256(encoded.encode()).hexdigest(),payload=raw))
        n+=c.execute("""INSERT INTO moex478.observation(provider,symbol,record_key,period,digest,payload)
            SELECT %s,%s,z.record_key,z.period,z.digest,z.payload FROM jsonb_to_recordset(%s)
            AS z(record_key text,period text,digest text,payload jsonb)
            ON CONFLICT DO NOTHING""",(provider,symbol,Jsonb(data))).rowcount
    return n
def read(repo,x):
    from .global_ids import OBS
    if set(x)-{'provider','symbol','after','limit'} or x.get('provider') not in OBS or not isinstance(x.get('symbol'),str) or not 1<=len(x['symbol'])<=160:raise ValueError('Select source and symbol')
    a=x.get('after',0);n=x.get('limit',100)
    if type(a) is not int or a<0 or type(n) is not int or not 1<=n<=200:raise ValueError('invalid cursor/limit')
    with repo.connect() as c:
        rows=c.execute('SELECT id,record_key,period,payload,received_at::text FROM moex478.observation WHERE provider=%s AND symbol=%s AND id>%s ORDER BY id LIMIT %s',(x['provider'],x['symbol'],a,n)).fetchall()
    return {'rows':[dict(zip(('id','key','period','value','received_at'),r)) for r in rows],'next':rows[-1][0] if len(rows)==n else None,'note':'Provider observations as received; not PIT-certified'}
