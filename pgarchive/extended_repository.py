from contextlib import nullcontext
import json,hashlib
from repository import Repository
from model import need,digest,canonical
from extended_model import record,MARKET,BULK,series_parts,now,uint,instrument,migration417
class ExtendedRepository(Repository):
    def health(self):
        super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex417.schema_version').fetchall()==[(2,)],'apply upgrade_417.sql first')
            r=c.execute("""SELECT has_schema_privilege(current_user,'moex417','CREATE'),
              EXISTS(SELECT 1 FROM unnest(ARRAY['event','publication','trade','schema_version']) AS t(name)
              WHERE has_table_privilege(current_user,'moex417.'||name,'UPDATE,DELETE,TRUNCATE'))""").fetchone()
            need(not any(r),'runtime role too privileged')
        return {'version':2,'storage':'PostgreSQL','logicalPIT':True}
    def lock(self,c):c.execute('SELECT pg_advisory_xact_lock(417,417)')
    def marker(self):
        with self.connect() as c:return {'publication':c.execute('SELECT coalesce(max(id),0) FROM moex417.publication').fetchone()[0]}
    def check_marker(self,c,p):
        if p is None:return c.execute('SELECT coalesce(max(id),0) FROM moex417.publication').fetchone()[0]
        need(uint(p) and (p==0 or c.execute('SELECT 1 FROM moex417.publication WHERE id=%s',(p,)).fetchone()),'unknown publication')
        return p
    def decode(self,r):
        if not r:return None
        raw,h=r[:2];need(hashlib.sha256(raw.encode()).hexdigest()==h,'event checksum mismatch');return json.loads(raw)
    def latest(self,c,ns,k,p=None):
        p=self.check_marker(c,p)
        return self.decode(c.execute('SELECT payload_text,digest FROM moex417.event WHERE namespace=%s AND logical_key=%s AND publication<=%s ORDER BY publication DESC LIMIT 1',(ns,k,p)).fetchone())
    def get_event(self,ns,k,p=None):
        need(ns in MARKET|BULK|{'instrument'} and isinstance(k,str) and len(k)<=1200,'invalid event lookup')
        with self.connect() as c:return self.latest(c,ns,k,p)
    def put(self,c,e,preview=False,conflict=False):
        old=self.latest(c,e['ns'],e['key'])
        if old is not None:
            if old==e['payload']:return 'duplicate'
            if conflict:raise ValueError('existing record conflict: '+e['ns'])
            if e['ns'] in ('snapshot','public','news'):
                if old['updatedAt']>e['updated']:return 'older_skipped'
                need(old['updatedAt']!=e['updated'],'conflicting same-time market payload')
        if preview:return 'ready'
        c.execute('INSERT INTO moex417.event(namespace,logical_key,series,market_ms,payload_text,digest,updated_ms) VALUES(%s,%s,%s,%s,%s,%s,%s)',(e['ns'],e['key'],e['series'],e['t'],e['raw'],e['sha256'],e['updated']))
        need(self.latest(c,e['ns'],e['key'])==e['payload'],'record reconciliation failed')
        return 'inserted'
    def add_instrument(self,c,d):
        e=record('instrument',d)
        if self.latest(c,'instrument',e['key']) is None:self.put(c,e)
    def daily_instrument(self,c,b):
        m=b['meta'];d=b.get('dimensions') or {}
        self.add_instrument(c,dict(provider=m['provider'],instrument=m['ticker'],venue=d.get('venue') or 'unknown',board=d.get('board') or 'unknown',currency=d.get('currency') or 'unknown',unit=d.get('unit') or 'unknown',adjustment=d.get('adjustment') or 'unknown',timeframe='D1',variant=m['variant'],updatedAt=b['at']))
    def write(self,batches,preview=False,connection=None):
        with (nullcontext(connection) if connection is not None else self.connect()) as c:
            self.lock(c);res=super().write(batches,preview,c)
            if not preview:
                for b in batches:self.daily_instrument(c,b)
            return res
    def market_batch(self,records):
        need(isinstance(records,list) and 1<=len(records)<=10002,'invalid market batch')
        events=[record(x.get('kind'),x) for x in records]
        need(all(e['ns']=='snapshot' for e in events) and len({e['key'] for e in events})==len(events),'invalid snapshot observation batch')
        with self.connect() as c:
            self.lock(c)
            return {'results':[self.put(c,e) for e in events]}
    def market_put(self,x):
        ns=x.get('kind');need(ns in {'snapshot','public','news'},'use atomic trade endpoint')
        e=record(ns,x)
        with self.connect() as c:
            self.lock(c);self.put(c,e);return self.latest(c,ns,e['key'])
    def trade_rows(self,c,chunk,preview=False):
        m=chunk['meta']
        for r in chunk['rows']:
            q=(m['provider'],m['market'],m['ticker'],chunk['session'],r['id'])
            prior=c.execute('SELECT payload_text,digest FROM moex417.trade WHERE provider=%s AND market=%s AND ticker=%s AND session=%s AND trade_id=%s',q).fetchone()
            raw=canonical(r);h=hashlib.sha256(raw.encode()).hexdigest()
            if prior:need(prior==(raw,h),'conflicting trade identity')
            elif not preview:
                c.execute('INSERT INTO moex417.trade(provider,market,ticker,session,trade_id,board,trade_time,price,quantity,payload_text,digest) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(*q,r['board'],r['time'],r['price'],r['quantity'],raw,h))
    def trade_exists(self,c,meta,session,row):
        r=c.execute('SELECT payload_text,digest FROM moex417.trade WHERE provider=%s AND market=%s AND ticker=%s AND session=%s AND trade_id=%s',(meta['provider'],meta['market'],meta['ticker'],session,row['id'])).fetchone()
        return self.decode(r)==row
    def trade_page(self,provider,market,ticker,session,after,limit,p=None):
        from model import day
        import re
        day(session);need(provider=='moex' and market=='stock/shares' and re.fullmatch('[A-Z0-9._-]{1,32}',ticker) and isinstance(after,str) and re.fullmatch('[0-9]{1,19}',after) and type(limit) is int and 1<=limit<=1000,'invalid trade page')
        with self.connect() as c:
            pub=self.check_marker(c,p)
            rs=c.execute('SELECT payload_text,digest FROM moex417.trade WHERE provider=%s AND market=%s AND ticker=%s AND session=%s AND trade_id>%s AND publication<=%s ORDER BY trade_id LIMIT %s',(provider,market,ticker,session,after,pub,limit)).fetchall()
            return {'publication':pub,'items':[self.decode(r) for r in rs]}
    def register_instrument(self,x):
        e=record('instrument',x)
        with self.connect() as c:
            self.lock(c);self.put(c,e);return self.latest(c,'instrument',e['key'])
    def tick_commit(self,expected,next_state,chunk):
        a=record('tickstate',next_state);b=record('ticks',chunk)
        need(next_state['meta']==chunk['meta'] and next_state['session']==chunk['session'] and next_state['lastId']==chunk['lastId'] and next_state['rows'][-min(100,len(chunk['rows'])):]==chunk['rows'][-100:],'trade chunk/state mismatch')
        with self.connect() as c:
            self.lock(c);old=self.latest(c,'tickstate',a['key'])
            if old==next_state and self.latest(c,'ticks',b['key'])==chunk:return {'status':'duplicate'}
            need((None if old is None else [old['session'],old['lastId']])==expected,'trade cursor conflict')
            same=old and old['session']==chunk['session']
            need(not old or chunk['session']>=old['session'],'older session')
            need(not same or int(chunk['rows'][0]['id'])>int(old['lastId']),'overlapping trade IDs')
            need(next_state['count']==(old['count'] if same else 0)+len(chunk['rows']),'trade count mismatch')
            need(next_state['rows']==((old['rows'] if same else [])+chunk['rows'])[-100:],'trade tail mismatch')
            self.trade_rows(c,chunk);self.put(c,b,conflict=True);self.put(c,a);return {'status':'committed'}
    def list_events(self,ns,p=None,after='',limit=100):
        need(ns in MARKET|BULK|{'instrument'} and isinstance(after,str) and type(limit) is int and 1<=limit<=1000,'invalid page')
        with self.connect() as c:
            p=self.check_marker(c,p)
            rs=c.execute('''SELECT DISTINCT ON(logical_key) payload_text,digest,logical_key FROM moex417.event
            WHERE namespace=%s AND publication<=%s AND logical_key>%s ORDER BY logical_key,publication DESC LIMIT %s''',(ns,p,after,limit)).fetchall()
            return {'publication':p,'items':[self.decode(r) for r in rs],'next':rs[-1][2] if len(rs)==limit else None}
    def event_revisions(self,ns,k,after=0,limit=100):
        need(ns in MARKET|BULK|{'instrument'} and isinstance(k,str) and len(k)<=1200 and uint(after) and type(limit) is int and 1<=limit<=500,'invalid revisions page')
        with self.connect() as c:
            rs=c.execute('SELECT payload_text,digest,publication FROM moex417.event WHERE namespace=%s AND logical_key=%s AND publication>%s ORDER BY publication LIMIT %s',(ns,k,after,limit)).fetchall()
            return [{'publication':r[2],'sha256':r[1],'value':self.decode(r)} for r in rs]
    def bulk_read(self,series,lo,hi,limit):
        series_parts(series);need(uint(lo) and uint(hi) and lo<=hi and type(limit) is int and 1<=limit<=20001,'invalid bulk range')
        with self.connect() as c:
            rs=c.execute('''SELECT DISTINCT ON(market_ms) payload_text,digest FROM moex417.event
            WHERE namespace='bulk/bars' AND series=%s AND market_ms BETWEEN %s AND %s ORDER BY market_ms,publication DESC LIMIT %s''',(series,lo,hi,limit)).fetchall()
            return [self.decode(r) for r in rs]
    def bulk_read_fenced(self,series,lo,hi,limit,publication=None):
        """Logical snapshot: publication IDs are allocated under the global transaction lock."""
        series_parts(series);need(uint(lo) and uint(hi) and lo<=hi and type(limit) is int and 1<=limit<=2001,'invalid fenced window')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            c.execute("SET LOCAL statement_timeout='5000ms'")
            c.execute("SET LOCAL lock_timeout='750ms'")
            marker=self.check_marker(c,publication)
            rs=c.execute("""SELECT DISTINCT ON(market_ms) payload_text,digest FROM moex417.event
                WHERE namespace='bulk/bars' AND series=%s AND market_ms BETWEEN %s AND %s AND publication<=%s
                ORDER BY market_ms,publication DESC LIMIT %s""",(series,lo,hi,marker,limit)).fetchall()
            return marker,[self.decode(r) for r in rs]
    def bulk_tile_revisions(self,series,lo,hi,publication=None):
        """One read-only marker and grouped source-range revision query."""
        series_parts(series);need(uint(lo) and uint(hi) and lo<=hi and hi-lo<20000*60000,'invalid tile range')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            c.execute("SET LOCAL statement_timeout='3000ms'")
            marker=self.check_marker(c,publication)
            rows=c.execute("""SELECT market_ms/86400000 AS day,max(publication)
                FROM moex417.event WHERE namespace='bulk/bars' AND series=%s
                AND market_ms BETWEEN %s AND %s AND publication<=%s GROUP BY 1""",
                (series,lo,hi,marker)).fetchall()
        return marker,dict(rows)
    def bulk_calendar_revisions(self,series,lo,hi,ranges,publication=None):
        """One marker and one bounded query over disjoint trading-day envelopes and gaps."""
        series_parts(series)
        need(uint(lo) and uint(hi) and lo<=hi and hi-lo<90000*60000 and isinstance(ranges,list)
             and 1<=len(ranges)<=733,'invalid calendar tile ranges')
        cursor=lo;params=[]
        for i,pair in enumerate(ranges):
            need(isinstance(pair,(tuple,list)) and len(pair)==2,'invalid calendar tile bounds')
            a,b=pair
            need(uint(a) and uint(b) and a==cursor and a<=b<=hi,'invalid calendar tile partition')
            params.append(dict(i=i,a=a,b=b));cursor=b+1
        need(cursor==hi+1,'incomplete calendar tile partition')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            c.execute("SET LOCAL statement_timeout='3000ms'")
            c.execute("SET LOCAL lock_timeout='750ms'")
            marker=self.check_marker(c,publication)
            rows=c.execute("""SELECT q.i,coalesce(r.rev,0)
                FROM jsonb_to_recordset(%s::jsonb) AS q(i int,a bigint,b bigint)
                CROSS JOIN LATERAL (SELECT max(publication) AS rev FROM moex417.event
                    WHERE namespace='bulk/bars' AND series=%s AND market_ms BETWEEN q.a AND q.b
                    AND publication<=%s) r ORDER BY q.i""",(canonical(params),series,marker)).fetchall()
        need([i for i,_ in rows]==list(range(len(ranges))),'invalid calendar revision result')
        return marker,[v for _,v in rows]
    def bulk_aggregate_pages(self,series,lo,hi,publication=None):
        """One bounded read-only snapshot, one ordered scan, cursor batches."""
        series_parts(series)
        need(uint(lo) and uint(hi) and lo<=hi and hi-lo<90000*60000,'invalid aggregate range')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            c.execute("SET LOCAL statement_timeout='15s'")
            marker=self.check_marker(c,publication)
            with c.cursor(name='sf482_aggregate') as cur:
                cur.execute("""SELECT DISTINCT ON(market_ms) payload_text,digest FROM moex417.event
                    WHERE namespace='bulk/bars' AND series=%s AND market_ms BETWEEN %s AND %s AND publication<=%s
                    ORDER BY market_ms,publication DESC LIMIT %s""",(series,lo,hi,marker,20001 if hi-lo<20000*60000 else 90001))
                while True:
                    rs=cur.fetchmany(2000)
                    yield marker,[self.decode(r) for r in rs]
                    if len(rs)<2000:break
    def chart_calendar(self,market,board,lo,hi,publication=None):
        from chartpro.calendar import bounds,sessions_from_records
        start,end=bounds(lo,hi);scope='|'.join((market,board,'Europe/Moscow'))
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            marker=self.check_marker(c,publication)
            rows=c.execute("""SELECT DISTINCT ON(logical_key) logical_key,id,publication,payload_text,digest,evidence_id
                FROM moex421.record WHERE kind='calendar' AND scope=%s AND logical_key BETWEEN %s AND %s
                AND publication<=%s ORDER BY logical_key,publication DESC,id DESC LIMIT 160""",
                (scope,start.isoformat(),end.isoformat(),marker)).fetchall()
            records=[]
            for day,rid,n,raw,h,eid in rows:
                v=self.decode((raw,h))
                need(v['date']==day and v['evidenceId']==eid and digest(['calendar',scope,day,v])==rid,'calendar record identity mismatch')
                records.append({**v,'id':rid,'publication':n})
        sessions,proof=sessions_from_records(records,market,board,lo,hi)
        return marker,sessions,proof
    def bulk_read_latest(self,series,lo,hi,limit):
        series_parts(series);need(uint(lo) and uint(hi) and lo<=hi and type(limit) is int and 1<=limit<=2001,'invalid chart window')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            c.execute("SET LOCAL statement_timeout='5000ms'")
            c.execute("SET LOCAL lock_timeout='750ms'")
            # Limit distinct timestamps first, then seek latest revision of each.
            # Existing event_bars can serve the reverse key scan and point lookups.
            rs=c.execute("""WITH recent AS (
                SELECT DISTINCT market_ms FROM moex417.event
                WHERE namespace='bulk/bars' AND series=%s AND market_ms BETWEEN %s AND %s
                ORDER BY market_ms DESC LIMIT %s
            ) SELECT e.payload_text,e.digest FROM recent r
            CROSS JOIN LATERAL (SELECT payload_text,digest FROM moex417.event
                WHERE namespace='bulk/bars' AND series=%s AND market_ms=r.market_ms
                ORDER BY publication DESC LIMIT 1) e ORDER BY r.market_ms""",(series,lo,hi,limit,series)).fetchall()
            return [self.decode(r) for r in rs]
    def bulk_lookup(self,id,ticker):
        with self.connect() as c:
            rs=c.execute('''SELECT DISTINCT ON(logical_key) payload_text,digest FROM moex417.event
             WHERE namespace='bulk/meta' AND (payload_text::jsonb)->>'id'=%s AND (payload_text::jsonb)->>'ticker'=%s
             ORDER BY logical_key,publication DESC LIMIT 1001''',(id,ticker)).fetchall()
            need(len(rs)<=1000,'bulk lookup limit');return [x for x in map(self.decode,rs) if x.get('from') is not None]
    def bulk_get(self):
        with self.connect() as c:
            p=self.check_marker(c,None);j=self.latest(c,'bulk/jobs','active',p)
            if j and j.get('itemKey'):
                x=self.latest(c,'bulk/catalog',j['itemKey'],p);need(x is not None,'queue missing catalog');return {**j,'items':x['items']}
            return j
    def bulk_groups(self,c,groups,conflict=False):
        added=[]
        for g in groups:
            m=g['meta'];s='|'.join(str(m[k]) for k in ('id','market','engine','board','ticker','symbol','tf','native','sig'));series_parts(s)
            rows=g['rows'];need(isinstance(rows,list) and len(rows)<=20000 and [r['t'] for r in rows]==sorted(set(r['t'] for r in rows)),'unordered/duplicate bulk rows')
            old=self.latest(c,'bulk/meta',s);n=0
            for r in rows:
                e=record('bulk/bars',{**r,'series':s})
                status=self.put(c,e,conflict=conflict);n+=status=='inserted'
            w=g.get('covered');ranges=list((old or {}).get('covered',[]))
            if w is not None:
                need(isinstance(w,list) and len(w)==2 and all(uint(v) for v in w) and w[0]<=w[1],'invalid covered range')
                ranges.append(w)
            merged=[]
            for a,b in sorted(ranges):
                if merged and a<=merged[-1][1]+1:merged[-1][1]=max(b,merged[-1][1])
                else:merged.append([a,b])
            starts=[v for v in [(old or {}).get('from'),rows[0]['t'] if rows else None] if v is not None]
            ends=[v for v in [(old or {}).get('to'),rows[-1]['t'] if rows else None] if v is not None]
            if rows or old or w:
                e=record('bulk/meta',{**m,'series':s,'from':min(starts) if starts else None,'to':max(ends) if ends else None,'seen':(old or {}).get('seen',0)+n,'covered':merged[-256:],'updatedAt':now(),'completedAt':now() if g.get('completed') else (old or {}).get('completedAt')})
                self.put(c,e);self.add_instrument(c,dict(provider=m['id'],instrument=m['symbol'],venue='unknown',board=m['board'],currency='unknown',unit='unknown',adjustment='unknown',timeframe=m['tf'],variant=m['sig']))
            added.append(n)
        return added
    def bulk_pair(self,groups):
        need(isinstance(groups,list) and len(groups)==2,'two groups required')
        with self.connect() as c:
            self.lock(c);return {'added':self.bulk_groups(c,groups,True),'d1':groups[0]['series'],'m1':groups[1]['series']}
    def bulk_commit(self,job,meta,rows,completed,covered):
        need(isinstance(job,dict) and isinstance(job.get('items'),list) and type(job.get('expected')) is bool and uint(job.get('rev')),'invalid queue request')
        with self.connect() as c:
            self.lock(c);old=self.latest(c,'bulk/jobs','active')
            if job['expected']:need(old and old['runId']==job['runId'] and old['rev']==job['rev'],'queue changed in another tab')
            else:need(not old or old['state']!='running','another queue running')
            saved={**job,'rev':job['rev']+1,'expected':True,'updatedAt':now()}
            k='|'.join(str(saved[f]) for f in ('runId','source','group','offset')) if job['items'] else None;saved['itemKey']=k
            if k:self.put(c,record('bulk/catalog',{'key':k,'items':job['items']}))
            if meta:self.bulk_groups(c,[dict(meta=meta,rows=rows,covered=covered,completed=completed)])
            self.put(c,record('bulk/jobs',{**saved,'items':[]}))
            return saved
    def migrate_all(self,raw,preview,sha=None):
        daily,events,report=migration417(raw)
        need(preview or sha==report['sha256'],'preview hash mismatch')
        with self.connect() as c:
            self.lock(c)
            # verify references against incoming or existing SQL archive before any writes
            idx={(e['ns'],e['key']):e['payload'] for e in events}
            def ref(ns,k):return idx.get((ns,k)) or self.latest(c,ns,k)
            for e in events:
                if e['ns']=='bulk/bars':
                    m=ref('bulk/meta',e['series']);need(m is not None and m.get('from') is not None and m.get('to') is not None and m['from']<=e['t']<=m['to'],'bar outside series metadata')
                if e['ns']=='bulk/jobs':
                    for lane in [e['payload'],*e['payload']['deferred']]:
                        if lane.get('itemKey'):
                            cat=ref('bulk/catalog',lane['itemKey']);need(cat and lane['item']<=len(cat['items']),'queue catalog missing')
            all_trades={}
            for e in events:
                if e['ns']=='ticks':
                    chunk=e['payload'];m=chunk['meta']
                    for r in chunk['rows']:
                        k=(m['provider'],m['market'],m['ticker'],chunk['session'],r['id'])
                        need(k not in all_trades or all_trades[k]==r,'conflicting trade in backup');all_trades[k]=r
            for e in events:
                if e['ns']=='tickstate':
                    x=e['payload'];m=x['meta']
                    for r in x['rows']:
                        k=(m['provider'],m['market'],m['ticker'],x['session'],r['id'])
                        need(all_trades.get(k)==r or self.trade_exists(c,m,x['session'],r),'tickstate references absent trade')
            self.write(daily,preview,c)
            results={}
            trade_ids={}
            for e in events:
                if e['ns']=='ticks':
                    chunk=e['payload'];m=chunk['meta']
                    for r in chunk['rows']:
                        k=(m['provider'],m['market'],m['ticker'],chunk['session'],r['id'])
                        need(k not in trade_ids or trade_ids[k]==r,'conflicting trade in backup');trade_ids[k]=r
                    self.trade_rows(c,chunk,preview)
                status=self.put(c,e,preview,conflict=e['ns'] not in ('snapshot','public','news'))
                results[status]=results.get(status,0)+1
                if not preview and e['ns']=='bulk/meta':
                    m=e['payload'];self.add_instrument(c,dict(provider=m['id'],instrument=m['symbol'],venue='unknown',board=m['board'],currency='unknown',unit='unknown',adjustment='unknown',timeframe=m['tf'],variant=m['sig']))
            return {**report,'committed':not preview,'results':results}
