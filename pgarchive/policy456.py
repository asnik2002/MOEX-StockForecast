"""Reviewed, immutable policy and fixed FX scenario references; no provider authentication."""
import re
from decimal import Decimal
from model import need,keymeta,digest,day,num
from reference418 import isin_check
from guard453 import PROVIDERS
from calendar_compare442 import timestamp

CCY={'RUB','USD','EUR','CNY','HKD','GBP','CHF','JPY','KZT','TRY','AED'}
def policy(k,p):
    m=keymeta(k)
    need(isinstance(p,dict) and set(p)=={'enabled','isin','allowedProviders','minBars','maxJumpPct','horizon','trainBars','lotSize','lotValidFrom','lotValidTo','currency','accountCurrency','fx','reviewRef'},'exact policy fields')
    need(type(p['enabled']) is bool and isin_check(p['isin']),'enabled / ISIN')
    a=p['allowedProviders'];need(isinstance(a,list) and 1<=len(a)<=6 and all(isinstance(v,str) and v in PROVIDERS for v in a) and len(set(a))==len(a) and m['provider'] in a,'source policy')
    for f,lo,hi in [('minBars',80,1096),('horizon',1,20),('lotSize',1,10**6)]:
        need(type(p[f]) is int and lo<=p[f]<=hi,'invalid '+f)
    need(num(p['maxJumpPct']) and 1<=p['maxJumpPct']<=100,'jump threshold')
    t=p['trainBars'];need(isinstance(t,list) and 1<=len(t)<=3 and all(type(x) is int and 40<=x<=250 for x in t) and t==sorted(set(t)),'ordered unique train lengths')
    need(day(p['lotValidFrom'])<=day(p['lotValidTo']),'lot validity')
    need(p['currency'] in CCY and p['accountCurrency'] in CCY and isinstance(p['reviewRef'],str) and 1<=len(p['reviewRef'])<=250 and not any(ord(c)<32 for c in p['reviewRef']),'currency / review reference')
    f=p['fx']
    if p['currency']==p['accountCurrency']:need(f is None,'FX must be null for same currency')
    else:
        need(isinstance(f,dict) and set(f)=={'rate','observedAt','validUntil','sourceRef'},'explicit reviewed FX')
        need(isinstance(f['rate'],str) and re.fullmatch(r'\d{1,8}(?:\.\d{1,10})?',f['rate']) and Decimal(f['rate'])>0,'positive decimal FX')
        need(timestamp(f['observedAt'])<=timestamp(f['validUntil']) and isinstance(f['sourceRef'],str) and 1<=len(f['sourceRef'])<=250,'FX validity / reference')
    return p
def envelope(k,n,prev,p):
    need(type(n) is int and n>=1 and (prev is None if n==1 else isinstance(prev,str) and re.fullmatch('[a-f0-9]{64}',prev)),'revision chain')
    return {'kind':'moex-policy456','schema':1,'seriesKey':k,'revision':n,'previousSha256':prev,'policy':policy(k,p)}
def validate_chain(rows):
    previous=None
    for n,r in enumerate(rows,1):
        e=r['document'];need(e==envelope(e['seriesKey'],n,previous,e['policy']) and digest(e)==r['sha256'],'policy integrity/chain')
        previous=r['sha256']
    return previous
def effective(r,request,session,currency=None):
    e=r['document'];p=e['policy'];q=request['base']
    need(p['enabled'] and e['seriesKey']==q['key'] and p['isin']==q['isin'] and request['allowedProviders']==p['allowedProviders'] and q['policy']['minBars']==p['minBars'] and q['policy']['maxJumpPct']==p['maxJumpPct'],'policy/request mismatch or disabled')
    need(p['lotValidFrom']<=day(session)<=p['lotValidTo'],'lot validity expired')
    if currency is not None:need(currency==p['currency'],'currency mismatch')
    return p
