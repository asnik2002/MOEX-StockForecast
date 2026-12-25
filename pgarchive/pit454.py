"""Decision-time vintages, no future revisions, no frozen per-candle deadline."""
from model import need,digest
from model_gate452 import request,evaluate
from guard453 import choose_vintages,PROVIDERS
from calendar_compare442 import timestamp
from adjust419 import adjusted

def criteria(x):
    need(isinstance(x,dict) and set(x)=={'base','adjustment','allowedProviders'},'exact PIT fields')
    m=request(x['base'])
    need(x['base']['policy']['mode']=='forecast','PIT origin requires forecast policy')
    need(x['adjustment'] in ('raw','split','total-return'),'unknown adjustment')
    a=x['allowedProviders']
    need(isinstance(a,list) and 1<=len(a)<=6 and all(v in PROVIDERS for v in a) and len(a)==len(set(a)) and m['provider'] in a,'source not allowed')
    return m

def packet(x,origin,revisions,calendar,links,actions):
    m=criteria(x);q=x['base'];cut=timestamp(origin['cutoff']);pub=origin['publication']
    # Repository supplies latest-visible calendar, links and corporate actions AS OF this origin.
    visible=[r for r in revisions if r['publication']<=pub and timestamp(r['knownAt'])<=cut and timestamp(r['retrievedAt'])<=cut]
    selected,audit=choose_vintages(q,origin,visible,calendar,freeze=False)
    report=evaluate(q,origin,selected,calendar,links,actions)
    issues=list(report['issues']);derived=None
    for v in audit:
        if v['selectedBatchId'] is None:issues.append({'date':v['date'],'code':'no-eligible-final-revision'})
    if x['adjustment']!='raw':
        relevant=[a for a in actions if q['from']<=a['action']['effectiveDate']<=q['to'] and a['publication']<=pub and timestamp(a['knownAt'])<=cut and a['action']['status']!='cancelled']
        blockers=[i for i in issues if i['code'] not in ('unexplained-price-jump','corporate-action-review-required') and not(i['code']=='insufficient-bars' and len(selected)>=q['policy']['minBars'])]
        if not blockers:
            try:
                allowed=('split','reverse_split','dividend') if x['adjustment']=='total-return' else ('split','reverse_split')
                need(all(a['action']['actionType'] in allowed and a['action']['status']=='confirmed' and q['from']<a['action']['effectiveDate']<=q['to'] for a in relevant),'unsupported/unconfirmed/boundary corporate action')
                need(len({a['action']['effectiveDate'] for a in relevant})==len(relevant),'ambiguous same-day actions')
                v=adjusted([{**r,'isin':q['isin'],'seriesKey':q['key']} for r in selected],actions,q['isin'],origin['cutoff'],pub,x['adjustment'])
                need(len(v['adjusted'])==len(selected) and len(v['manifest']['actions'])==len(relevant),'incomplete adjustment or same-day cutoff; capture after UTC day end')
                rr=[{**r,**{k:float(r[k]) for k in ('open','high','low','close','volume')}} for r in v['adjusted']]
                need(all(abs(b['close']/a['close']-1)*100<=q['policy']['maxJumpPct'] for a,b in zip(rr,rr[1:])),'unexplained adjusted price jump')
                derived={'manifest':v['manifest'],'variant':v['variant'],'raw':v['raw'],'rows':rr}
                issues=[]
            except (ValueError,KeyError,TypeError,OverflowError,ArithmeticError) as e:
                issues=blockers+[{'date':None,'code':'adjustment-blocked','reason':str(e)[:180]}]
    doc={'kind':'moex-pit454','schema':1,'algorithm':'decision-vintage-454-v1','request':x,'origin':origin,'source':m,'state':'BLOCKED' if issues else 'READY',
         'issues':issues,'rows':[] if issues else derived['rows'] if derived else selected,'rawReport':report,'vintages':audit,'derived':derived,
         'actionProof':[a for a in actions if a['publication']<=pub and timestamp(a['knownAt'])<=cut and q['from']<=a['action']['effectiveDate']<=q['to']], 'visibleRevisionsSha256':digest(visible),'note':'Latest eligible revision at actual captured origin. Adjusted values are analytical only, not executable prices.'}
    return {'packet':doc,'packetSha256':digest(doc)}
