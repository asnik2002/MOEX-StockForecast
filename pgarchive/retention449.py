"""Explicit owner-only retention preview/apply. Never deletes journal events or quote rows."""
import argparse,getpass,json,hashlib,os
from datetime import datetime,timezone,timedelta
from model import need,digest
from repository448 import bound
def cutoff_value(s):
    t=datetime.fromisoformat(s);need(t.tzinfo is not None,'cutoff timezone required')
    t=t.astimezone(timezone.utc);need(t<=datetime.now(timezone.utc)-timedelta(days=30),'minimum retention 30 days');return t
def plan(c,cutoff):
    c.execute('SELECT pg_advisory_xact_lock(417,417)')
    db=c.execute('SELECT current_database()').fetchone()[0]
    rows=c.execute("""SELECT p.job_id,p.request_sha,p.payload_text,p.digest,p.raw_text,t.phase,t.payload_text,t.digest
        FROM moex448.import_event p JOIN moex448.import_event t ON t.job_id=p.job_id
        AND t.phase IN ('committed','rejected') WHERE p.phase='prepared' AND p.raw_text IS NOT NULL
        AND t.recorded_at<=%s ORDER BY t.recorded_at,p.job_id LIMIT 100""",(cutoff,)).fetchall()
    entries=[]
    for i,h,p,d,raw,phase,terminal,td in rows:
        v=json.loads(p);need(digest([i,'prepared',h,v])==d and digest([i,phase,h,json.loads(terminal)])==td,'event digest mismatch')
        got,files=bound(json.loads(raw));need(got==h and files==v['files'],'retained file integrity mismatch')
        entries.append({'id':i,'requestSha256':h,'rawSha256':hashlib.sha256(raw.encode()).hexdigest(),'bytes':len(raw.encode())})
    x={'database':db,'cutoff':cutoff.isoformat(),'entries':entries}
    return {**x,'approval':digest(x)}
def apply(c,p,confirmation):
    need(isinstance(p,dict) and set(p)=={'database','cutoff','entries','approval'},'invalid retention plan')
    need(confirmation==p['database'],'explicit database confirmation required')
    t=cutoff_value(p['cutoff']);actual=plan(c,t)
    need(actual==p,'retention plan changed; preview again')
    for e in p['entries']:
        i,h,raw=e['id'],e['requestSha256'],e['rawSha256']
        c.execute('INSERT INTO moex449.retention_receipt(job_id,request_sha,raw_sha,cutoff,receipt_sha) VALUES(%s,%s,%s,%s,%s)',(i,h,raw,t,digest([i,h,raw,t.isoformat()])))
        cur=c.execute("UPDATE moex448.import_event SET raw_text=NULL WHERE job_id=%s AND phase='prepared' AND raw_text IS NOT NULL",(i,))
        need(cur.rowcount==1,'retention update mismatch')
    return {'database':p['database'],'purged':len(p['entries']),'approval':p['approval']}
def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--preview-days',type=int);g.add_argument('--apply');p.add_argument('--confirm-database');a=p.parse_args()
    import psycopg
    with psycopg.connect(os.environ.get('MOEX449_MAINT_DSN') or getpass.getpass('Owner DSN (hidden): '),connect_timeout=5) as c:
        if a.apply:
            with open(a.apply,encoding='utf-8') as f:v=json.load(f)
            out=apply(c,v,a.confirm_database)
        else:
            need(30<=a.preview_days<=36500,'retention 30–36500 days')
            out=plan(c,datetime.now(timezone.utc)-timedelta(days=a.preview_days))
    print(json.dumps(out,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
