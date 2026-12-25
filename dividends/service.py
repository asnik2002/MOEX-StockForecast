"""Independent, persistent dividend scan; never writes historical quote or portfolio tables."""
import hashlib,json,threading,datetime as dt
from .providers import Adapter,identifier
from downloader.providers import ProviderError
def hash_json(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def check(repo):
    with repo.connect() as c:
        if not c.execute("SELECT to_regclass('moex479.version')").fetchone()[0] or c.execute('SELECT version FROM moex479.version').fetchall()!=[(1,)]:raise RuntimeError('Dividend schema 1 required; run upgrade479.py')
class Service:
    def __init__(self,repo,token=''):
        self.repo=repo;self.adapters={'moex':Adapter('moex')}
        if token:self.adapters['tbank']=Adapter('tbank',token)
        self.stop=threading.Event();self.thread=None;self.health='idle'
    def start(self):
        self.thread=threading.Thread(target=self.run,name='dividends479',daemon=True);self.thread.start()
    def close(self):
        self.stop.set()
        if self.thread:self.thread.join(2)
    def action(self,action,x):
        if action=='ensure':
            # Idempotent enrolment, serialised across tabs. Respect existing pause.
            p=x.get('provider','moex')
            if p not in self.adapters:raise ValueError('provider not configured')
            with self.repo.connect() as c:
                paused=c.execute('SELECT paused FROM moex479.control FOR UPDATE').fetchone()[0]
                any_jobs=c.execute('SELECT EXISTS(SELECT 1 FROM moex479.job)').fetchone()[0]
                if not paused or not any_jobs:
                    c.execute("""INSERT INTO moex479.job(provider,symbol) VALUES(%s,'@catalog')
                        ON CONFLICT(provider,symbol) DO UPDATE SET cursor=0,state='pending',
                        page_digest=NULL,attempts=0,error=NULL,available_at=now(),updated_at=now()
                        WHERE moex479.job.state='done' AND moex479.job.updated_at<now()-interval '1 day'""",(p,))
                    if paused:c.execute('UPDATE moex479.control SET paused=false')
            return self.action('status',{})
        if action=='status':
            with self.repo.connect() as c:
                stats=c.execute('SELECT provider,state,count(*),sum(requests),sum(rows) FROM moex479.job GROUP BY provider,state ORDER BY provider,state').fetchall()
                errors=c.execute("SELECT provider,symbol,error FROM moex479.job WHERE error IS NOT NULL ORDER BY updated_at DESC LIMIT 10").fetchall()
                counts=c.execute("""SELECT provider,count(*) FILTER(WHERE symbol<>'@catalog'),
                    count(*) FILTER(WHERE symbol<>'@catalog' AND state='done'),
                    count(*) FILTER(WHERE symbol<>'@catalog' AND state='failed')
                    FROM moex479.job GROUP BY provider""").fetchall()
                return {'coverage':{r[0]:dict(discovered=r[1],checked=r[2],failed=r[3]) for r in counts},'providers':list(self.adapters),'paused':c.execute('SELECT paused FROM moex479.control').fetchone()[0],'jobs':[[r[0],r[1],int(r[2]),int(r[3]),int(r[4])] for r in stats],'errors':[list(r) for r in errors],'worker':self.health}
        if action in ('start','pause','resume'):
            with self.repo.connect() as c:
                c.execute('SELECT paused FROM moex479.control FOR UPDATE').fetchone()
                if action=='start':
                    providers=x.get('providers',[])
                    if not isinstance(providers,list) or not providers or any(p not in self.adapters for p in providers):raise ValueError('provider not configured')
                    symbols=x.get('symbols',[])
                    if not isinstance(symbols,list) or len(symbols)>1000:raise ValueError('invalid symbols')
                    if symbols and providers!=['moex']:raise ValueError('manual symbols only for MOEX')
                    for p in providers:
                        for s in symbols:
                            s=identifier(s)
                            c.execute("INSERT INTO moex479.instrument VALUES(%s,%s,%s,NULL,%s) ON CONFLICT DO NOTHING",(p,s,s,s))
                        if not symbols:
                            c.execute("""UPDATE moex479.job SET state='pending',attempts=0,error=NULL,available_at=now(),updated_at=now()
                                WHERE provider=%s AND symbol<>'@catalog' AND state='failed'""",(p,))
                        for s in symbols or ['@catalog']:
                            c.execute("""INSERT INTO moex479.job(provider,symbol) VALUES(%s,%s) ON CONFLICT(provider,symbol) DO UPDATE SET cursor=0,state='pending',page_digest=NULL,attempts=0,error=NULL,available_at=now(),updated_at=now() WHERE moex479.job.state IN ('done','failed')""",(p,s))
                c.execute('UPDATE moex479.control SET paused=%s',(action=='pause',))
            return self.action('status',{})
        if action=='companies':
            p=x.get('provider','moex');offset=x.get('offset',0);query=str(x.get('query',''))[:120]
            if p not in ('moex','tbank') or type(offset) is not int or not 0<=offset<=10000000:raise ValueError('invalid filter')
            with self.repo.connect() as c:
                data=c.execute("""WITH latest AS (
                    SELECT DISTINCT ON (symbol,event_key) symbol,payload FROM moex479.event
                    WHERE provider=%s ORDER BY symbol,event_key,id DESC
                  ), valid AS (
                    SELECT symbol,payload,COALESCE(payload->>'record',payload->>'payment',payload->>'lastBuy',payload->>'declared') AS event_date
                    FROM latest WHERE payload->>'status'<>'cancelled' AND (payload->>'amount')::numeric>0
                  ), stats AS (
                    SELECT symbol,count(*) n,min(event_date) first_date,max(event_date) last_date,
                    min(payload->>'record') FILTER(WHERE payload->>'record'>=%s) next_record,
                    min(payload->>'payment') FILTER(WHERE payload->>'payment'>=%s) next_payment,
                    max(payload->>'payment') last_payment FROM valid GROUP BY symbol
                  ), recent AS (
                    SELECT DISTINCT ON (symbol) symbol,payload FROM valid ORDER BY symbol,event_date DESC,payload::text
                  ), filtered AS (
                    SELECT i.symbol,i.name,i.isin,s.n,s.first_date,s.last_date,s.last_payment,
                    s.next_record,s.next_payment,r.payload,count(*) OVER() total
                    FROM stats s JOIN moex479.instrument i ON i.provider=%s AND i.symbol=s.symbol
                    JOIN recent r ON r.symbol=s.symbol
                    WHERE i.symbol ILIKE %s OR i.name ILIKE %s OR i.isin ILIKE %s
                  ) SELECT * FROM filtered ORDER BY name,symbol LIMIT 101 OFFSET %s""",
                    (p,dt.datetime.now(dt.timezone(dt.timedelta(hours=3))).date().isoformat(),dt.datetime.now(dt.timezone(dt.timedelta(hours=3))).date().isoformat(),p,*(['%'+query+'%']*3),offset)).fetchall()
                return {'rows':[dict(symbol=r[0],name=r[1],isin=r[2],count=r[3],first=r[4],record=r[5],payment=r[6],
                        nextRecord=r[7],nextPayment=r[8],lastAmount=r[9].get('amount'),currency=r[9].get('currency'),
                        lastRecord=r[9].get('record'),lastBuy=r[9].get('lastBuy'),source=r[9].get('source')) for r in data[:100]],
                        'total':data[0][10] if data else 0,'more':len(data)>100}
        if action=='read':
            p=x.get('provider','moex');query=str(x.get('query',''))[:120];offset=x.get('offset',0)
            if p not in ('moex','tbank') or type(offset) is not int or not 0<=offset<=10000000:raise ValueError('invalid filter')
            exact=x.get('symbol')
            if exact is not None:identifier(exact)
            lo=x.get('from','1900-01-01');hi=x.get('to','2100-12-31');dt.date.fromisoformat(lo);dt.date.fromisoformat(hi)
            if lo>hi:raise ValueError('invalid date range')
            with self.repo.connect() as c:
                rows=c.execute("""WITH latest AS (SELECT DISTINCT ON (e.symbol,e.event_key) e.symbol,e.payload,e.received_at,e.id FROM moex479.event e WHERE e.provider=%s ORDER BY e.symbol,e.event_key,e.id DESC)
                  SELECT l.symbol,i.name,i.isin,l.payload,l.received_at::text FROM latest l JOIN moex479.instrument i ON i.provider=%s AND i.symbol=l.symbol
                  WHERE (%s::text IS NULL OR i.symbol=%s) AND (i.symbol ILIKE %s OR i.name ILIKE %s OR i.isin ILIKE %s) AND COALESCE(l.payload->>'payment',l.payload->>'record',l.payload->>'lastBuy',l.payload->>'declared') BETWEEN %s AND %s
                  ORDER BY COALESCE(l.payload->>'payment',l.payload->>'record',l.payload->>'lastBuy',l.payload->>'declared') DESC,l.symbol,l.id DESC LIMIT 101 OFFSET %s""",(p,p,exact,exact,*(['%'+query+'%']*3),lo,hi,offset)).fetchall()
                return {'rows':[dict(symbol=r[0],name=r[1],isin=r[2],received=r[4],**r[3]) for r in rows[:100]],'more':len(rows)>100}
        raise ValueError('unknown dividend action')
    def run(self):
        while not self.stop.is_set():
            try:
                with self.repo.connect() as lease:
                    lease.autocommit=True
                    if not lease.execute('SELECT pg_try_advisory_lock(479,479)').fetchone()[0]:
                        self.health='another worker';self.stop.wait(10);continue
                    lease.execute("UPDATE moex479.job SET state='pending' WHERE state='running'")
                    while not self.stop.is_set():
                        self.health='online'
                        if not self.step(lease):self.stop.wait(3)
                        lease.execute('SELECT 1')
            except Exception as e:
                self.health=type(e).__name__;self.stop.wait(15)
    def step(self,c):
        from psycopg.types.json import Jsonb
        with c.transaction():
            if c.execute('SELECT paused FROM moex479.control').fetchone()[0]:return False
            row=c.execute("""SELECT provider,symbol,cursor,attempts,page_digest FROM moex479.job WHERE state='pending' AND available_at<=now() AND provider=ANY(%s) ORDER BY available_at,CASE WHEN symbol='@catalog' THEN 0 ELSE 1 END,provider,symbol LIMIT 1 FOR UPDATE SKIP LOCKED""",(list(self.adapters),)).fetchone()
            if not row:return False
            p,s,cur,attempts,last_digest=row
            c.execute("UPDATE moex479.job SET state='running',updated_at=now() WHERE provider=%s AND symbol=%s",(p,s))
            ref=None if s=='@catalog' else c.execute('SELECT ref FROM moex479.instrument WHERE provider=%s AND symbol=%s',(p,s)).fetchone()[0]
        try:
            data,nxt=self.adapters[p].catalogue(cur) if s=='@catalog' else self.adapters[p].events(s,ref,cur)
            digest=hash_json(data)
            if s=='@catalog' and nxt is not None and digest==last_digest:raise ValueError('repeated catalogue page')
            if nxt is not None and (nxt<=cur or nxt>1000000):raise ValueError('pagination limit')
            with c.transaction():
                for item in data:
                    if s=='@catalog':
                        symbol,name,isin,ref=item
                        c.execute("INSERT INTO moex479.instrument VALUES(%s,%s,%s,%s,%s) ON CONFLICT(provider,symbol) DO UPDATE SET name=excluded.name,isin=excluded.isin,ref=excluded.ref",(p,symbol,name,isin,ref))
                        c.execute("""INSERT INTO moex479.job(provider,symbol) VALUES(%s,%s) ON CONFLICT(provider,symbol) DO UPDATE SET cursor=0,state='pending',page_digest=NULL,attempts=0,error=NULL,available_at=now(),updated_at=now() WHERE moex479.job.state IN ('done','failed') AND moex479.job.updated_at<now()-interval '1 day'""",(p,symbol))
                    else:
                        key=hash_json([item['record'],item['payment'],item['lastBuy'],item['declared'],item['currency'],item['amount']])
                        # Distinct observations retained; source lacks stable event ID, so never infer replacement.
                        c.execute("INSERT INTO moex479.event(provider,symbol,event_key,digest,payload) VALUES(%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",(p,s,key,hash_json(item),Jsonb(item)))
                c.execute("UPDATE moex479.job SET cursor=%s,state=%s,page_digest=%s,attempts=0,error=NULL,requests=requests+1,rows=rows+%s,available_at=now(),updated_at=now() WHERE provider=%s AND symbol=%s",(nxt or cur,'pending' if nxt is not None else 'done',digest,len(data),p,s))
        except Exception as e:
            retry=max(15,min(3600,15*2**min(attempts,8)),getattr(e,'retry',0))
            with c.transaction():
                c.execute("UPDATE moex479.job SET state=%s,attempts=attempts+1,requests=requests+1,error=%s,available_at=now()+%s*interval '1 second',updated_at=now() WHERE provider=%s AND symbol=%s",('failed' if attempts>=5 else 'pending',('HTTP '+str(e.status)) if isinstance(e,ProviderError) and e.status else type(e).__name__,retry,p,s))
        return True
