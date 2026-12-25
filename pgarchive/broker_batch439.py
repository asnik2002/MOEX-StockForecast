"""Bounded, all-or-nothing draft preparation; never posts."""
from bonds434 import batch434
from broker_bond438 import prepare
from model import need
from nominal435 import shape
from review420 import sha
from validation421 import code

LIMIT=30

def prepare_batch(x,*,prepare_one=prepare,check=None):
    shape(x,{'account','expectedHead','items'},'exact broker batch fields required')
    account,head,items=x['account'],x['expectedHead'],x['items']
    need(code(account) and (head is None or sha(head)),'invalid ledger account or head')
    need(isinstance(items,list) and 1<=len(items)<=LIMIT,'broker batch must contain 1–30 documents')
    if check is not None:
        origins=[i['preview'].get('originId') if isinstance(i,dict) and isinstance(i.get('preview'),dict) else None for i in items]
        need(all(type(o) is int and o>0 and o==origins[0] for o in origins),'one shared captured originId is required')
    out={'kind':'brokerBondBatch439','status':'blocked','binding':'structural-input-only' if check is None else 'exact-local-reviewed-documents',
         'posted':False,'rows':[],'batch':None,'ledgerPreview':None,'batchError':None}
    seen_id={};seen_order={};events=[]
    def result(row,status,reason=None):
        row['status']=status;row['reason']=reason
    for index,item in enumerate(items,1):
        row={'row':index,'tradeId':None,'currency':None,'settlementAmount':None,'status':'matched','reason':None}
        out['rows'].append(row)
        try:
            shape(item,{'preview','brokerDocument'},'exact row fields required')
            need(isinstance(item['preview'],dict),'invalid row preview')
            one=prepare_one({**item,'account':account,'expectedHead':head})
        except (ValueError,KeyError,TypeError):
            # Do not expose evidence, input values or exception strings from converters.
            result(row,'rejected','document-or-preview-mismatch')
            continue
        ev=one['batch']['events']
        row.update(tradeId=ev[0]['id'],currency=one['currency'],settlementAmount=one['settlementAmount'])
        for e in ev:
            for seen,key,reason in ((seen_id,e['id'],'duplicate-event-id'),(seen_order,(e['at'],e['sequence']),'duplicate-event-order')):
                previous=seen.setdefault(key,row)
                if previous is not row:
                    result(previous,'conflict',previous['reason'] if previous['status']=='conflict' else reason)
                    result(row,'conflict',row['reason'] if row['status']=='conflict' else reason)
        events.extend(ev)
    if any(r['status']!='matched' for r in out['rows']):return out
    _,_,events,_=batch434({'account':account,'expectedHead':head,'events':events})
    batch={'account':account,'expectedHead':head,'events':events}
    if check is not None:
        try:
            ledger=check(batch)
        except ValueError as exc:
            error=str(exc)
            out['batchError']='stale-ledger-head' if 'stale ledger head' in error else 'ledger-replay-rejected'
            return out
        if ledger.get('idempotent') or ledger.get('preview') is not True:
            out['batchError']='already-recorded' if ledger.get('idempotent') else 'ledger-replay-rejected'
            return out
        out.update(status='batch-passed-ledger-preview',ledgerPreview=ledger)
    else:out['status']='batch-matches-input'
    out['batch']=batch
    return out
