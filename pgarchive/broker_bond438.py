"""Validate a declared executed bond fill and actual settlement. Only produces a draft."""
from datetime import timedelta
from model import need
from nominal435 import shape
from validation421 import code,stamp
from review420 import sha
from replay423 import dec,fmt
from bonds434 import event434,batch434,BOND_TRADES
from trade_preview437 import preview

FIELDS={'preview','account','expectedHead','brokerDocument'}
TRADE={'id','at','sequence','currency','type','isin','quantity','price','accruedInterest','fee','sessionDate','settlementDate'}
SETTLE={'id','at','sequence','currency','type','tradeId','amount'}

def verified_document(account,doc):
    need(code(account),'invalid ledger account')
    shape(doc,{'evidenceId','trade','settlement'},'exact broker document fields required')
    eid=doc['evidenceId'];need(sha(eid),'invalid broker evidence id')
    t=doc['trade'];s=doc['settlement'];shape(t,TRADE,'exact broker trade fields required');shape(s,SETTLE,'exact broker settlement fields required')
    need(t['type'] in BOND_TRADES and s['type']=='SETTLE','bond execution and settlement required')
    trade=event434({**t,'evidenceId':eid});settlement=event434({**s,'evidenceId':eid})
    for obj,keys in ((trade,('quantity','price','fee','accruedInterest')),(settlement,('amount',))):
        for k in keys:obj[k]=fmt(dec(obj[k]))
        obj.pop('evidenceId')
    need(settlement['tradeId']==trade['id'] and settlement['id']!=trade['id']
        and settlement['currency']==trade['currency'],'settlement identity or currency mismatch')
    need((stamp(trade['at']),trade['sequence'])<(stamp(settlement['at']),settlement['sequence']),'settlement must follow execution')
    return {'schema':'moex438.reviewed-bond-fill-v1','account':account,'trade':trade,'settlement':settlement}

def prepare(x,*,review=None,cutoff=None):
    shape(x,FIELDS,'exact broker bond draft fields required')
    account=x['account'];head=x['expectedHead'];need(head is None or sha(head),'invalid expected ledger head')
    v=verified_document(account,x['brokerDocument'])
    q=review if review is not None else preview(x['preview'])
    need(q['status']=='agrees-with-reported-accrued' and q['draftTradeFields'] is not None,'broker accrued interest must be supplied and agree with calculation')
    t=v['trade'];s=v['settlement'];z=x['preview']['zone'];cut=stamp(cutoff if cutoff is not None else x['preview']['origin']['cutoff'])
    need(stamp(s['at'])<=cut,'broker settlement is after knowledge cutoff')
    civil=(stamp(s['at'])+timedelta(hours=3 if z=='Europe/Moscow' else 0)).date().isoformat()
    need(t['sessionDate']==q['tradeDate'] and t['settlementDate']==q['accrualDate'] and t['settlementDate']==civil,'broker trade or settlement date differs from preview')
    need(all(t[k]==y for k,y in q['draftTradeFields'].items()),'broker trade economics differ from preview')
    need(s['amount']==q['pricing']['settlementAmount'],'broker settlement amount differs from preview')
    eid=x['brokerDocument']['evidenceId'];batch={'account':account,'expectedHead':head,'events':[{**t,'evidenceId':eid},{**s,'evidenceId':eid}]}
    batch434(batch)
    return {'kind':'brokerBondDraft438','status':'draft-matches-input','binding':'structural-input-only','posted':False,'brokerEvidenceId':eid,
       'unitPrice':t['price'],'accruedInterest':t['accruedInterest'],'fee':t['fee'],'settlementAmount':s['amount'],
       'currency':t['currency'],'batch':batch}
