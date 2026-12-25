"""Gross investor wealth index with action-date entitlement, payment-date reinvestment.
Explicit daily trading observations only. No inferred event/session ordering or currency FX.
"""
from decimal import Decimal,localcontext
from model import need,day
def index(rows,actions):
    need(len(rows)>=2,'cash-flow index requires >=2 candles')
    calendar={r['date'] for r in rows};start,end=rows[0]['date'],rows[-1]['date']
    events={}
    for a in actions:
        x=a['action'];d=x['effectiveDate']
        if x['status']!='confirmed' or not start<d<=end:continue
        need(d in calendar,'explicit event trading close required')
        need(d not in events,'ambiguous same-day actions require expert order; not implemented')
        need(x['actionType'] in ('split','reverse_split','dividend'),'unsupported event in cash-flow index')
        if x['actionType']=='dividend':
            need(x['currency']==rows[0]['currency'],'cash-flow currency mismatch')
            pay=day(x.get('paymentDate'));need(pay>=d,'payment precedes entitlement')
            need(pay>end or pay in calendar,'explicit payment-date close required')
        events[d]=x
    with localcontext() as ctx:
        ctx.prec=40
        shares=Decimal(1);pending={};out=[];initial=Decimal(str(rows[0]['close']));need(initial>0,'invalid initial close')
        for r in rows:
            d=r['date'];close=Decimal(str(r['close']));need(close.is_finite() and close>0,'invalid close')
            x=events.get(d)
            if x:
                t=x['actionType']
                if t in ('split','reverse_split'):
                    shares*=Decimal(x['ratioTo'])/Decimal(x['ratioFrom'])
                else:
                    pay=x['paymentDate'];pending[pay]=pending.get(pay,Decimal(0))+shares*Decimal(x['amount'])
            # Payment at observed close. Reinvest gross, fractional shares, no tax or fees.
            cash=pending.pop(d,Decimal(0));shares+=cash/close
            receivable=sum(pending.values(),Decimal(0));wealth=shares*close+receivable
            need(wealth.is_finite() and wealth>0 and wealth<Decimal('1e100'),'wealth overflow')
            out.append(dict(date=d,index=format(wealth/initial*100,'f'),shares=format(shares,'f'),receivable=format(receivable,'f'),reinvested=format(cash,'f')))
    return {'algorithm':'420-gross-receivable-payment-close-v1','currency':rows[0]['currency'],'rows':out,'assumptions':'gross fractional shares; cash received and reinvested at explicit payment-date close; no tax, fees or FX; receivables at nominal value'}
