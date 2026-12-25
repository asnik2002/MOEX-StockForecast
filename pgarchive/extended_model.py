import json,re,time,hashlib,math
from urllib.parse import urlsplit,parse_qsl
from model import need,canonical,digest,day,num,batch,key,ident,MAX_ROWS
MARKET={'snapshot','public','news','ticks','tickstate'}
BULK={'bulk/catalog','bulk/jobs','bulk/meta','bulk/bars'}
try:
    from downloader.global_ids import GLOBAL
except ModuleNotFoundError:
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from downloader.global_ids import GLOBAL
PROVIDERS={'moex','alor','finam','tbank','custom','file'}|set(GLOBAL)
SECRET=re.compile(r'^(?:access.?token|refresh.?token|token|api.?key|authorization|password|secret|client.?secret|signature|cookie|set.cookie)$',re.I)
SAFE=re.compile(r'^[-A-Za-z0-9._:@/=+]{1,160}$')
def uint(x):return type(x) is int and 0<=x<=9007199254740991
def now():return int(time.time()*1000)
def js_hash(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def textkey(x,lim=1200):return isinstance(x,str) and 0<len(x)<=lim and not re.search(r'[\x00-\x1f\x7f]',x)
def scrub(x,depth=0):
    need(depth<=40,'payload nesting limit')
    if isinstance(x,dict):
        for k,v in x.items():
            need(isinstance(k,str) and not SECRET.fullmatch(k) and k not in ('__proto__','constructor','prototype'),'sensitive or unsafe field')
            scrub(v,depth+1)
    elif isinstance(x,list):
        need(len(x)<=100000,'array limit')
        for v in x:scrub(v,depth+1)
    elif isinstance(x,str):
        need(len(x)<=16777216,'string limit')
        # The public cache can contain JSON text, not a URL or a credential store.
        if x.startswith(('http://','https://')):
            u=urlsplit(x);need(not u.username and not u.password and not any(SECRET.fullmatch(k) for k,v in parse_qsl(u.query)),'secret in URL')
        need(not re.search(r'(?i)\bBearer\s+[A-Za-z0-9._~-]{12,}',x),'bearer credential')
    elif type(x) in (float,int):need(num(x),'invalid number')
    else:need(x is None or type(x) is bool,'invalid JSON')
def series_parts(s):
    need(textkey(s,1100),'invalid series');p=s.split('|')
    need(len(p)==9 and p[0] in PROVIDERS and all(textkey(v,160) for v in p[1:-1]) and re.fullmatch('[a-f0-9]{64}',p[-1]),'invalid bulk series')
    return p
def instrument(x):
    need(isinstance(x,dict),'invalid instrument')
    fields=('provider','instrument','venue','board','currency','unit','adjustment','timeframe','variant')
    o={k:x.get(k,'unknown') for k in fields}
    need(o['provider'] in PROVIDERS and all(isinstance(v,str) and SAFE.fullmatch(v) for k,v in o.items() if k!='variant') and re.fullmatch('[a-f0-9]{64}',o['variant']),'invalid instrument dimensions')
    need(o['currency']=='unknown' or re.fullmatch('[A-Z]{3}',o['currency']) and o['currency'] not in ('XXX','XTS','UNK','ZZZ'),'invalid explicit currency')
    return {**o,'key':js_hash([o[k] for k in fields]),'updatedAt':x.get('updatedAt',now())}
def tick(x):
    m=x.get('meta',{});need(m.get('provider')=='moex' and m.get('market')=='stock/shares' and re.fullmatch('[A-Z0-9._-]{1,32}',m.get('ticker','')),'invalid tick source')
    day(x.get('session'));rs=x.get('rows');need(isinstance(rs,list) and 0<len(rs)<=(1000 if x['kind']=='ticks' else 100),'invalid tick count')
    prev=0
    for r in rs:
        i=r.get('id');need(isinstance(i,str) and re.fullmatch('[1-9][0-9]{0,18}',i) and int(i)>prev,'invalid trade order');prev=int(i)
        need(re.fullmatch('[A-Z0-9_-]{1,16}',r.get('board','')) and re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d{1,9})?',r.get('time','')) and num(r.get('price')) and r['price']>0 and uint(r.get('quantity')) and r['quantity']>0,'invalid trade')
    need(x.get('lastId')==rs[-1]['id'],'invalid cursor')
    parts=[m['provider'],m['market'],m['ticker']]+([x['session'],rs[0]['id'],x['lastId']] if x['kind']=='ticks' else [])
    need(x['key']==x['kind']+':'+js_hash(parts),'invalid tick key')
    if x['kind']=='tickstate':need(uint(x.get('count')) and x['count']>=len(rs) and all(type(x.get(k)) is bool for k in ('pending','partialStart','sessionGap')),'invalid tick state')
def record(ns,x):
    need(isinstance(x,dict),'record object required');scrub(x)
    if ns in MARKET:
        need(x.get('kind')==ns and re.fullmatch(ns+':[a-f0-9]{64}',x.get('key','')) and uint(x.get('updatedAt')) and x['updatedAt']<=now()+86400000,'invalid market key/time')
        if ns in ('ticks','tickstate'):tick(x)
        else:need(isinstance(x.get('payload'),dict),'invalid market payload')
        k=x['key'];series=None;t=None
    elif ns=='bulk/bars':
        series=x.get('series');series_parts(series);t=x.get('t')
        need(uint(t) and t<=now()+259200000 and all(num(x.get(f)) for f in ('o','h','l','c')) and x['l']<=min(x['o'],x['c']) and x['h']>=max(x['o'],x['c']) and (x.get('v') is None or num(x['v']) and x['v']>=0) and (x.get('final') is None or type(x['final']) is bool),'invalid intraday OHLCV')
        k=series+'|'+str(t)
    elif ns=='bulk/meta':
        series=x.get('series');p=series_parts(series)
        need([x.get(f) for f in ('id','market','engine','board','ticker','symbol','tf','native','sig')]==p,'series metadata mismatch')
        need(uint(x.get('seen')) and all(x.get(f) is None or uint(x[f]) for f in ('from','to')) and (x.get('from') is None or x.get('to') is None or x['from']<=x['to']),'invalid metadata')
        ranges=x.get('covered');need(isinstance(ranges,list) and len(ranges)<=256,'invalid coverage');prev=-1
        for w in ranges:
            need(isinstance(w,list) and len(w)==2 and all(uint(v) for v in w) and prev<w[0]<=w[1],'invalid coverage window');prev=w[1]
        k=series;t=None
    elif ns=='bulk/catalog':
        k=x.get('key');need(textkey(k,300) and isinstance(x.get('items'),list) and len(x['items'])<=50000,'invalid catalog')
        for i in x['items']:
            need(isinstance(i,dict) and all(isinstance(i.get(f),str) and SAFE.fullmatch(i[f]) for f in ('ticker','symbol','board','market','engine')) and all(i.get(f) is None or uint(i[f]) for f in ('from1','fromD')),'invalid catalog item')
        series=t=None
    elif ns=='bulk/jobs':
        k=x.get('key');need(k=='active' and re.fullmatch('[a-f0-9-]{36}',x.get('runId','')) and uint(x.get('rev')) and x.get('state') in ('ready','running','paused','blocked','deferred','done') and uint(x.get('from')) and uint(x.get('to')) and x['from']<=x['to'] and isinstance(x.get('providers'),list) and 1<=len(x['providers'])<=6 and all(p.get('id') in {'moex','alor','finam','tbank','custom','file'} and re.fullmatch('[a-f0-9]{64}',p.get('sig','')) for p in x['providers']) and isinstance(x.get('deferred'),list) and len(x['deferred'])<=6 and x.get('items')==[],'invalid queue')
        for lane in [x,*x['deferred']]:
            need(all(uint(lane.get(f)) for f in ('source','group','item','frame','off')) and lane['source']<=len(x['providers']) and (lane.get('itemKey') is None or lane['itemKey']=='|'.join(str(v) for v in (x['runId'],lane['source'],lane['group'],lane.get('offset')))),'invalid queue cursor')
        series=t=None
    elif ns=='instrument':
        x=instrument(x);k=x['key'];series=t=None
    else:raise ValueError('unknown namespace')
    updated=x.get('updatedAt',0)
    need(uint(updated) and updated<=now()+86400000,'invalid update time')
    raw=canonical(x);need(len(raw.encode())<=16777216,'record size')
    return dict(ns=ns,key=k,series=series,t=t,updated=updated,payload=x,raw=raw,sha256=hashlib.sha256(raw.encode()).hexdigest())
def adapt_legacy(raw):
    # old JSON D1 and full NDJSON backups; no claims of original coverage or historic knowability.
    if isinstance(raw,dict):
        need(raw.get('schema')=='moex-archive-v1' and isinstance(raw.get('records'),list),'invalid JSON archive')
        return [('market/records',x) for x in raw['records']]
    need(isinstance(raw,str) and raw.endswith('\n'),'truncated NDJSON')
    lines=raw.split('\n')[:-1];need(len(lines)>=2,'missing footer')
    h='0'*64;counts={k:0 for k in ('market/records','bulk/catalog','bulk/jobs','bulk/meta','bulk/bars')};out=[]
    head=json.loads(lines[0]);need(head.get('schema')=='moex-full-backup-v1' and head.get('type')=='header','invalid full header')
    h=js_hash([h,lines[0]])
    for line in lines[1:-1]:
        e=json.loads(line);t=e.get('table');need(e.get('type')=='record' and t in counts,'invalid backup record');counts[t]+=1;out.append((t,e['value']));h=js_hash([h,line])
    end=json.loads(lines[-1]);need(end.get('type')=='footer' and end.get('sha256Chain')==h and end.get('counts')==counts and end.get('total')==len(out),'backup checksum or counts mismatch')
    return out
def migration417(raw):
    src=adapt_legacy(raw);need(len(src)<=100000,'migration record limit')
    events=[];daily=[];seen=set()
    for tag,x in src:
        if tag=='market/records' and x.get('kind')=='series':
            m=ident(x['meta']);need(x['key']==key(m) and x.get('rows'),'invalid D1 archive')
            rs=x['rows'];b=batch(dict(meta=m,window={'from':rs[0]['date'],'to':rs[-1]['date']},rows=rs,at=x['updatedAt'],complete=False),True)
            k=('D1',b['key']);daily.append(b)
        else:
            ns=x.get('kind') if tag=='market/records' else tag
            if ns=='bulk/jobs' and x.get('state')=='running':x={**x,'state':'paused','problem':'Restored, explicit resume required'}
            if ns=='bulk/meta':x={**x,'covered':[],'completedAt':None} # imported coverage not verified
            e=record(ns,x);k=(ns,e['key']);events.append(e)
        need(k not in seen,'duplicate backup key');seen.add(k)
    return daily,events,{'sha256':digest(raw),'D1':len(daily),'records':len(events),'rows':sum(len(b['rows']) for b in daily),'counts':{ns:sum(e['ns']==ns for e in events) for ns in sorted({e['ns'] for e in events})}}
