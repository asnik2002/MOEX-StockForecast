"""Strict, dependency-free API boundary. No secrets or raw provider URLs stored."""
import datetime as dt, hashlib, json, math, re, time

MAX_ROWS=20000
def canonical(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x): return hashlib.sha256(canonical(x).encode()).hexdigest()
def need(ok,msg):
    if not ok: raise ValueError(msg)
def day(s):
    need(isinstance(s,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',s),'invalid day')
    return dt.date.fromisoformat(s).isoformat()
def stamp(s):
    need(isinstance(s,str) and len(s)<=40,'invalid retrieval timestamp')
    x=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
    need(x.tzinfo is not None and x<=dt.datetime.now(dt.timezone.utc)+dt.timedelta(days=1),'invalid retrieval timestamp')
    return x.astimezone(dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def ident(m):
    need(isinstance(m,dict),'invalid identity')
    fields={'provider':r'moex|alor|finam|tbank|custom|file','ticker':r'[-A-Z0-9._:=]{1,64}','group':r'[-A-Za-z0-9_]{1,40}','board':r'[-A-Za-z0-9_.]{1,40}','variant':r'[a-f0-9]{64}','interval':r'D1'}
    out={}
    for k,p in fields.items():
        v=m.get(k);need(isinstance(v,str) and re.fullmatch(p,v),'invalid identity '+k);out[k]=v
    return out
def key(m): return 'series:'+json.dumps(ident(m),ensure_ascii=False,separators=(',',':'))
def keymeta(k):
    need(isinstance(k,str) and len(k)<=512 and k.startswith('series:'),'invalid series key')
    m=ident(json.loads(k[7:]));need(key(m)==k,'noncanonical series key');return m
def num(v): return type(v) in (int,float) and math.isfinite(v) and abs(v)<=1e30
def row(r,m):
    need(isinstance(r,dict),'invalid candle')
    o={'date':day(r.get('date'))}
    for k in ('open','high','low','close'):
        v=r.get(k);need(num(v) and v>0,'invalid OHLC');o[k]=float(v)
    need(o['low']<=min(o['open'],o['close']) and o['high']>=max(o['open'],o['close']),'inconsistent OHLC')
    for k in ('volume','value','trades'):
        v=r.get(k);need(v is None or num(v) and v>=0,'invalid '+k);o[k]=None if v is None else float(v)
    for k,expected in [('provider',m['provider']),('ticker',m['ticker']),('marketGroup',m['group']),('board',m['board'])]:
        for p in [r,r.get('provenance') or {},r.get('sf4Provenance') or {}]:
            need(isinstance(p,dict) and p.get(k) in (None,'',expected),'source/board mismatch '+k)
    o['board']=r.get('board') or ''
    o['retrievedAt']=stamp(r.get('retrievedAt'))
    c=r.get('currency') or ''
    need(isinstance(c,str) and (not c or re.fullmatch(r'[A-Z]{3}',c.strip().upper())),'invalid currency')
    c=c.strip().upper()
    o['currency']='' if c in ('UNK','XXX','XTS','ZZZ') else c
    for k in ('unit','adjustment','venue'):
        v=r.get(k) or 'unknown';need(isinstance(v,str) and re.fullmatch(r'[-A-Za-z0-9_.]{1,40}',v),'invalid '+k);o[k]=v
    return o
def dimensions(rows):
    ds=[{k:r[k] for k in ('board','currency','unit','adjustment','venue')} for r in rows]
    need(not ds or all(x==ds[0] for x in ds),'mixed quote dimensions; separate series required')
    return ds[0] if ds else None
def batch(x,migration=False):
    need(isinstance(x,dict),'invalid batch')
    m=ident(x.get('meta')); w=x.get('window');need(isinstance(w,dict),'invalid window')
    a,b=day(w.get('from')),day(w.get('to'));need(a<=b,'reversed interval')
    t=x.get('at');need(type(t) is int and 0<=t<=int(time.time()*1000)+86400000,'invalid attempt time')
    rs=x.get('rows');need(isinstance(rs,list) and len(rs)<=MAX_ROWS,'invalid row count')
    rs=[row(r,m) for r in rs]
    dates=[r['date'] for r in rs];need(dates==sorted(set(dates)) and all(a<=d<=b for d in dates),'duplicate, unordered or out of range candle')
    need(type(x.get('complete')) is bool,'invalid completion flag')
    q=x.get('quality') or {};need(isinstance(q,dict),'invalid quality')
    q={k:v for k,v in q.items() if k in ('sourceRows','validRows','skippedRows','invalidDateRows','invalidOHLCRows','duplicateDates','gapCount') and type(v) is int and 0<=v<=10000000}
    return {'meta':m,'key':key(m),'window':{'from':a,'to':b},'rows':rs,'at':t,'complete':x['complete'] and not migration and not q.get('skippedRows',0),'migration':migration,'quality':q,'dimensions':dimensions(rs)}
def migration(data):
    need(isinstance(data,dict) and data.get('schema')=='moex-archive-v1' and isinstance(data.get('records'),list) and len(data['records'])<=20000,'invalid backup')
    batches=[]; skipped={}; rejected=[]; seen=set()
    for i,r in enumerate(data['records']):
        try:
            need(isinstance(r,dict),'invalid record')
            kind=r.get('kind')
            if kind!='series':
                need(kind in ('snapshot','public','news','ticks','tickstate'),'unknown record type')
                skipped[kind]=skipped.get(kind,0)+1;continue
            m=ident(r.get('meta'));k=key(m);need(r.get('key')==k and k not in seen,'duplicate or mismatched key');seen.add(k)
            rs=r.get('rows');need(isinstance(rs,list) and rs,'empty or invalid series')
            batches.append(batch({'meta':m,'window':{'from':rs[0]['date'],'to':rs[-1]['date']},'rows':rs,'at':r.get('updatedAt'),'complete':False},True))
        except (ValueError,TypeError,KeyError,IndexError,OverflowError) as e: rejected.append({'index':i,'reason':str(e)[:180]})
    return batches,{'sha256':digest(data),'series':len(batches),'rows':sum(len(b['rows']) for b in batches),'skipped':skipped,'rejected':rejected}
