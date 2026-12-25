"""Durable local queue for bounded ISS windows. Downloads never imply review.
Stdlib SQLite is a coordination store only, not the financial archive."""
import sqlite3,json,uuid,pathlib,hashlib,base64,re
from contextlib import contextmanager
from datetime import date,datetime,timedelta,timezone
from model import need,canonical,digest,key,day
from reference418 import isin_check
from validation422 import currency
from review420 import sha
from source425 import plan,MAX_TOTAL

def schedule(x):
    need(set(x)=={'context','zone','start','windowDays','overlapDays','intervalSeconds'},'schedule fields')
    c=x['context'];need(set(c)=={'market','board','ticker','isin','currency'} and c['market']=='shares' and isin_check(c['isin']) and currency(c['currency']),'scope')
    need(all(isinstance(c[k],str) and re.fullmatch(r'[A-Z0-9_.-]{1,40}',c[k]) for k in ('ticker','board')) and x['zone'] in ('Europe/Moscow','UTC'),'ticker/board/zone')
    day(x['start']);need(type(x['windowDays']) is int and 1<=x['windowDays']<=31 and type(x['overlapDays']) is int and 0<=x['overlapDays']<x['windowDays'] and type(x['intervalSeconds']) is int and 300<=x['intervalSeconds']<=86400,'schedule limits')
    return x

def series_key(x):
    x=schedule(x);c=x['context'];return key(dict(provider='moex',ticker=c['ticker'],group=c['market'],board=c['board'],interval='D1',variant=digest(['source425','moex-history',c,x['zone'],'raw','share'])))

def window(x,head,now):
    x=schedule(x);need(now.tzinfo is not None,'UTC aware clock')
    today=(now.astimezone(timezone.utc)+timedelta(hours=3 if x['zone']=='Europe/Moscow' else 0)).date()
    finish=today-timedelta(days=1);start=date.fromisoformat(x['start'])
    h=head.get('id')
    if h is not None:
        need(sha(h),'head');first=date.fromisoformat(day(head['coveredFrom']));last=date.fromisoformat(day(head['coveredTo']));need(start<=first<=last and day(head['nextFrom'])==(last+timedelta(days=1)).isoformat(),'head coverage invalid')
        # If requested start predates existing coverage, fill the adjacent leading gap first.
        if start<first:
            a=max(start,first-timedelta(days=x['windowDays']));b=first-timedelta(days=1)
            return dict(schedule=x,**{'from':a.isoformat(),'to':b.isoformat()},previous=h)
        if finish<=last:return None
        start=max(start,last+timedelta(days=1-x['overlapDays']))
    if start>finish:return None
    end=min(finish,start+timedelta(days=x['windowDays']-1))
    return dict(schedule=x,**{'from':start.isoformat(),'to':end.isoformat()},previous=h)

