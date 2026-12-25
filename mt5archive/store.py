"""Persistent MT5 history and tick queue. Dedicated schema; no old archive mutations."""
import uuid,time
from .adapter import FRAMES,D,power
def jb(v):
    from psycopg.types.json import Jsonb
    return Jsonb(v)
def check(repo):
    with repo.connect() as c:
        if c.execute("SELECT to_regclass('moex477.version')").fetchone()[0] is None:raise RuntimeError('Run upgrade477.py first')
        if c.execute('SELECT version FROM moex477.version').fetchall()!=[(1,)]:raise RuntimeError('Invalid MT5 schema')
        for table in ('source','instrument','run','task','coverage','bar','tick','repair','version'):
            name='moex477.'+table
            if not c.execute("SELECT has_table_privilege(current_user,%s,'SELECT')",(name,)).fetchone()[0]:raise RuntimeError('missing MT5 read grant')
            if c.execute("SELECT has_table_privilege(current_user,%s,'DELETE,TRUNCATE')",(name,)).fetchone()[0]:raise RuntimeError('unsafe MT5 delete grant')
            if table!='version' and not c.execute("SELECT has_table_privilege(current_user,%s,'INSERT')",(name,)).fetchone()[0]:raise RuntimeError('missing MT5 insert grant')
        for table in ('bar','tick','repair','version'):
            if c.execute("SELECT has_table_privilege(current_user,%s,'UPDATE,DELETE,TRUNCATE')",('moex477.'+table,)).fetchone()[0]:raise RuntimeError('unsafe MT5 grants')
        if c.execute("SELECT has_table_privilege(current_user,'moex477.version','INSERT')").fetchone()[0]:raise RuntimeError('unsafe MT5 version grant')
        if c.execute("SELECT has_schema_privilege(current_user,'moex477','CREATE')").fetchone()[0]:raise RuntimeError('unsafe MT5 schema grant')
def register(repo,a):
    with repo.connect() as c:
        c.execute("""INSERT INTO moex477.source(id,label,server,company,maxbars) VALUES(%s,%s,%s,%s,%s)
            ON CONFLICT(id) DO UPDATE SET maxbars=excluded.maxbars,observed_at=now()""",(a.source,a.label,a.server,a.company,a.maxbars))
def start(repo,a,lo,hi,ticks):
    items=a.symbols()
    rid=str(uuid.uuid4())
    with repo.connect() as c:
        if c.execute("SELECT 1 FROM moex477.run WHERE source=%s AND state IN ('running','paused')",(a.source,)).fetchone():raise RuntimeError('Existing MT5 queue; use resume')
        c.execute("""INSERT INTO moex477.instrument(source,symbol,meta)
          SELECT %s,x.symbol,x.meta FROM jsonb_to_recordset(%s) AS x(symbol text,meta jsonb)
          ON CONFLICT(source,symbol) DO UPDATE SET meta=excluded.meta""",(a.source,jb([{'symbol':s,'meta':m} for s,m in items])))
        c.execute("INSERT INTO moex477.run(id,source,state,lo,hi,ticks) VALUES(%s,%s,'running',%s,%s,%s)",(rid,a.source,lo,hi,ticks))
        frames=list(FRAMES)+(['TICK'] if ticks else [])
        c.execute("""INSERT INTO moex477.task(run_id,symbol,tf,cursor_ms,priority)
          SELECT %s,x.symbol,f.tf,%s,f.priority FROM jsonb_to_recordset(%s) AS x(symbol text)
          CROSS JOIN jsonb_to_recordset(%s) AS f(tf text,priority int) ON CONFLICT DO NOTHING""",
          (rid,hi,jb([{'symbol':s} for s,m in items]),jb([{'tf':f,'priority':power(f)} for f in frames])))
    return rid
def recover(repo,source,resume):
    with repo.connect() as c:
        c.execute("UPDATE moex477.task SET state='pending' WHERE run_id IN (SELECT id FROM moex477.run WHERE source=%s AND state IN ('running','paused')) AND state='running'",(source,))
        c.execute("UPDATE moex477.run SET state='paused' WHERE source=%s AND state='running'",(source,))
        if resume:
            r=c.execute("SELECT id::text FROM moex477.run WHERE source=%s AND state='paused'",(source,)).fetchone()
            if not r:raise RuntimeError('No paused queue for this broker; use --new')
            c.execute("UPDATE moex477.run SET state='running',updated_at=now() WHERE id=%s",(r[0],))
            return r[0]
def pause(repo,source):
    with repo.connect() as c:c.execute("UPDATE moex477.run SET state='paused',updated_at=now() WHERE source=%s AND state='running'",(source,))
