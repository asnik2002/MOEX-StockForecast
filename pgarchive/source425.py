"""Reviewed, bounded D1 synchronization. Cursor completeness != trading coverage."""
import base64,hashlib,json,csv,io
from decimal import Decimal
from datetime import date,timedelta,timezone
from model import need,day,digest,key,batch
from source424 import parse,unique,number,fmt,MAX
from validation421 import code,stamp
from validation422 import currency
from reference418 import isin_check
from review420 import sha
MAX_TOTAL=16*1024*1024
FIELDS=['date','open','high','low','close','volume']
def cursor(raw,offset):
    q=json.loads(raw,parse_float=Decimal,object_pairs_hook=unique)
    c=q['history.cursor'];cols=c['columns'];v=c['data']
    need(len(cols)==len(set(cols)) and set(cols)=={'INDEX','TOTAL','PAGESIZE'} and len(v)==1 and len(v[0])==3,'ISS cursor schema')
    x=dict(zip(cols,v[0]));i,t,n=(x[k] for k in ('INDEX','TOTAL','PAGESIZE'))
    need(all(type(k) is int for k in (i,t,n)) and i==offset and 0<=i<=t<=10000 and 1<=n<=1000,'ISS cursor bounds')
    need(len(q['history']['data'])==min(n,t-i),'ISS page count mismatch')
    return t,n
def csv_rows(raw,ctx):
    t=raw.decode('utf-8-sig');need('\x00' not in t,'invalid CSV')
    f=csv.DictReader(io.StringIO(t,newline=''),strict=True);need(f.fieldnames==FIELDS,'exact CSV header required')
    out=[]
    for r in f:
        need(set(r)==set(FIELDS) and all(v is not None for v in r.values()),'CSV width')
        q={k:number(r[k],k!='volume') for k in FIELDS[1:]};need(q['low']<=min(q['open'],q['close'])<=max(q['open'],q['close'])<=q['high'],'OHLC geometry')
        out.append({**ctx,'date':day(r['date']),'adjustment':'raw',**{k:fmt(v) for k,v in q.items()}});need(len(out)<=10000,'CSV row limit')
    return out
def plan(x):
    need(set(x)=={'provider','sourceId','context','zone','from','to','pages','reviewEvidenceId','expectedPrevious'},'exact sync fields')
    provider=x['provider'];ctx=x['context'];src=x['sourceId'];zone=x['zone'];a,b=day(x['from']),day(x['to'])
    need(provider in ('moex-history','reviewed-csv') and code(src) and (src=='moex-history' if provider=='moex-history' else src!='moex-history'),'provider identity')
    need(set(ctx)=={'market','board','ticker','isin','currency'} and all(code(ctx[k]) for k in ('market','board','ticker')) and isin_check(ctx['isin']) and currency(ctx['currency']) and zone in ('UTC','Europe/Moscow'),'identity')
    need(0<=(date.fromisoformat(b)-date.fromisoformat(a)).days<=3660 and sha(x['reviewEvidenceId']) and (x['expectedPrevious'] is None or sha(x['expectedPrevious'])),'window/evidence/head')
    pages=x['pages'];need(isinstance(pages,list) and 1<=len(pages)<=200,'page count');rs=[];raws=[];total=None;offset=0;size=0
    for p in pages:
        need(set(p)=={'offset','base64'} and type(p['offset']) is int and p['offset']==offset and isinstance(p['base64'],str) and len(p['base64'])<=MAX*4//3+8,'page envelope')
        raw=base64.b64decode(p['base64'],validate=True);size+=len(raw);need(0<len(raw)<=MAX and size<=MAX_TOTAL,'page byte limit')
        raws.append(hashlib.sha256(raw).hexdigest())
        if provider=='moex-history':
            t,n=cursor(raw,offset);need(total is None or total==t,'ISS total changed');total=t
            need(offset<t or (t==0 and len(pages)==1),'unexpected trailing page')
            if t:rs.extend(parse(provider,raw,ctx))
            elif t==0: # validate even empty response identity schema
                q=json.loads(raw);need(ctx['market']=='shares' and set(['BOARDID','SECID','TRADEDATE','OPEN','HIGH','LOW','CLOSE','VOLUME'])<=set(q['history']['columns']),'empty history schema')
            offset+=n
        else:
            need(len(pages)==1,'CSV single complete reviewed file');rs=csv_rows(raw,ctx);total=len(rs)
    need(provider!='moex-history' or offset>=total,'missing ISS tail')
    ds=[r['date'] for r in rs];need(len(rs)==total and len(set(ds))==len(ds) and all(a<=d<=b for d in ds),'duplicate/outside dates')
    rs.sort(key=lambda r:r['date'])
    # Unique source/scope/units variant, never silently merges with other archive providers.
    meta={'provider':'moex' if provider=='moex-history' else 'file','ticker':ctx['ticker'],'group':ctx['market'],'board':ctx['board'],'interval':'D1','variant':digest(['source425',src,ctx,zone,'raw','share'])}
    k=key(meta)
    return {'id':digest(x),'key':k,'meta':meta,'rows':rs,'hashes':raws,'cursorTotal':total,'from':a,'to':b,'sourceId':src,'context':ctx,'zone':zone}
def coverage(q,calendar,now):
    cal={r['date']:r for r in calendar};rows={r['date'] for r in q['rows']};missing=[];unexpected=[];unknown=[];unclosed=[];d=date.fromisoformat(q['from']);end=date.fromisoformat(q['to']);used=[];future=[];intervals=[];today=(now+timedelta(hours=3 if q['zone']=='Europe/Moscow' else 0)).date()
    while d<=end:
        s=d.isoformat();c=cal.get(s)
        if d>today:future.append(s)
        if not c:unknown.append(s)
        else:
            used.append(c['id']);intervals.extend((stamp(i['open']),stamp(i['close'])) for i in c['intervals'])
            if c['status']=='trading':
                if stamp(c['intervals'][-1]['close'])>now:unclosed.append(s)
                elif s not in rows:missing.append(s)
            elif s in rows:unexpected.append(s)
        d+=timedelta(days=1)
    intervals.sort();overlap=any(a[1]>b[0] for a,b in zip(intervals,intervals[1:]))
    return dict(complete=not(missing or unexpected or unknown or unclosed or future or overlap),missing=missing,unexpected=unexpected,unknownCalendar=unknown,unclosed=unclosed,future=future,calendarOverlap=overlap,calendarIds=used)
def archive_rows(q,now,existing):
    out=[]
    for r in q['rows']:
        v={k:float(r[k]) for k in FIELDS[1:]}
        need(all(Decimal(str(v[k]))==Decimal(r[k]) for k in v),'lossy archive float conversion')
        item={**v,'date':r['date'],'board':q['context']['board'],'currency':q['context']['currency'],'adjustment':'raw','unit':'price','venue':'MOEX' if q['meta']['provider']=='moex' else 'reviewed-file','retrievedAt':now.isoformat(timespec='milliseconds')}
        old=existing.get(r['date'])
        if old and all(old.get(k)==item[k] for k in ('date','open','high','low','close','volume','board','currency','adjustment','unit','venue')):continue
        out.append(item)
    return out
