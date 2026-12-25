"""Persistent, restartable queue. Market rows and successful cursor commit atomically."""
import json,uuid,time,threading,hashlib,datetime as dt
from types import SimpleNamespace
from .stability import LeaseLost,LeaseBusy,FencedRepository,transient,describe,logger,Samples,DiskGuard
from .providers import Adapter,ProviderError,frame,meta,series,priority,epoch,ms,D,FLOOR
from .global_ids import GLOBAL,OBS
PROVIDERS=('moex','alor','finam','tbank')+GLOBAL
# Weighted time slices. Keep existing task IDs, priorities, cursor and schema.
FAIR_LANES=('d1','discover','d1','catalog','d1','other','d1','d1')
LANE_SQL={'catalog':"kind='catalog'",'discover':"kind='discover'",'d1':"kind='history' AND priority=0",'other':"kind='history' AND priority>0"}
def lane_order(turn):
    first=FAIR_LANES[turn%len(FAIR_LANES)]
    return tuple(dict.fromkeys((first,'d1','discover','catalog','other')))
def catalog_identity(x):
    return key([x.get(k) for k in ('ticker','symbol','board','market','engine')])
def catalog_mark(items):
    return key(sorted(set(catalog_identity(x) for x in items)))
def initial_d1_tail(provider,p):
    f=p['frame']
    if provider!='alor' or f['tf']!='D1' or p.get('hf1_tail_skip') or p.get('hf1_tail_lo') is not None or p['offset'] or p.get('end') is not None:return None
    # Only a fresh untouched D1 task: fetch its latest year first. Then scan the
    # entire remaining earlier range with the original cursor; no history loss.
    if p['cursor']!=f['lo'] or f['hi']-p['cursor']<=365*D:return None
    return f['hi']-365*D+1,f['hi']
def remaining_hi(p):
    return p['hf1_tail_lo']-1 if p.get('hf1_tail_lo') is not None else p['frame']['hi']
def jsonb(v):
    from psycopg.types.json import Jsonb
    return Jsonb(v)