class Queue:
    def __init__(self,root):
        self.root=pathlib.Path(root).resolve();self.root.mkdir(parents=True,exist_ok=True)
        with self.db() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,spec TEXT NOT NULL,state TEXT NOT NULL,attempt INTEGER NOT NULL DEFAULT 0,token TEXT,lease INTEGER,ready INTEGER NOT NULL,folder TEXT,message TEXT,receipt TEXT);
            CREATE TABLE IF NOT EXISTS journal(n INTEGER PRIMARY KEY AUTOINCREMENT,job TEXT NOT NULL,at INTEGER NOT NULL,state TEXT NOT NULL,detail TEXT);''')
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.root/'queue.sqlite3',timeout=10);c.row_factory=sqlite3.Row
        try:
            c.execute('PRAGMA journal_mode=WAL');c.execute('PRAGMA foreign_keys=ON');yield c;c.commit()
        except BaseException:
            c.rollback();raise
        finally:
            c.close()
    def enqueue(self,spec,now):
        i=digest(spec)
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            old=c.execute('SELECT spec FROM jobs WHERE id=?',(i,)).fetchone()
            if old:need(old['spec']==canonical(spec),'queue identity');return i
            # Only one outstanding window per source series. A separate operator can cancel failed work.
            k=series_key(spec['schedule'])
            for r in c.execute("SELECT spec FROM jobs WHERE state IN ('queued','running','review','failed')"):
                need(series_key(json.loads(r['spec'])['schedule'])!=k,'source has outstanding job')
            c.execute("INSERT INTO jobs(id,spec,state,ready) VALUES(?,?,'queued',?)",(i,canonical(spec),now));c.execute("INSERT INTO journal(job,at,state,detail) VALUES(?,?,'queued','window scheduled')",(i,now))
        return i
    def claim(self,now):
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            for r in c.execute("SELECT id,attempt FROM jobs WHERE state='running' AND lease<=?",(now,)).fetchall():
                st='failed' if r['attempt']>=3 else 'queued';c.execute('UPDATE jobs SET state=?,token=NULL,lease=NULL,ready=? WHERE id=?',(st,now,r['id']));c.execute('INSERT INTO journal(job,at,state,detail) VALUES(?,?,?,?)',(r['id'],now,st,'expired lease recovered'))
            r=c.execute("SELECT * FROM jobs WHERE state='queued' AND ready<=? AND attempt<3 ORDER BY ready,id LIMIT 1",(now,)).fetchone()
            if not r:return None
            token=uuid.uuid4().hex;folder=r['id']+'-'+token
            c.execute("UPDATE jobs SET state='running',attempt=attempt+1,token=?,lease=?,folder=? WHERE id=?",(token,now+3600,folder,r['id']))
            c.execute("INSERT INTO journal(job,at,state,detail) VALUES(?,?,'running',?)",(r['id'],now,token))
            return dict(id=r['id'],spec=json.loads(r['spec']),token=token,folder=folder,attempt=r['attempt']+1)
    def finish(self,id,token,ok,now,message):
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE');r=c.execute("SELECT * FROM jobs WHERE id=? AND state='running' AND token=? AND lease>?",(id,token,now)).fetchone();need(r,'stale worker')
            st='review' if ok else 'failed' if r['attempt']>=3 else 'queued';ready=now+min(3600,300*2**(r['attempt']-1))
            c.execute('UPDATE jobs SET state=?,ready=?,token=NULL,lease=NULL,message=? WHERE id=?',(st,ready,message[:240],id));c.execute('INSERT INTO journal(job,at,state,detail) VALUES(?,?,?,?)',(id,now,st,message[:240]))
    def update(self,id,action,now,receipt=None):
        need(action in ('cancel','retry','committed'),'action')
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT * FROM jobs WHERE id=?',(id,)).fetchone();need(r,'job missing')
            if action=='committed':need(r['state']=='review' and sha(receipt),'review receipt required');st='committed'
            elif action=='cancel':need(r['state'] in ('queued','failed','review'),'cannot cancel running/committed');st='cancelled'
            else:need(r['state']=='failed','retry only failed');st='queued'
            c.execute('UPDATE jobs SET state=?,ready=?,receipt=?,attempt=CASE WHEN ?=\'retry\' THEN 0 ELSE attempt END WHERE id=?',(st,now,receipt,action,id));c.execute('INSERT INTO journal(job,at,state,detail) VALUES(?,?,?,?)',(id,now,st,action))
    def get(self,id):
        with self.db() as c:
            r=c.execute('SELECT * FROM jobs WHERE id=?',(id,)).fetchone();need(r,'job missing');return dict(r)
    def list(self):
        with self.db() as c:return [dict(r) for r in c.execute('SELECT id,state,attempt,ready,message,receipt FROM jobs ORDER BY ready DESC LIMIT 500')]
    def pages(self,id):
        j=self.get(id);need(j['state']=='review','job not awaiting review');s=json.loads(j['spec']);p=self.root/j['folder'];need(p.parent==self.root and re.fullmatch(r'[a-f0-9]{64}-[a-f0-9]{32}',j['folder']),'folder')
        m=json.loads((p/'manifest.json').read_text());c=s['schedule']['context'];need(m['status']=='cursor-complete-unreviewed' and m['scope']==dict(ticker=c['ticker'],board=c['board'],start=s['from'],end=s['to']),'manifest scope/status')
        pages=[];size=0
        for v in m['pages']:
            need(v['file']==f"page-{v['offset']:06d}.json",'page name');f=p/v['file'];size+=f.stat().st_size;need(size<=MAX_TOTAL,'size');raw=f.read_bytes();need(hashlib.sha256(raw).hexdigest()==v['sha256'],'page changed');pages.append(dict(offset=v['offset'],base64=base64.b64encode(raw).decode()))
        return dict(provider='moex-history',sourceId='moex-history',context=c,zone=s['schedule']['zone'],**{'from':s['from'],'to':s['to']},pages=pages,expectedPrevious=s['previous'])
def review_document(req):
    q=plan({**req,'reviewEvidenceId':'0'*64})
    return {'schema':'moex426-reviewed-pages-v1','key':q['key'],'context':q['context'],'zone':q['zone'],'from':q['from'],'to':q['to'],'sourceId':q['sourceId'],'provider':req['provider'],'pageHashes':q['hashes'],'expectedPrevious':req['expectedPrevious'],'reviewedFinal':True,'unit':'price-per-share-volume-in-shares'}
