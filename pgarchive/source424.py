"""Bounded source adapters. Raw documents remain untrusted until operator review.
All timestamps of availability are assigned by the DB on commit, never inferred
from trade date or CBR effective date."""
import base64,binascii,json,re,csv,io,hashlib,xml.etree.ElementTree as ET
from decimal import Decimal,InvalidOperation,localcontext
from datetime import datetime,timedelta,timezone
from model import need,day,digest
from validation421 import code,stamp,session
from validation422 import currency
from reference418 import isin_check
MAX=8*1024*1024
def number(x,positive=False):
    need(type(x) in (str,int,Decimal),'decimal required')
    s=str(x);need(re.fullmatch(r'(?:0|[1-9]\d{0,17})(?:\.\d{1,12})?',s),'decimal range/format')
    n=Decimal(s);need(n>0 if positive else n>=0,'decimal sign');return n
def fmt(x):return format(x,'f')
def unique(d):
    out={}
    for k,v in d:
        need(k not in out,'duplicate JSON key');out[k]=v
    return out
def parse(provider,raw,ctx):
    need(isinstance(raw,bytes) and 0<len(raw)<=MAX and isinstance(ctx,dict),'raw size/context')
    if provider=='moex-history':
        need(set(ctx)=={'market','board','ticker','isin','currency'} and ctx['market']=='shares' and all(code(ctx[k]) for k in ('board','ticker')) and isin_check(ctx['isin']) and currency(ctx['currency']),'reviewed MOEX identity required')
        q=json.loads(raw,parse_float=Decimal,object_pairs_hook=unique,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite')))
        block=q['history'];cols=block['columns'];data=block['data'];required=['BOARDID','SECID','TRADEDATE','OPEN','HIGH','LOW','CLOSE','VOLUME']
        need(isinstance(cols,list) and len(set(cols))==len(cols) and set(required)<=set(cols) and isinstance(data,list) and 0<len(data)<=10000,'ISS history schema')
        out=[];seen=set()
        for a in data:
            need(isinstance(a,list) and len(a)==len(cols),'ISS row width');r=dict(zip(cols,a));d=day(r['TRADEDATE']);need(d not in seen and r['BOARDID']==ctx['board'] and r['SECID']==ctx['ticker'],'ISS identity or duplicate date');seen.add(d)
            vals={k.lower():number(r[k],k!='VOLUME') for k in required[3:]}
            need(vals['low']<=min(vals['open'],vals['close'])<=max(vals['open'],vals['close'])<=vals['high'],'invalid OHLC')
            out.append({**ctx,'date':d,'adjustment':'raw',**{k:fmt(v) for k,v in vals.items()}})
        return sorted(out,key=lambda a:a['date'])
    if provider=='cbr-daily':
        need(ctx=={},'CBR context must be empty')
        # CBR XML uses a legacy encoding; reject DTD/entities including encoded
        # variants by allowing only UTF-8 or Windows-1251 before XML parsing.
        try:s=raw.decode('utf-8-sig')
        except UnicodeDecodeError:s=raw.decode('cp1251')
        need('\x00' not in s and not re.search(r'<!\s*(?:DOCTYPE|ENTITY)',s,re.I),'unsafe XML')
        s=re.sub(r'^\s*<\?xml[^?]*\?>','',s,count=1);root=ET.fromstring(s)
        need(root.tag=='ValCurs' and len(root)<=300,'CBR XML root')
        date=datetime.strptime(root.attrib['Date'],'%d.%m.%Y').date().isoformat();out=[];seen=set()
        for r in root:
            need(r.tag=='Valute','CBR row')
            def field(k):
                a=r.findall(k);need(len(a)==1 and a[0].text is not None,'CBR field '+k);return a[0].text.strip()
            cc=field('CharCode');need(currency(cc) and cc!='RUB' and cc not in seen,'CBR currency');seen.add(cc)
            n=number(field('Nominal'),True);v=number(field('Value').replace(',','.'),True)
            need(n==n.to_integral_value(),'CBR nominal')
            with localcontext() as c:c.prec=48;rate=(v/n).quantize(Decimal('0.00000001'))
            need(rate>0,'FX precision underflow')
            out.append(dict(date=date,currency=cc,base='RUB',nominal=fmt(n),value=fmt(v),rate=fmt(rate),kind='official-reference-not-execution'))
        need(out,'empty CBR file');return sorted(out,key=lambda a:a['currency'])
    if provider=='reviewed-calendar':
        need(set(ctx)=={'market','board','zone','source','evidenceId'} and code(ctx['market']) and code(ctx['board']),'calendar scope')
        data=json.loads(raw,object_pairs_hook=unique);need(isinstance(data,list) and 0<len(data)<=3660,'calendar limit')
        out=[];seen=set()
        for r in data:
            need(isinstance(r,dict) and set(r) <= {'date','status','intervals','settlementDate'},'calendar fields')
            a=session({**r,**ctx});need(a['date'] not in seen,'duplicate calendar date');seen.add(a['date']);out.append(a)
        intervals=sorted((stamp(i['open']),stamp(i['close'])) for r in out for i in r['intervals'])
        need(all(a[1]<=b[0] for a,b in zip(intervals,intervals[1:])),'cross-day overlap')
        return sorted(out,key=lambda a:a['date'])
    raise ValueError('unsupported provider')
def packet(x):
    need(set(x)=={'provider','base64','context','reviewEvidenceId'},'exact packet fields')
    need(isinstance(x['base64'],str) and len(x['base64'])<=MAX*4//3+8,'base64 limit')
    raw=base64.b64decode(x['base64'],validate=True);h=hashlib.sha256(raw).hexdigest()
    from review420 import sha
    need(sha(x['reviewEvidenceId']),'review evidence required')
    if x['provider']=='reviewed-calendar':need(x['context']['evidenceId']==x['reviewEvidenceId'],'calendar evidence mismatch')
    rows=parse(x['provider'],raw,x['context'])
    q={'provider':x['provider'],'rawHash':h,'context':x['context'],'reviewEvidenceId':x['reviewEvidenceId'],'rows':rows}
    return raw,digest(q),q