def retry(repo,source):
    with repo.connect() as c:
        rid=c.execute("SELECT id::text FROM moex477.run WHERE source=%s AND state='partial' ORDER BY created_at DESC LIMIT 1",(source,)).fetchone()
        if not rid:raise RuntimeError('No partial run')
        if c.execute("SELECT 1 FROM moex477.run WHERE source=%s AND state IN ('running','paused')",(source,)).fetchone():raise RuntimeError('Active run exists')
        n=c.execute("UPDATE moex477.task SET state='pending',attempts=0,error=NULL,available_at=now() WHERE run_id=%s AND state='failed'",(rid[0],)).rowcount
        if not n:raise RuntimeError('No failed tasks to retry; warnings remain')
        c.execute("UPDATE moex477.run SET state='running',updated_at=now() WHERE id=%s",(rid[0],))
        return rid[0]
class Worker:
    def __init__(self,repo,a,rid):self.repo=repo;self.a=a;self.rid=rid;self.turn=0;self.after={}
    def claim(self):
        # Four lanes: D1, other bars, D1, ticks. Round-robin by ID within lane.
        lanes=(0,1,0,3,2,0,3,2)
        first=lanes[self.turn%len(lanes)];self.turn+=1
        with self.repo.connect() as c:
            r=c.execute("SELECT state,lo,hi FROM moex477.run WHERE id=%s FOR UPDATE",(self.rid,)).fetchone()
            if r[0]!='running':return None,False
            for p in dict.fromkeys((first,0,1,2,3)):
                after=self.after.get(p,0)
                for cursor in ((after,0) if after else (0,)):
                    t=c.execute("""SELECT id,symbol,tf,cursor_ms,span_ms,bound_lo,attempts FROM moex477.task
                    WHERE run_id=%s AND state='pending' AND priority=%s AND id>%s AND available_at<=now()
                    ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED""",(self.rid,p,cursor)).fetchone()
                    if t:
                        self.after[p]=t[0];c.execute("UPDATE moex477.task SET state='running',updated_at=now() WHERE id=%s",(t[0],))
                        return (*t,r[1],r[2]),True
            waiting=c.execute("SELECT 1 FROM moex477.task WHERE run_id=%s AND state IN ('pending','running') LIMIT 1",(self.rid,)).fetchone()
            if waiting:return None,True
            c.execute("""UPDATE moex477.run SET state=CASE WHEN EXISTS(SELECT 1 FROM moex477.task WHERE run_id=%s AND (state='failed' OR error IS NOT NULL)) THEN 'partial' ELSE 'done' END, updated_at=now() WHERE id=%s""",(self.rid,self.rid))
            return None,False
    def save(self,c,i,cursor,span,lo,rows,evidence,done=False,error=None):
        c.execute("""UPDATE moex477.task SET state=%s,cursor_ms=%s,span_ms=%s,bound_lo=%s,
        requests=requests+1,rows=rows+%s,attempts=0,evidence=%s,error=%s,updated_at=now() WHERE id=%s AND state='running'""",('done' if done else 'pending',cursor,span,lo,rows,evidence,error,i))
    def coverage(self,c,sym,tf,lo,hi,n,ev):
        if lo<=hi:c.execute("""INSERT INTO moex477.coverage(source,symbol,tf,lo,hi,rows,evidence) VALUES(%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT(source,symbol,tf,lo,hi) DO UPDATE SET rows=excluded.rows,evidence=excluded.evidence,checked_at=now()""",(self.a.source,sym,tf,lo,hi,n,ev))
    def step(self,t):
        i,sym,tf,cur,span,bound,attempts,lo,hi=t;a=self.a
        if tf=='TICK':
            if bound is None:
                first=a.first_tick(sym,lo)
                with self.repo.connect() as c:
                    if first is None or first>hi:
                        self.save(c,i,cur,span,None,0,'No first tick returned',True,'Tick availability unverified');return
                    self.save(c,i,cur,span,max(lo,first),0,'First tick returned by MT5 (not proof of earlier absence)')
                return
            start=max(bound,cur-span+1)
            rows,n=a.ticks(sym,start,cur)
            if n>=100000 and start<cur:
                with self.repo.connect() as c:self.save(c,i,cur,max(1,span//2),bound,0,'Dense tick window split')
                return
            if n>=100000:raise RuntimeError('Tick range response too dense at minimum window')
            with self.repo.connect() as c:
                c.execute("""INSERT INTO moex477.tick(source,symbol,time_ms,digest,occurrence,payload)
                    SELECT %s,%s,x.t,x.h,x.n,x.v FROM jsonb_to_recordset(%s) AS x(t bigint,h text,n int,v jsonb)
                    ON CONFLICT DO NOTHING""",(a.source,sym,jb([dict(t=ts,h=h,n=n,v=v) for ts,h,n,v in rows])))
                self.coverage(c,sym,tf,start,cur,len(rows),'MT5 CopyTicksRange observed window; not exchange completeness')
                self.save(c,i,start-1,min(86400000,span*2) if not rows else span,bound,len(rows),'observed window',start<=bound)
            return
        rows,earliest,n=a.bars(sym,tf,lo,cur)
        with self.repo.connect() as c:
            if not n:
                self.save(c,i,cur,span,bound,0,'MT5 returned empty before cursor',True,'Historical boundary not proven');return
            c.execute("""INSERT INTO moex477.bar(source,symbol,tf,time_ms,digest,payload)
                SELECT %s,%s,%s,x.t,x.h,x.v FROM jsonb_to_recordset(%s) AS x(t bigint,h text,v jsonb)
                ON CONFLICT DO NOTHING""",(a.source,sym,tf,jb([dict(t=ts,h=h,v=v) for ts,h,v in rows])))
            self.coverage(c,sym,tf,max(lo,earliest),cur,len(rows),'MT5 returned bar page; not continuous tape')
            self.save(c,i,max(lo-1,earliest-1000),span,bound,len(rows),'earliest returned page',earliest<=lo)
    def fail(self,t,e):
        attempts=t[6]+1
        with self.repo.connect() as c:c.execute("""UPDATE moex477.task SET state=%s,attempts=%s,requests=requests+1,error=%s,
            available_at=now()+(%s*interval '1 second'),updated_at=now() WHERE id=%s AND state='running'""",
            ('failed' if attempts>=5 else 'pending',attempts,(str(e)[:150] if type(e) is RuntimeError else type(e).__name__),min(300,2**attempts*5),t[0]))
    def run(self):
        while True:
            t,active=self.claim()
            if not active:return
            if not t:time.sleep(2);continue
            try:self.step(t)
            except Exception as e:self.fail(t,e)
            time.sleep(.2)
def status(repo):
    with repo.connect() as c:
        rows=c.execute("""SELECT s.id,s.label,s.server,s.company,s.maxbars,r.id::text,r.state,r.lo,r.hi
          FROM moex477.source s LEFT JOIN LATERAL(SELECT * FROM moex477.run WHERE source=s.id ORDER BY created_at DESC LIMIT 1) r ON true ORDER BY s.label,s.server""").fetchall()
        result=[]
        for z in rows:
            x=dict(zip(('source','label','server','company','maxbars','run','state','lo','hi'),z))
            stats=c.execute("""SELECT tf,state,count(*),sum(requests),sum(rows) FROM moex477.task WHERE run_id=%s GROUP BY tf,state ORDER BY tf,state""",(x['run'],)).fetchall() if x['run'] else []
            x['stats']=[dict(zip(('tf','state','tasks','requests','rows'),(a,b,int(n),int(q),int(r)))) for a,b,n,q,r in stats]
            x['errors']=[dict(symbol=a,tf=b,error=e) for a,b,e in c.execute("SELECT symbol,tf,error FROM moex477.task WHERE run_id=%s AND error IS NOT NULL ORDER BY updated_at DESC LIMIT 20",(x['run'],)).fetchall()] if x['run'] else []
            result.append(x)
        return result
def read(repo,x):
    source=x.get('source');symbol=x.get('symbol');tf=x.get('tf')
    if not isinstance(source,str) or not isinstance(symbol,str) or len(source)!=32 or len(symbol)>240 or tf not in (*FRAMES,'TICK'):raise ValueError('Invalid MT5 series')
    lo=x.get('lo',0);hi=x.get('hi',2**53-1);limit=x.get('limit',500)
    if type(lo)!=int or type(hi)!=int or type(limit)!=int or not 0<=lo<=hi or not 1<=limit<=2000:raise ValueError('Invalid range')
    with repo.connect() as c:
        if tf=='TICK':
            rows=c.execute("SELECT time_ms,occurrence,payload FROM moex477.tick WHERE source=%s AND symbol=%s AND time_ms BETWEEN %s AND %s ORDER BY time_ms DESC,digest,occurrence LIMIT %s",(source,symbol,lo,hi,limit)).fetchall()
            return [{'time_ms':t,'occurrence':n,**v} for t,n,v in rows]
        rows=c.execute("""SELECT DISTINCT ON(time_ms) time_ms,payload FROM moex477.bar WHERE source=%s AND symbol=%s AND tf=%s AND time_ms BETWEEN %s AND %s ORDER BY time_ms DESC,observed_at DESC,digest LIMIT %s""",(source,symbol,tf,lo,hi,limit)).fetchall()
        return [{'time_ms':t,**v} for t,v in rows]

def symbols(repo,x):
    src=x.get('source');q=x.get('query','')
    if not isinstance(src,str) or len(src)!=32 or not isinstance(q,str) or len(q)>240:raise ValueError('Invalid symbol filter')
    with repo.connect() as c:
        rows=c.execute("SELECT symbol,meta FROM moex477.instrument WHERE source=%s AND strpos(lower(symbol),lower(%s))>0 ORDER BY symbol LIMIT 501",(src,q)).fetchall() if q else c.execute("SELECT symbol,meta FROM moex477.instrument WHERE source=%s ORDER BY symbol LIMIT 501",(src,)).fetchall()
        return {'symbols':[{'symbol':s,'meta':m} for s,m in rows[:500]],'truncated':len(rows)>500}