def key(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def options(x,available):
    if not isinstance(x,dict) or set(x)-{'providers','from','to','exhaustive','incremental'}:raise ValueError('invalid options')
    p=x.get('providers')
    if not isinstance(p,list) or not p or not all(isinstance(v,str) for v in p) or len(p)!=len(set(p)) or any(v not in available for v in p):raise ValueError('select configured providers')
    def date(v,default,last=False):
        if not v:return default
        if not isinstance(v,str) or len(v)!=10:raise ValueError('ISO date required')
        d=dt.date.fromisoformat(v);return ms(str(d)+'T00:00:00+03:00')+(D-1 if last else 0)
    lo=date(x.get('from'),0);hi=min(epoch(),date(x.get('to'),epoch(),True))
    if lo<0 or lo>hi:raise ValueError('invalid date range; earliest explicit date 1970-01-02')
    if type(x.get('exhaustive',False)) is not bool:raise ValueError('invalid exhaustive option')
    if type(x.get('incremental',False)) is not bool:raise ValueError('invalid incremental option')
    return {'providers':p,'lo':lo,'hi':hi,'exhaustive':x.get('exhaustive',False),'incremental':x.get('incremental',False)}
class Queue:
    def __init__(self,repo):self.repo=repo;self.turn={};self.after={}
    def check(self):
        with self.repo.connect() as c:
            if c.execute("SELECT to_regclass('moex476.version')").fetchone()[0] is None:raise RuntimeError('Run upgrade476.py first')
            if c.execute('SELECT version FROM moex476.version').fetchall()!=[(1,)]:raise RuntimeError('Unexpected queue schema version')
            for table in ('run','task','coverage'):
                if c.execute("SELECT has_table_privilege(current_user,%s,'SELECT'),has_table_privilege(current_user,%s,'INSERT'),has_table_privilege(current_user,%s,'UPDATE'),has_table_privilege(current_user,%s,'DELETE,TRUNCATE')",('moex476.'+table,)*4).fetchone()!=(True,True,True,False):raise RuntimeError('Invalid queue grants')
            c.execute('SELECT first_ms FROM moex476.coverage LIMIT 0')
            if c.execute("SELECT has_schema_privilege(current_user,'moex476','CREATE'), has_table_privilege(current_user,'moex476.task','DELETE,TRUNCATE'),has_table_privilege(current_user,'moex476.version','INSERT,UPDATE,DELETE')").fetchone()!=(False,False,False):raise RuntimeError('unsafe queue privileges')
    def add(self,c,rid,provider,kind,k,pri,payload):
        return c.execute('INSERT INTO moex476.task(run_id,provider,kind,task_key,priority,payload) VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',(rid,provider,kind,k,pri,jsonb(payload))).rowcount
    def add_catalog_items(self,c,rid,provider,items):
        # Same task_key as 476; batch one SQL statement instead of one per item.
        data=list({key(x):{'task_key':key(x),'payload':{'instrument':x}} for x in items}.values())
        if not data:return 0
        return c.execute("""INSERT INTO moex476.task(run_id,provider,kind,task_key,priority,payload)
            SELECT %s,%s,'discover',z.task_key,-10,z.payload
            FROM jsonb_to_recordset(%s) AS z(task_key text,payload jsonb)
            ON CONFLICT DO NOTHING""",(rid,provider,jsonb(data))).rowcount
    def create(self,opts):
        rid=str(uuid.uuid4())
        with self.repo.connect() as c:
            c.execute('SELECT pg_advisory_xact_lock(476,2)')
            if c.execute("SELECT 1 FROM moex476.run WHERE state IN ('running','paused')").fetchone():raise ValueError('Finish or resume current run; paused run cannot be replaced')
            c.execute("INSERT INTO moex476.run(id,state,options) VALUES(%s,'running',%s)",(rid,jsonb(opts)))
            for p in opts['providers']:self.add(c,rid,p,'catalog','root',-21,{'root':True,'group':0,'offset':0})
        return rid
    def extend(self,x,configured):
        if not isinstance(x,dict) or set(x)!={'providers'} or not isinstance(x['providers'],list) or not x['providers'] or any(type(v) is not str or v not in configured for v in x['providers']):raise ValueError('Select configured providers')
        with self.repo.connect() as c:
            c.execute('SELECT pg_advisory_xact_lock(476,2)')
            r=self.latest(c)
            if not r or r[1]!='paused':raise ValueError('Pause current queue first')
            rid,state,opt=r
            if c.execute("SELECT 1 FROM moex476.task WHERE run_id=%s AND state='running' LIMIT 1",(rid,)).fetchone():raise ValueError('Wait for current requests')
            new=[p for p in dict.fromkeys(x['providers']) if p not in opt['providers']]
            if not new:raise ValueError('No new providers selected')
            for p in new:self.add(c,rid,p,'catalog','root',-21,{'root':True,'group':0,'offset':0})
            c.execute("UPDATE moex476.run SET options=%s,updated_at=now() WHERE id=%s",(jsonb({**opt,'providers':opt['providers']+new}),rid))
        return self.status()
    def latest(self,c):
        return c.execute('SELECT id::text,state,options FROM moex476.run ORDER BY created_at DESC LIMIT 1').fetchone()
    def status(self):
        with self.repo.connect() as c:
            r=self.latest(c)
            if not r:return {'state':'idle','providers':[]}
            rid,state,opt=r
            stats=c.execute("""SELECT provider,kind,state,count(*),sum(requests),sum(rows),sum(inserted),sum(windows),sum(empty_windows)
               FROM moex476.task WHERE run_id=%s GROUP BY provider,kind,state ORDER BY provider,kind,state""",(rid,)).fetchall()
            errors=c.execute("SELECT provider,kind,task_key,error,payload FROM moex476.task WHERE run_id=%s AND error IS NOT NULL ORDER BY updated_at DESC LIMIT 30",(rid,)).fetchall()
            active=c.execute("SELECT provider,kind,payload,extract(epoch FROM updated_at)::bigint FROM moex476.task WHERE run_id=%s AND state='running' ORDER BY provider LIMIT 4",(rid,)).fetchall()
            return {'id':rid,'state':state,'options':opt,'stats':[dict(zip(('provider','kind','state','tasks','requests','rows','inserted','windows','empty'),[a,b,d,*map(int,rest)])) for a,b,d,*rest in stats],
                    'errors':[dict(provider=a,kind=b,key=k,error=e,ticker=(p.get('instrument') or {}).get('ticker'),board=(p.get('instrument') or {}).get('board'),group=p.get('group'),offset=p.get('offset')) for a,b,k,e,p in errors],
                    'active':[dict(provider=a,kind=b,ticker=(p.get('instrument') or {}).get('ticker'),tf=(p.get('frame') or {}).get('tf'),cursor=p.get('cursor'),group=p.get('group'),offset=p.get('offset'),since=ts) for a,b,p,ts in active]}
    def active_run(self):
        with self.repo.connect() as c:return bool(c.execute("SELECT 1 FROM moex476.run WHERE state IN ('running','paused') LIMIT 1").fetchone())
    def coverage(self,x):
        if set(x)-{'provider','ticker'} or x.get('provider') not in PROVIDERS or not isinstance(x.get('ticker'),str) or not 1<=len(x['ticker'])<=160:raise ValueError('Select provider and ticker')
        if x['provider'] in OBS:
            from .global_store import coverage
            return coverage(self.repo,x['provider'],x['ticker'])
        with self.repo.connect() as c:
            rows=c.execute("""SELECT series,min(lo),max(hi),count(*),sum(rows),min(first_ms),sum(CASE WHEN rows=0 THEN 1 ELSE 0 END) FROM moex476.coverage WHERE split_part(series,'|',1)=%s AND split_part(series,'|',5)=%s GROUP BY series ORDER BY series LIMIT 1001""",(x['provider'],x['ticker'].upper())).fetchall()
            return {'series':[dict(zip(('series','from','to','windows','observations','first_observed','empty_windows'),r)) for r in rows[:1000]],'truncated':len(rows)>1000,'note':'Observed API windows; not proof of continuous coverage or distinct bars'}
    def control(self,action,configured):
        with self.repo.connect() as c:
            c.execute('SELECT pg_advisory_xact_lock(476,2)')
            r=self.latest(c)
            if not r:raise ValueError('No queue')
            rid,state,opt=r
            if action=='pause' and state=='running':new='paused'
            elif action=='abandon' and state=='paused':
                if c.execute("SELECT 1 FROM moex476.task WHERE run_id=%s AND state='running' LIMIT 1",(rid,)).fetchone():raise ValueError('Wait until the current request completes')
                new='cancelled'
            elif action in ('resume','retry') and state in ('paused','partial'):
                if any(p not in configured for p in opt['providers']):raise ValueError('Restart with missing provider credentials')
                if state=='partial' and action!='retry':raise ValueError('Use retry failed tasks')
                if action=='retry' and state=='partial' and not c.execute("SELECT 1 FROM moex476.task WHERE run_id=%s AND state='failed' LIMIT 1",(rid,)).fetchone():raise ValueError('Warnings only; start a new run with adjusted options')
                if action=='retry':c.execute("UPDATE moex476.task SET state='pending',attempts=0,error=NULL,available_at=now() WHERE run_id=%s AND state='failed'",(rid,))
                new='running'
            else:raise ValueError('Invalid state transition')
            c.execute('UPDATE moex476.run SET state=%s,updated_at=now() WHERE id=%s',(new,rid))
        return self.status()
    def recover(self):
        with self.repo.connect() as c:
            c.execute("UPDATE moex476.task SET state='pending',available_at=now() WHERE state='running'")
            c.execute("UPDATE moex476.run SET state='paused' WHERE state='running'")
    def claim(self,provider):
        with self.repo.connect() as c:
            c.execute('SELECT pg_advisory_xact_lock(476,2)')
            run=c.execute("SELECT id::text,options FROM moex476.run WHERE state='running'").fetchone()
            if not run:return None
            rid,opt=run
            turn=self.turn.get((rid,provider),0);self.turn[(rid,provider)]=turn+1
            for lane in lane_order(turn):
                k=(rid,provider,lane);after=self.after.get(k,0)
                for cursor in ((after,0) if after else (0,)):
                    r=c.execute(f"""WITH candidate AS (
                      SELECT id FROM moex476.task
                      WHERE run_id=%s AND provider=%s AND state='pending' AND available_at<=now()
                      AND ({LANE_SQL[lane]}) AND id>%s
                      ORDER BY priority,id FOR UPDATE SKIP LOCKED LIMIT 1)
                      UPDATE moex476.task t SET state='running',updated_at=clock_timestamp()
                      FROM candidate WHERE t.id=candidate.id
                      RETURNING t.id,t.kind,t.payload,t.attempts,t.updated_at""",(rid,provider,cursor)).fetchone()
                    if r:
                        self.after[k]=r[0]
                        return dict(id=r[0],run=rid,kind=r[1],payload=r[2],options=opt,attempts=r[3],stamp=r[4])
            return None
    def finish_if_done(self):
        with self.repo.connect() as c:
            c.execute("""UPDATE moex476.run r SET state=CASE WHEN EXISTS(SELECT 1 FROM moex476.task t WHERE t.run_id=r.id AND (t.state='failed' OR t.error IS NOT NULL)) THEN 'partial' ELSE 'done' END,updated_at=now()
              WHERE state='running' AND NOT EXISTS(SELECT 1 FROM moex476.task t WHERE t.run_id=r.id AND t.state IN ('pending','running'))""")
    def fail(self,t,e,requests):
        with self.repo.connect() as c:self.fail_in(c,t,e,requests)
    def fail_in(self,c,t,e,requests):
        attempts=t['attempts']+1
        status=e.status if isinstance(e,ProviderError) else 0
        retryable=status in (0,408,429,500,502,503,504,401)
        delay=max(min(600,2**attempts*5),e.retry if isinstance(e,ProviderError) else 0)
        msg=str(e)[:180] if isinstance(e,ProviderError) else type(e).__name__
        # Only sanitized error text from our adapter; never raw response or credentials.
        c.execute("""UPDATE moex476.task SET state=%s,attempts=%s,error=%s,requests=requests+%s,available_at=now()+(%s*interval '1 second'),updated_at=now() WHERE id=%s AND state='running' AND updated_at=%s""",
                      ('pending' if retryable and attempts<5 else 'failed',attempts,msg,requests,delay,t['id'],t['stamp']))
    def save(self,c,t,payload,requests=0,done=False,rows=0,inserted=0,windows=0,empty=0,error=None):
        c.execute("""UPDATE moex476.task SET payload=%s,state=%s,attempts=0,requests=requests+%s,rows=rows+%s,inserted=inserted+%s,windows=windows+%s,empty_windows=empty_windows+%s,error=%s,updated_at=now() WHERE id=%s AND state='running'""",
                  (jsonb(payload),'done' if done else 'pending',requests,rows,inserted,windows,empty,error,t['id']))
    def schedule_frame(self,c,t,provider,x,f,probe=False):
        if t.get('options',{}).get('incremental') and provider not in OBS:
            s=series(meta(provider,x,f))
            last=c.execute("SELECT market_ms FROM moex417.event WHERE namespace='bulk/bars' AND series=%s ORDER BY market_ms DESC LIMIT 1",(s,)).fetchone()
            if last:
                # Recheck a small overlap for late provider revisions. No gap-repair claim.
                overlap=90*D if f['tf'] in ('MN1','Q1','Y1') else 14*D if f['tf']=='W1' else 2*D if f['tf']=='D1' else min(2*D,f['span'])
                f={**f,'lo':max(f['lo'],min(f['hi'],last[0])-overlap),'evidence':f['evidence']+'; incremental overlap'}
        k=key([x,f['native']])
        payload={'instrument':x,'frame':f,'cursor':f['lo'],'offset':0,'earliest':None,'probe':False}
        if self.add(c,t['run'],provider,'history',k,priority(f),payload):return
        # HF1 may have inferred a later start from D1 or another timeframe.
        # Add an independent earlier-range task, preserving the old task/cursor.
        old=c.execute("SELECT payload FROM moex476.task WHERE run_id=%s AND provider=%s AND kind='history' AND task_key=%s",(t['run'],provider,k)).fetchone()
        if old and old[0]['frame']['lo']>f['lo']:
            prefix={**f,'hi':min(f['hi'],old[0]['frame']['lo']-1)}
            self.add(c,t['run'],provider,'history',key([x,f['native'],'477-prefix',prefix['lo'],prefix['hi']]),priority(f),{**payload,'frame':prefix})
    def prepare(self,t,a):
        """Fetch/validate outside write transaction; return frozen page commit and weight."""
        p=t['payload'];opt=t['options'];lo=opt['lo'];hi=opt['hi'];before=a.net.count;provider=a.id
        if t['kind']=='catalog':
            if p.get('root'):
                plan=a.plan()
                requests=a.net.count-before
                def commit(c):
                    for i,name in enumerate(plan):
                        self.add(c,t['run'],provider,'catalog',key(name),-20,{'group':i,'offset':0,'single':True,**({'plan':plan,'historic':False} if provider=='moex' else {})})
                        if provider=='moex':self.add(c,t['run'],provider,'catalog',key([name,'history']),-20,{'group':i,'offset':0,'single':True,'plan':plan,'historic':True})
                    self.save(c,t,p,requests,done=True)
                return commit, len(plan)
            items,nxt,bad=a.catalog(p)
            mark=catalog_mark(items)
            same_cursor=nxt and nxt.get('offset')==p.get('offset') and nxt.get('group')==p.get('group')
            repeated=nxt and mark in p.get('marks',[])
            if same_cursor or repeated:raise ProviderError('repeated catalog cursor/page; incomplete catalogue',400)
            requests=a.net.count-before
            def commit(c):
                added=self.add_catalog_items(c,t['run'],provider,items)
                stagnant=(int(p.get('stagnant',0))+1) if items and not added else 0
                warning=p.get('warning')
                if bad:warning='catalog contains rejected records; coverage incomplete'
                payload={**(nxt or p),'mark':mark,'marks':(p.get('marks',[])+[mark])[-32:],'stagnant':stagnant,'catalog_seen':p.get('catalog_seen',0)+len(items),'catalog_new':p.get('catalog_new',0)+added}
                if warning:payload['warning']=warning
                # Overlap can be legitimate across MOEX listing/active catalogues.
                # Only stop recurring *identical pages*, not distinct overlapping pages.
                if nxt and stagnant>=3:
                    payload['overlap_pages']=stagnant
                self.save(c,t,payload,requests,done=nxt is None,error=warning if nxt is None or bad else None)
            return commit, len(items)
        x=p['instrument']
        if t['kind']=='discover':
            if provider=='alor':
                search=max(lo,FLOOR) if not lo else lo
                fs=a.frames(x,search,hi,exhaustive=True)
            else:fs=a.frames(x,max(lo,FLOOR) if provider=='tbank' and not lo else lo,hi,exhaustive=opt['exhaustive'])
            requests=a.net.count-before
            def commit(c):
                for f in fs:self.schedule_frame(c,t,provider,x,f,False)
                self.save(c,t,p,requests,done=True,error=None if fs else 'No available timeframe in declared range')
            return commit, len(fs)
        f=p['frame'];m=meta(provider,x,f);s=series(m);start=p['cursor'];end=p.get('end') or min(remaining_hi(p),start+f['span']-1)
        if provider in OBS:
            from .global_store import insert
            records=a.archive(x,f,start,end)
            requests=a.net.count-before
            def commit(c):
                added=insert(c,provider,x['symbol'],records)
                c.execute('INSERT INTO moex478.scan_window(provider,symbol,lo,hi,rows) VALUES(%s,%s,%s,%s,%s)',(provider,x['symbol'],start,end,len(records)))
                self.save(c,t,{**p,'cursor':end+1,'offset':0},requests,end>=f['hi'],rows=len(records),inserted=added,windows=1,empty=int(not records))
            return commit, len(records)
        tail=initial_d1_tail(provider,p)
        if tail:
            a0,b0=tail;rows,n,more,split=a.page(x,f,a0,b0,0)
            # Alor D1 one-year range should not paginate. If provider changes,
            # do not claim coverage for a truncated response; keep original scan.
            if not more and not split:
                first=min((r['t'] for r in rows),default=None)
                requests=a.net.count-before
                def commit(c):
                    self.repo.lock(c)
                    c.execute("""INSERT INTO moex476.coverage(series,lo,hi,rows,evidence,first_ms)
                          VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT(series,lo,hi)
                          DO UPDATE SET rows=excluded.rows,evidence=excluded.evidence,first_ms=excluded.first_ms,checked_at=now()""",(s,a0,b0,len(rows),f['evidence'],first))
                    added=self.repo.bulk_groups(c,[dict(meta=m,rows=rows,covered=[a0,b0],completed=False)])[0]
                    self.save(c,t,{**p,'hf1_tail_lo':a0,'earliest':first},requests,rows=len(rows),inserted=added,windows=1,empty=int(not rows))
                return commit, len(rows)
            # No tail optimisation for this instrument; normal original range remains.
            requests=a.net.count-before
            def commit(c):
                self.save(c,t,{**p,'hf1_tail_lo':None,'hf1_tail_skip':True},requests)
            return commit, 0
        # Only closed historic windows with a completed successful API traversal are reused.
        # Alor D1 discovery needs actual earliest observation: do not skip probe windows.
        with self.repo.connect() as c:
            cached=None if p['offset'] or opt.get('incremental') or provider in GLOBAL and provider!='binance' else c.execute('SELECT first_ms,hi FROM moex476.coverage WHERE series=%s AND lo=%s AND hi<=%s AND hi < extract(epoch FROM checked_at)*1000-86400000 ORDER BY hi DESC LIMIT 1',(s,start,end)).fetchone()
        if cached is not None:
            end=cached[1]
            if cached[0] is not None:p={**p,'earliest':min(p['earliest'],cached[0]) if p['earliest'] is not None else cached[0]}
            requests=a.net.count-before
            snapshot=SimpleNamespace(id=a.id,next_hint=getattr(a,"next_hint",None))
            def commit(c):
                self.advance(c,t,snapshot,p,start,end,[],0,0,False,True)
            return commit, 0
        rows,n,more,split=a.page(x,f,start,end,p['offset'])
        if split:
            if end-start<60000:raise ProviderError('provider page cap at minimal window; completeness unknown',400)
            requests=a.net.count-before
            def commit(c):
                self.save(c,t,{**p,'end':start+(end-start)//2},requests)
            return commit, 0
        page_mark=key(rows)
        if p['offset'] and n and page_mark==p.get('page_mark'):raise ProviderError('repeated candle page; completeness unknown',400)
        requests=a.net.count-before
        snapshot=SimpleNamespace(id=a.id,next_hint=getattr(a,"next_hint",None))
        def commit(c):
            self.repo.lock(c)
            if more:
                added=self.repo.bulk_groups(c,[dict(meta=m,rows=rows,covered=None,completed=False)])[0] if rows else 0
                earliest=min(([p['earliest']] if p['earliest'] is not None else [])+[r['t'] for r in rows],default=None)
                self.save(c,t,{**p,'end':end,'offset':p['offset']+n,'page_mark':page_mark,'earliest':earliest,'window_rows':p.get('window_rows',0)+len(rows),'window_first':min(([p['window_first']] if p.get('window_first') is not None else [])+[r['t'] for r in rows],default=None)},requests,rows=len(rows),inserted=added)
            else:
                self.advance(c,t,snapshot,p,start,end,rows,0,requests,True,False)
        return commit, len(rows)
    def step(self,t,a):
        commit,_=self.prepare(t,a)
        with self.repo.connect() as c:
            row=c.execute("SELECT state,updated_at FROM moex476.task WHERE id=%s FOR UPDATE",(t['id'],)).fetchone()
            if row!=('running',t['stamp']):return
            commit(c)
    def advance(self,c,t,a,p,start,end,rows,added,requests,record_coverage,cached):
        f=p['frame'];x=p['instrument'];s=series(meta(a.id,x,f));count=p.get('window_rows',0)+len(rows)
        earliest=min(([p['earliest']] if p['earliest'] is not None else [])+[r['t'] for r in rows],default=None)
        if record_coverage:
            c.execute("""INSERT INTO moex476.coverage(series,lo,hi,rows,evidence,first_ms) VALUES(%s,%s,%s,%s,%s,%s)
                        ON CONFLICT(series,lo,hi) DO UPDATE SET rows=excluded.rows,evidence=excluded.evidence,first_ms=excluded.first_ms,checked_at=now()""",(s,start,end,count,f['evidence'],min(([p['window_first']] if p.get('window_first') is not None else [])+[r['t'] for r in rows],default=None)))
            # Publish positive/empty validated scan window to the existing bulk registry, not as proof of uninterrupted market tape.
            added=self.repo.bulk_groups(c,[dict(meta=meta(a.id,x,f),rows=rows,covered=[start,end],completed=end>=remaining_hi(p))])[0]
        cursor=end+1
        if record_coverage and not count and not t['options']['exhaustive'] and a.id=='alor' and getattr(a,'next_hint',None):cursor=max(cursor,min(a.next_hint,remaining_hi(p)+1))
        done=cursor>remaining_hi(p)
        self.save(c,t,{**p,'cursor':cursor,'offset':0,'end':None,'earliest':earliest,'page_mark':None,'window_rows':0,'window_first':None},requests,done,rows=len(rows),inserted=added,windows=1 if record_coverage else 0,empty=int(record_coverage and not count),error=None)
class Engine:
    def __init__(self,repo,adapters,disk=None):
        self.disk=disk or DiskGuard();self.repo=repo;self.raw=Queue(repo);self.q=self.raw;self.adapters=adapters;self.provider_gates={p:threading.Lock() for p in adapters}
        self.stop=threading.Event();self.generation=threading.Event();self.threads=[];self.lease=None
        self.supervisor=None;self.log=logger();self.guard=threading.Lock();self.health={}
        self.samples=Samples();self.cache=None;self.blocked=False;self.cache_at=0;self.status_retry_at=0;self.status_lock=threading.Lock();self.watchdog_at=0;self.watchdog_restarts=0
    def mark(self,provider,state,stage=None,e=None):
        row={'state':state,'stage':stage,'at':int(time.time()),**(describe(e) if e else {})}
        with self.guard:self.health[provider]=row
        if e:self.log.warning('provider=%s state=%s stage=%s class=%s SQLSTATE=%s location=%s',provider,state,stage,row['error_type'],row['sqlstate'],row['location'])
        if e:self.log.warning('sanitized stack=%s',row['stack'])
        elif state in ('recovered','blocked','reconnecting'):self.log.info('provider=%s state=%s stage=%s',provider,state,stage)
    def acquire(self,initial):
        # Never proceed without a real global session lock. New generation waits
        # for previously fenced write transactions to finish before resetting tasks.
        lease=self.repo.connect()
        try:
            lease.autocommit=True
            if not lease.execute('SELECT pg_try_advisory_lock(476,476)').fetchone()[0]:raise LeaseBusy('Another background engine already running')
            identity=lease.execute('SELECT pg_backend_pid(),backend_start FROM pg_stat_activity WHERE pid=pg_backend_pid()').fetchone()
            self.raw.check()
            with self.repo.connect() as c:
                c.execute('SELECT pg_advisory_xact_lock(476,4771)')
                c.execute('SELECT pg_advisory_xact_lock(476,2)')
                # The lock-owning session must still exist after waiting for the barrier.
                if not c.execute("""SELECT EXISTS(SELECT 1 FROM pg_locks l JOIN pg_stat_activity a ON a.pid=l.pid
                WHERE l.locktype='advisory' AND l.database=(SELECT oid FROM pg_database WHERE datname=current_database())
                AND l.classid=476 AND l.objid=476 AND l.objsubid=2 AND l.granted AND l.mode='ExclusiveLock'
                AND l.pid=%s AND a.backend_start=%s)""",identity).fetchone()[0]:raise LeaseLost('Lost lease during recovery')
                c.execute("UPDATE moex476.task SET state='pending',available_at=now() WHERE state='running'")
                if initial:c.execute("UPDATE moex476.run SET state='paused' WHERE state='running'")
            self.lease=lease;self.q=Queue(FencedRepository(self.repo,identity))
        except BaseException:
            lease.close();raise
    def start(self):
        self.acquire(True);self.launch()
        self.supervisor=threading.Thread(target=self.supervise,name='download-supervisor',daemon=False);self.supervisor.start()
    def launch(self):
        self.generation.clear();self.threads=[]
        for a in self.adapters.values():
            self.mark(a.id,'ready')
            t=threading.Thread(target=self.worker,args=(a,self.q),name='download-'+a.id,daemon=False);t.start();self.threads.append(t)
    def interrupted(self):return self.stop.is_set() or self.generation.is_set()
    def wait(self,seconds):
        end=time.monotonic()+seconds
        while not self.interrupted() and time.monotonic()<end:self.stop.wait(min(.5,max(0,end-time.monotonic())))
    def foreground_grace(self):
        gate=getattr(self.repo,'chart_admission',None)
        if gate is not None:gate.background_yield(self.interrupted)
    def recover_one(self,q,provider):
        # Commit ambiguity resolved by examining durable SQL state; never replay a
        # previously committed cursor. Only own still-running tasks become pending.
        with q.repo.connect() as c:
            c.execute('SELECT pg_advisory_xact_lock(476,2)')
            c.execute("UPDATE moex476.task SET state='pending',available_at=now() WHERE provider=%s AND state='running'",(provider,))
    def worker(self,a,q):
        delay=2;recovering=False
        while not self.interrupted():
            t=None;stage='recover' if recovering else 'claim'
            try:
                if recovering:
                    self.recover_one(q,a.id);recovering=False;self.mark(a.id,'recovered','sql')
                if self.disk.status()['state'] in ('low','unavailable'):
                    self.mark(a.id,'waiting_disk','disk check');self.wait(5);continue
                cool=max(0,getattr(a.net,'cool_until',0)-time.monotonic())
                if cool>0:
                    self.mark(a.id,'rate_limited','HTTP cooldown');self.wait(min(cool,5));continue
                stage='claim';self.foreground_grace()
                if self.interrupted():return
                t=q.claim(a.id)
                if not t:
                    stage='finish';q.finish_if_done();self.mark(a.id,'idle');self.wait(delay);delay=min(15,delay*2);continue
                before=a.net.count;stage='request';self.mark(a.id,'working',t['kind'])
                try:
                    with self.provider_gates[a.id]:
                        before=a.net.count
                        try:q.step(t,a)
                        finally:request_delta=a.net.count-before
                except Exception as e:
                    if isinstance(e,LeaseLost) or transient(e):raise
                    # Non-transient DB/schema/constraint errors are not blindly retried.
                    if getattr(e,'sqlstate',None):raise
                    if isinstance(e,ProviderError):self.mark(a.id,'http_error','provider HTTP',e)
                    stage='save_failure';q.fail(t,e,request_delta)
                delay=2
            except LeaseLost as e:
                self.mark(a.id,'reconnecting',stage,e);self.generation.set();return
            except Exception as e:
                if transient(e):
                    self.mark(a.id,'waiting_db',stage,e);recovering=True;self.wait(delay);delay=min(120,delay*2)
                else:
                    self.mark(a.id,'blocked',stage,e);return
    def supervise(self):
        while not self.stop.is_set():
            if not self.generation.wait(.5):
                now=int(time.time())
                if self.watchdog_at and now-self.watchdog_at>60:
                    self.log.warning('Watchdog: clock gap %s seconds; SQL lease will be revalidated on next transaction',now-self.watchdog_at)
                self.watchdog_at=now
                for t in self.threads:
                    provider=t.name.removeprefix('download-')
                    if not t.is_alive() and self.health.get(provider,{}).get('state')!='blocked':
                        self.log.warning('Watchdog: unexpected worker exit; fenced generation recovery')
                        self.watchdog_restarts+=1;self.generation.set();break
                continue
            for t in self.threads:t.join()
            if self.lease:self.lease.close();self.lease=None
            delay=2
            while not self.stop.is_set():
                try:self.acquire(False);self.launch();self.mark('engine','recovered','lease');self.log.info('SQL lease recovered; existing run state preserved');break
                except LeaseBusy as e:
                    self.blocked=True;self.mark('engine','blocked','lease',e);return
                except Exception as e:
                    if not (transient(e) or isinstance(e,LeaseLost)):
                        self.blocked=True;self.mark('engine','blocked','lease',e);return
                    self.mark('engine','reconnecting','lease',e);self.stop.wait(delay);delay=min(120,delay*2)
    def close(self):
        self.stop.set();self.generation.set()
        if self.supervisor:self.supervisor.join()
        for t in self.threads:t.join()
        if self.lease:self.lease.close();self.lease=None
    def status(self):
        stale=False
        with self.status_lock:
            now=time.monotonic()
            if now<self.status_retry_at:
                stale=True;r=self.cache or {'state':'unknown','stats':[]}
            elif self.cache is not None and now-self.cache_at<10:
                r=self.cache
            else:
                try:
                    r=self.raw.status()
                    self.cache=r;self.cache_at=time.monotonic();self.status_retry_at=0
                except Exception as e:
                    if not transient(e):raise
                    self.status_retry_at=time.monotonic()+5
                    stale=True;r=self.cache or {'state':'unknown','stats':[]}
        with self.guard:health={k:dict(v) for k,v in self.health.items()}
        alive=not self.stop.is_set() and not self.blocked and any(t.is_alive() for t in self.threads)
        return {**r,'configured':list(self.adapters),'worker_alive':alive,'worker_health':health,
                'watchdog_at':self.watchdog_at,'watchdog_restarts':self.watchdog_restarts,'stale':stale,'reconnecting':self.generation.is_set() and not self.blocked and not self.stop.is_set(),
                'rates':self.samples.update(r) if not stale else None,'disk':self.disk.status(),
                'rate_delay':{p:round(a.net.delay,2) for p,a in self.adapters.items()},
                'cooldown_seconds':{p:max(0,round(getattr(a.net,'cool_until',0)-time.monotonic())) for p,a in self.adapters.items()}}
    def action(self,path,x):
        if path=='status':return self.status()
        if path=='db-stats':
            from .monitor import snapshot
            return snapshot(self.repo,x)
        if path=='coverage':return self.raw.coverage(x)
        if path=='global-read':
            from .global_store import read
            return read(self.repo,x)
        if self.stop.is_set() or self.blocked or self.generation.is_set():raise RuntimeError('Engine unavailable; consult logs/engine_hf2.log')
        if path=='extend':self.q.extend(x,self.adapters);self.cache_at=0;return self.status()
        if path=='start':self.q.create(options(x,self.adapters));self.cache_at=0;return self.status()
        if path in ('pause','resume','retry','abandon'):self.q.control(path,self.adapters);self.cache_at=0;return self.status()
        raise ValueError('unknown downloader endpoint')
