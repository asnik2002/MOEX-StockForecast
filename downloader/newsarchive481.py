"""Bounded append/revision news archive using existing moex417.event, no migration."""
import datetime as dt
import hashlib,json,re
from urllib.parse import urlsplit,parse_qsl
from extended_model import record

TICKER=re.compile(r'^[A-Z0-9_-]{1,32}$')
SECRET=re.compile(r'token|secret|password|signature|apikey|api_key|authorization|credential',re.I)
def day(s):
    if not isinstance(s,str) or len(s)!=10 or dt.date.fromisoformat(s).isoformat()!=s:raise ValueError('Invalid ISO date')
    return s
def normalize(x):
    keys={'date','title','summary','url','source','tickers','category','dateKind'}
    if not isinstance(x,dict) or set(x)!=keys:raise ValueError('Invalid news record')
    d=day(x['date'])
    for k,limit in [('title',300),('summary',1200),('source',120),('category',40),('dateKind',32)]:
        if not isinstance(x[k],str) or len(x[k])>limit or not x[k].strip():raise ValueError('Invalid news text')
    u=x['url']
    if not isinstance(u,str) or len(u)>1800:raise ValueError('Invalid URL')
    parsed=urlsplit(u)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or any(SECRET.search(k) for k,_ in parse_qsl(parsed.query)):raise ValueError('News URL rejected')
    if not isinstance(x['tickers'],list) or not 1<=len(x['tickers'])<=100 or any(not isinstance(t,str) or not TICKER.fullmatch(t) for t in x['tickers']):raise ValueError('Invalid ticker')
    if x['dateKind'] not in ('publication','event'):raise ValueError('Invalid date kind')
    return {**x,'date':d,'tickers':sorted(set(x['tickers']))}
def action(repo,verb,x):
    if verb=='put':
        import time
        rows=x.get('rows')
        if not isinstance(rows,list) or not 1<=len(rows)<=300:raise ValueError('1–300 records per batch')
        records={}
        for row in rows:
            p=normalize(row)
            k='news:'+hashlib.sha256(json.dumps(['archive481',p['date'],p['url']],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
            if k in records:p['tickers']=sorted(set(records[k]['payload']['payload']['tickers']+p['tickers']))
            records[k]=record('news',dict(kind='news',key=k,updatedAt=int(time.time()*1000),payload={'scope':'archive481',**p}))
        with repo.connect() as c:
            repo.lock(c)
            # Compare canonical payload, not collection timestamp: unchanged news
            # must not generate new revisions every time a feed is refreshed.
            prior=c.execute("""SELECT DISTINCT ON (logical_key) logical_key,payload_text,digest
                FROM moex417.event WHERE namespace='news' AND logical_key=ANY(%s)
                ORDER BY logical_key,publication DESC""",(list(records),)).fetchall()
            old={k:repo.decode((raw,digest)) for k,raw,digest in prior}
            changes=[]
            for k,e in records.items():
                prev=old.get(k)
                if prev and prev['payload']==e['payload']['payload']:continue
                if prev:
                    incoming=e['payload']
                    incoming['payload']['tickers']=sorted(set(prev['payload'].get('tickers',[])+incoming['payload']['tickers']))
                    if prev['payload']==incoming['payload']:continue
                    incoming['updatedAt']=max(incoming['updatedAt'],prev['updatedAt']+1)
                    e=record('news',incoming)
                changes.append(e)
            statuses=repo.put_many(c,changes) if changes else []
        return {'accepted':len(records),'inserted':sum(v=='inserted' for v in statuses)}
    if verb=='read':
        lo=day(x.get('from'));hi=day(x.get('to'));ticker=x.get('ticker','all')
        if lo>hi or not isinstance(ticker,str) or ticker!='all' and not TICKER.fullmatch(ticker):raise ValueError('Invalid filters')
        with repo.connect() as c:
            rs=c.execute("""WITH latest AS (
                SELECT DISTINCT ON (logical_key) payload_text,digest FROM moex417.event
                WHERE namespace='news' AND (payload_text::jsonb)->'payload'->>'scope'='archive481'
                ORDER BY logical_key,publication DESC)
                SELECT payload_text,digest FROM latest
                WHERE (payload_text::jsonb)->'payload'->>'date' BETWEEN %s AND %s
                AND (%s='all' OR ((payload_text::jsonb)->'payload'->'tickers') ? %s)
                ORDER BY (payload_text::jsonb)->'payload'->>'date' DESC LIMIT 3001""",(lo,hi,ticker,ticker)).fetchall()
            return {'rows':[{k:v for k,v in repo.decode(r)['payload'].items() if k!='scope'} for r in rs[:3000]],'truncated':len(rs)>3000}
    raise ValueError('Unknown news archive action')
