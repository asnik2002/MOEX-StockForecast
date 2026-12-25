"""Explicit, source-attributed reference data. No inference from ticker and no price adjustment."""
import re
from decimal import Decimal
from model import need,day,digest,canonical,keymeta
from extended_model import scrub,series_parts,PROVIDERS,textkey
KINDS={'security','series_link','corporate_action'}
def isin_check(s):
    if not isinstance(s,str) or not re.fullmatch('[A-Z]{2}[A-Z0-9]{9}[0-9]',s):return False
    digits=''.join(str(ord(c)-55) if c.isalpha() else c for c in s)
    return sum(sum(divmod(int(c)*(2 if i%2 else 1),10)) for i,c in enumerate(reversed(digits)))%10==0
def positive(v):
    need(isinstance(v,str) and re.fullmatch(r'(?:0|[1-9][0-9]{0,17})(?:\.[0-9]{1,12})?',v) and Decimal(v)>0,'positive decimal string required')
    return v
def bounded(x,k,n=160):
    v=x.get(k);need(textkey(v,n),'missing/invalid '+k);return v
def reference(kind,x):
    need(kind in KINDS and isinstance(x,dict),'invalid reference kind');scrub(x)
    isin=x.get('isin');need(isin_check(isin),'invalid ISIN checksum')
    source=bounded(x,'source');external=bounded(x,'externalId');evidence=bounded(x,'evidence',2000)
    o=dict(isin=isin,source=source,externalId=external,evidence=evidence)
    if kind=='security':
        o.update(name=bounded(x,'name',300),assetType=bounded(x,'assetType',50))
        k=[kind,isin,source,external]
    elif kind=='series_link':
        ns=x.get('seriesType');s=bounded(x,'seriesKey',1200)
        need(ns in ('D1','bulk'),'invalid series type')
        (keymeta if ns=='D1' else series_parts)(s)
        vf=day(x.get('validFrom'));vt=day(x['validTo']) if x.get('validTo') is not None else None
        need(vt is None or vf<=vt,'invalid link interval')
        o.update(seriesType=ns,seriesKey=s,validFrom=vf,validTo=vt)
        k=[kind,ns,s,source,external] # revisions preserve same identity
    else:
        typ=x.get('actionType');need(typ in ('dividend','split','reverse_split','merger','spin_off','rights','redemption','coupon','other'),'invalid action')
        status=x.get('status');need(status in ('announced','confirmed','cancelled'),'invalid status')
        o.update(actionType=typ,status=status,effectiveDate=day(x.get('effectiveDate')))
        for f in ('recordDate','paymentDate','announcementDate'):
            if x.get(f) is not None:o[f]=day(x[f])
        if typ in ('dividend','coupon','redemption') and status!='cancelled':
            o['amount']=positive(x.get('amount'));cur=x.get('currency');need(isinstance(cur,str) and re.fullmatch('[A-Z]{3}',cur) and cur not in ('XXX','XTS','UNK','ZZZ'),'invalid currency');o['currency']=cur
        if typ in ('split','reverse_split') and status!='cancelled':
            o['ratioFrom']=positive(x.get('ratioFrom'));o['ratioTo']=positive(x.get('ratioTo'))
            need((Decimal(o['ratioTo'])>Decimal(o['ratioFrom'])) if typ=='split' else (Decimal(o['ratioTo'])<Decimal(o['ratioFrom'])),'split direction mismatch')
        if x.get('successorISIN') is not None:
            need(isin_check(x['successorISIN']),'invalid successor ISIN');o['successorISIN']=x['successorISIN']
        k=[kind,isin,source,external]
    raw=canonical(o);return dict(kind=kind,key=digest(k),isin=isin,payload=o,raw=raw,sha256=digest(o))
