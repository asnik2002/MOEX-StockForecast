"""Point-in-time conversion of a supplied clean quote in percent of nominal. No posting or inferred data."""
from datetime import timedelta
from model import need,day
from reference418 import isin_check
from validation421 import stamp
from validation422 import currency,decimal
from replay423 import dec,fmt,S,mul
from review420 import sha

KEYS={'instrument','tradeDate','zone','side','quotePercent','quantity','accruedInterest','fee','terms'}
TERM={'isin','currency','effectiveDate','nominal','evidenceId'}
MAX=9007199254740991

def shape(x,keys,label):
    need(isinstance(x,dict) and set(x)==keys,label)

def publication(n):
    return type(n) is int and 0<=n<=MAX

def reviewed_document(t):
    shape(t,TERM,'exact nominal term fields required')
    need(isin_check(t['isin']) and currency(t['currency']) and sha(t['evidenceId']),'invalid nominal identity/evidence')
    day(t['effectiveDate']);decimal(t['nominal'],True)
    return {'schema':'moex435.reviewed-nominal-v1','isin':t['isin'],'currency':t['currency'],
       'effectiveDate':t['effectiveDate'],'nominal':fmt(dec(t['nominal']))}

def prepare(x, binding='supplied-document-reference'):
    shape(x,KEYS|{'origin'},'exact clean-percent quote fields required')
    i=x['instrument'];shape(i,{'isin','currency'},'invalid instrument fields')
    need(isin_check(i['isin']) and currency(i['currency']),'invalid instrument')
    o=x['origin'];shape(o,{'cutoff','publication'},'invalid origin fields')
    cut=stamp(o['cutoff']);need(publication(o['publication']),'invalid origin publication')
    d=day(x['tradeDate']);z=x['zone'];need(z in ('UTC','Europe/Moscow') and d<=(cut+timedelta(hours=3 if z=='Europe/Moscow' else 0)).date().isoformat(),'trade date is after knowledge cutoff or unsupported zone')
    side=x['side'];need(side in ('BUY','SELL'),'invalid side')
    percent,q,aci,fee=(dec(x[k]) for k in ('quotePercent','quantity','accruedInterest','fee'))
    need(percent>0 and q>0,'quote percentage and quantity must be positive')
    need(isinstance(x['terms'],list) and 1<=len(x['terms'])<=200,'1–200 nominal revisions required')
    by={}
    for t in x['terms']:
        shape(t,TERM|{'knownAt','publication'},'exact revision fields required')
        v=reviewed_document({k:t[k] for k in TERM});known=stamp(t['knownAt'])
        need(t['isin']==i['isin'] and t['currency']==i['currency'],'nominal instrument/currency mismatch')
        n=t['publication'];need(publication(n),'invalid revision publication')
        if t['effectiveDate']>d or known>cut or n>o['publication']:continue
        normalized={**v,'evidenceId':t['evidenceId'],'knownAt':known.isoformat(timespec='milliseconds').replace('+00:00','Z'),'publication':n}
        key=(t['effectiveDate'],n)
        need(key not in by or by[key]==normalized,'conflicting nominal revisions at same publication')
        by[key]=normalized
    need(by,'no known nominal applicable on trade date')
    sel=by[max(by)]
    # price = round_half_up(nominal * quotePercent / 100) at the ledger precision.
    den=100*S;price=(dec(sel['nominal'])*percent+den//2)//den
    clean=mul(q,price);dirty=clean+aci
    settlement=dirty+fee if side=='BUY' else dirty-fee
    need(price>0 and clean>0 and settlement>=0,'rounded price/gross is zero or sale commission exceeds gross')
    for v in (price,clean,dirty,settlement):decimal(fmt(v))
    return {'kind':'bondNominal435','scope':'read-only; no financial posting or independently authenticated provider data',
        'binding':binding,'instrument':i,'tradeDate':d,'zone':z,'side':side,'quotePercent':fmt(percent),'nominal':sel['nominal'],
        'selectedTerms':sel,'unitPrice':fmt(price),'quantity':fmt(q),'cleanGross':fmt(clean),'accruedInterest':fmt(aci),
        'fee':fmt(fee),'dirtyGross':fmt(dirty),'settlementAmount':fmt(settlement),
        'tradeFields':{'type':'BOND_'+side,**i,'price':fmt(price),'quantity':fmt(q),'accruedInterest':fmt(aci),'fee':fmt(fee)},'posted':False}
