import re
from model import need,day,canonical,digest
from validation421 import code,stamp
from datetime import datetime,timedelta
from reference418 import isin_check
from review420 import sha
MONEY=re.compile(r'(?:0|[1-9]\d{0,17})(?:\.\d{1,8})?')
def decimal(v,positive=False):
    need(isinstance(v,str) and MONEY.fullmatch(v) and (not positive or any(c in '123456789' for c in v)),'decimal field invalid')
    return v
def currency(v):return isinstance(v,str) and re.fullmatch(r'[A-Z]{3}',v) and v not in ('XXX','XTS','UNK','ZZZ')
FIELDS={
 'DEPOSIT':('amount',),'WITHDRAW':('amount',),'FEE':('amount',),'TAX':('amount',),
 'FX':('amount','toCurrency','toAmount'),
 'BUY':('isin','sessionDate','settlementDate','quantity','price','fee'),
 'SELL':('isin','sessionDate','settlementDate','quantity','price','fee'),
 'SETTLE':('tradeId','amount'),
 'DIVIDEND_ENTITLEMENT':('isin','paymentDate','entitledQuantity','perShare'),
 'DIVIDEND_PAY':('entitlementId','gross','tax'),
 'SPLIT':('isin','actionId','ratioTo','ratioFrom'),
 'REVERSE_SPLIT':('isin','actionId','ratioTo','ratioFrom'),
 'MERGER':('isin','actionId','ratioTo','ratioFrom','successorISIN'),
 'SPIN_OFF':('isin','actionId','ratioTo','ratioFrom','successorISIN','basisFraction'),
 'RIGHTS_GRANT':('isin','actionId','ratioTo','ratioFrom','successorISIN','basisFraction'),
 'RIGHTS_EXERCISE':('isin','actionId','ratioTo','ratioFrom','successorISIN','quantity','subscriptionPrice')
}
BASE={'id','at','sequence','currency','type','evidenceId'}
def event(x, *, fields_map=FIELDS):
    need(isinstance(x,dict) and x.get('type') in fields_map,'unknown ledger event')
    k=x['type'];fields=set(fields_map[k]);need(set(x)==BASE|fields,'exact event fields required (server assigns knownAt/publication)')
    need(code(x['id']) and currency(x['currency']) and sha(x['evidenceId']) and type(x['sequence']) is int and 0<=x['sequence']<=2147483647,'invalid identity')
    at=stamp(x['at']);v=dict(x);v['at']=at.isoformat(timespec='milliseconds')
    for f in fields:
        a=x[f]
        if f in ('isin','successorISIN'):need(isin_check(a),'invalid ISIN')
        elif f in ('sessionDate','settlementDate','paymentDate'):day(a)
        elif f in ('tradeId','entitlementId','actionId'):need(code(a),'invalid linked ID')
        elif f=='toCurrency':need(currency(a) and a!=x['currency'],'invalid FX currency')
        else:decimal(a,f not in ('fee','tax','basisFraction','gross','accruedInterest') and not (k=='SETTLE' and f=='amount'))
    if k in ('BUY','SELL'):need(x['sessionDate']<=x['settlementDate'],'settlement before trade')
    need(len(canonical(v).encode())<=16384,'event payload limit');return v
def batch(x, *, validate=event):
    need(isinstance(x,dict) and set(x)=={'account','expectedHead','events'},'exact batch fields')
    a,h,ee=x['account'],x['expectedHead'],x['events']
    need(code(a) and (h is None or sha(h)) and isinstance(ee,list) and 1<=len(ee)<=1000,'account/head/size')
    v=[validate(e) for e in ee];need(len({e['id'] for e in v})==len(v),'duplicate event IDs')
    need(len({(e['at'],e['sequence']) for e in v})==len(v),'duplicate event order')
    v.sort(key=lambda e:(e['at'],e['sequence']))
    return a,h,v,digest([a,h,v])

# Trading-date attribution for weekend/holiday sessions, bounded to seven preceding civil days.
def session422(x):
    d=day(x['date']);m=x['market'];b=x['board'];z=x['zone'];s=x['status'];e=x['evidenceId'];src=x['source']
    need(code(m) and code(b) and z in ('Europe/Moscow','UTC') and s in ('trading','closed','halted') and sha(e) and code(src),'invalid calendar metadata')
    ii=x['intervals'];need(isinstance(ii,list) and len(ii)<=24,'invalid interval count')
    out=dict(date=d,market=m,board=b,zone=z,status=s,evidenceId=e,source=src,intervals=[])
    if s!='trading':need(not ii and not x.get('settlementDate'),'closed session cannot trade');return out
    st=day(x['settlementDate']);need(st>=d and ii,'settlement or intervals missing');out['settlementDate']=st
    prev=None;offset=timedelta(hours=3 if z=='Europe/Moscow' else 0);base=datetime.fromisoformat(d).date()
    for i in ii:
        a,b=stamp(i['open']),stamp(i['close']);need(a<b and b-a<=timedelta(days=1) and (prev is None or a>=prev),'overlap/invalid session time')
        need((a+offset).date()>=base-timedelta(days=7) and (b+offset-timedelta(microseconds=1)).date()<=base+timedelta(days=1),'session outside date bound')
        out['intervals'].append({'open':a.isoformat(timespec='milliseconds'),'close':b.isoformat(timespec='milliseconds')});prev=b
    return out

def notice(x):
    need(isinstance(x,dict) and set(x)=={'market','date','status','sourceUrl','publishedAt','evidenceId'},'exact notice fields')
    need(code(x['market']) and x['status'] in ('closed','supplementary','standard') and sha(x['evidenceId']) and isinstance(x['sourceUrl'],str) and re.fullmatch(r'https://www\.moex\.com/n[0-9]+',x['sourceUrl']),'invalid notice metadata')
    day(x['date']);return {**x,'publishedAt':stamp(x['publishedAt']).isoformat(timespec='milliseconds')}
