"""One read-only calculation from an explicit nominal and coupon schedule. No order or journal posting."""
from model import need,day
from nominal435 import prepare as nominal,shape,publication
from coupon436 import prepare as coupon

KEYS={'instrument','tradeDate','accrualDate','zone','side','quotePercent','quantity','fee','method','brokerAccruedInterest','terms','periods'}
def preview(x,*,nominal_fn=nominal,coupon_fn=coupon,sql=False):
    ref='originId' if sql else 'origin'
    shape(x,KEYS|{ref},'exact unified bond preview fields required')
    need(day(x['tradeDate'])<=day(x['accrualDate']),'accrual date precedes trade date')
    if sql:need(publication(x[ref]) and x[ref]>0,'captured origin required')
    common={k:x[k] for k in ('instrument','zone','quantity',ref)}
    accrual=coupon_fn({**common,'valuationDate':x['accrualDate'],'method':x['method'],
       'brokerAccruedInterest':x['brokerAccruedInterest'],'periods':x['periods']})
    price=nominal_fn({**common,**{k:x[k] for k in ('tradeDate','side','quotePercent','fee','terms')},
       'accruedInterest':accrual['accruedInterest']})
    need(price['instrument']==accrual['instrument']==x['instrument'] and price['quantity']==accrual['quantity']
         and price['accruedInterest']==accrual['accruedInterest'] and price['binding']==accrual['binding'],'inconsistent preview components')
    broker=accrual['brokerComparison']
    status='no-broker-comparison' if broker is None else ('agrees-with-reported-accrued' if broker['matches'] else 'review-broker-difference')
    return {'kind':'bondTradePreview437','instrument':x['instrument'],'originRef':{ref:x[ref]},'tradeDate':x['tradeDate'],'accrualDate':x['accrualDate'],
        'side':x['side'],'binding':price['binding'],'status':status,'posted':False,
        'pricing':{k:v for k,v in price.items() if k!='tradeFields'},
        'accrual':{k:v for k,v in accrual.items() if k!='tradeInput'},
        'draftTradeFields':None if status=='review-broker-difference' else price['tradeFields']}
