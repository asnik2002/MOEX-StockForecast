"""Preview a supplied linear coupon schedule, not an official day-count or an order."""
from datetime import date,timedelta
from model import need,day
from reference418 import isin_check
from validation421 import code,stamp
from validation422 import currency,decimal
from replay423 import dec,fmt,mul
from nominal435 import shape,publication
from review420 import sha
METHOD='LINEAR_ACTUAL_DAYS'
KEYS={'instrument','valuationDate','zone','method','quantity','brokerAccruedInterest','periods'}
PERIOD={'isin','currency','periodId','accrualStart','accrualEnd','paymentDate','couponPerBond','method','evidenceId'}

def span(start,end):return (date.fromisoformat(end)-date.fromisoformat(start)).days

def review_period(t):
    shape(t,PERIOD,'exact coupon-period fields required')
    need(isin_check(t['isin']) and currency(t['currency']) and code(t['periodId']) and sha(t['evidenceId']),'invalid coupon period identity')
    a,b,p=(day(t[k]) for k in ('accrualStart','accrualEnd','paymentDate'))
    need(1<=span(a,b)<=3660 and b<=p,'invalid coupon period or payment date')
    need(t['method']==METHOD,'unsupported coupon accrual method')
    return {'schema':'moex436.reviewed-coupon-period-v1',**{k:t[k] for k in ('isin','currency','periodId','method')},
      'accrualStart':a,'accrualEnd':b,'paymentDate':p,'couponPerBond':fmt(dec(t['couponPerBond']))}

def prepare(x,binding='supplied-document-reference'):
    shape(x,KEYS|{'origin'},'exact coupon-accrual preview fields required')
    o=x['origin'];shape(o,{'cutoff','publication'},'invalid origin fields')
    cut=stamp(o['cutoff']);need(publication(o['publication']),'invalid origin publication')
    d=day(x['valuationDate']);z=x['zone'];need(z in ('UTC','Europe/Moscow') and d<=(cut+timedelta(hours=3 if z=='Europe/Moscow' else 0)).date().isoformat(),'valuation date is after knowledge cutoff or unsupported zone')
    i=x['instrument'];shape(i,{'isin','currency'},'invalid instrument fields')
    need(isin_check(i['isin']) and currency(i['currency']),'invalid instrument')
    q=dec(x['quantity']);need(q>0,'positive quantity required')
    need(x['method']==METHOD,'unsupported coupon accrual method')
    raw=x['brokerAccruedInterest'];broker=None if raw is None else dec(raw)
    pp=x['periods'];need(isinstance(pp,list) and 1<=len(pp)<=200,'1–200 coupon revisions required')
    all_visible={};by_id={}
    for t in pp:
        shape(t,PERIOD|{'knownAt','publication'},'exact coupon revision fields required')
        v=review_period({k:t[k] for k in PERIOD});when=stamp(t['knownAt']);pub=t['publication'];need(publication(pub),'invalid revision publication')
        need(i['isin']==v['isin'] and i['currency']==v['currency'],'coupon instrument/currency mismatch')
        if when>cut or pub>o['publication']:continue
        key=(v['periodId'],pub);w={**v,'evidenceId':t['evidenceId'],'knownAt':when.isoformat(timespec='milliseconds').replace('+00:00','Z'),'publication':pub}
        need(key not in all_visible or all_visible[key]==w,'conflicting coupon revisions at same publication')
        all_visible[key]=w
        old=by_id.get(v['periodId'])
        if not old or old['publication']<pub:by_id[v['periodId']]=w
    periods=sorted(by_id.values(),key=lambda x:(x['accrualStart'],x['periodId']))
    need(all(a['accrualEnd']<=b['accrualStart'] for a,b in zip(periods,periods[1:])),'overlapping visible coupon periods')
    sel=next((v for v in periods if v['accrualStart']<=d<v['accrualEnd']),None)
    need(sel,'no known coupon period covers valuation date')
    days=span(sel['accrualStart'],sel['accrualEnd']);elapsed=span(sel['accrualStart'],d)
    per=(dec(sel['couponPerBond'])*elapsed+days//2)//days
    total=mul(per,q);decimal(fmt(total))
    return {'kind':'couponAccrual436','instrument':i,'valuationDate':d,'zone':z,'method':METHOD,'binding':binding,
      'period':sel,'elapsedDays':elapsed,'periodDays':days,'quantity':fmt(q),'accruedPerBond':fmt(per),'accruedInterest':fmt(total),
      'brokerComparison':None if broker is None else {'reported':fmt(broker),'difference':fmt(total-broker),'matches':total==broker},
      'tradeInput':{'accruedInterest':fmt(total)},'posted':False}
