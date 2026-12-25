"""Read-only versioned inputs for existing engines. Frozen vintages, never future backfill."""
from collections import defaultdict
from model import need,digest
from calendar_compare442 import timestamp
from model_gate452 import request,evaluate
from adjust419 import adjusted

PROVIDERS=('moex','alor','finam','tbank','custom','file')
def criteria(x):
    need(isinstance(x,dict) and set(x)=={'base','purpose','adjustment','allowedProviders'},'exact guarded input fields')
    m=request(x['base']);p=x['purpose'];a=x['adjustment'];allowed=x['allowedProviders']
    need(p in ('forecast','backtest','optimizer') and a in ('raw','split'),'invalid guarded purpose or adjustment')
    need(a=='raw' or p=='forecast','adjusted prices only for single-cut reference forecast')
    need(x['base']['policy']['mode']==('forecast' if a=='split' else 'backtest'),'strict vintage policy mismatch')
    need(isinstance(allowed,list) and 1<=len(allowed)<=6 and all(v in PROVIDERS for v in allowed) and len(set(allowed))==len(allowed),'invalid source policy')
    need(m['provider'] in allowed,'selected source is not permitted by policy')
    return m

def choose_vintages(q,origin,revisions,calendar,freeze=True):
    """Choose latest eligible by retrieval timestamp then batch ID, at fixed next-open deadline.
    Same vintage is subsequently frozen for all decisions; later eligible corrections are not replayed."""
    outer=timestamp(origin['cutoff']);bydate=defaultdict(list)
    for r in revisions:bydate[r['date']].append(r)
    trading=sorted((c for c in calendar if c['status']=='trading' and c['intervals']),key=lambda c:c['date'])
    sessions={c['date']:c for c in trading};deadlines={};nextopens={}
    for i,c in enumerate(trading):
        future=trading[i+1] if i+1<len(trading) else None
        nextopens[c['date']]=min(timestamp(v['open']) for v in future['intervals']) if future else None
        deadlines[c['date']]=min(outer,nextopens[c['date']]) if freeze and future else outer
    chosen=[];audit=[]
    for d,versions in sorted(bydate.items()):
        if not q['from']<=d<=q['to']:continue
        cal=sessions.get(d);close=max(timestamp(v['close']) for v in cal['intervals']) if cal else None
        limit=deadlines.get(d,outer)
        eligible=[]
        for r in versions:
            known=timestamp(r['knownAt']);got=timestamp(r['retrievedAt'])
            if r['publication']>origin['publication'] or known>outer or got>outer:continue
            # For known sessions never use a provisional candle collected before close.
            if close and (got<close or known<close):continue
            # Strict before next open, inclusive outer snapshot cutoff only.
            if freeze and nextopens.get(d) is not None and nextopens[d]<=outer and (known>=limit or got>=limit):continue
            eligible.append(r)
        if eligible:
            pick=max(eligible,key=lambda r:(timestamp(r['retrievedAt']),r['batchId']))
            chosen.append(pick)
        else:pick=None
        audit.append({'date':d,'deadline':limit.isoformat(),'candidates':len(versions),'eligible':len(eligible),
                      'nextOpen':nextopens[d].isoformat() if nextopens.get(d) else None,'selectedBatchId':pick['batchId'] if pick else None,'selectedRowSha256':pick['rowSha256'] if pick else None})
    return chosen,audit

def packet(x,origin,revisions,calendar,links,actions):
    m=criteria(x);q=x['base'];split=x['adjustment']=='split'
    selected,vintages=choose_vintages(q,origin,revisions,calendar,freeze=not split)
    report=evaluate(q,origin,selected,calendar,links,actions)
    issues=list(report['issues']);derived=None
    # Raw gate normally blocks jumps/corporate actions. Split path clears only these codes
    # after validating all relevant visible actions and rechecking adjusted jumps.
    if split:
        blockers=[i for i in issues if i['code'] not in ('unexplained-price-jump','corporate-action-review-required') and not (i['code']=='insufficient-bars' and len(selected)>=q['policy']['minBars'])]
        if not blockers:
            try:
                relevant=[a for a in actions if q['from']<=a['action']['effectiveDate']<=q['to']
                    and a['publication']<=origin['publication'] and timestamp(a['knownAt'])<=timestamp(origin['cutoff'])
                    and a['action']['status']!='cancelled']
                if relevant:
                    need(all(a['action']['actionType'] in ('split','reverse_split') and a['action']['status']=='confirmed'
                             and q['from']<a['action']['effectiveDate']<=q['to'] for a in relevant),'unsupported, unconfirmed, or boundary corporate action')
                    need(len({a['action']['effectiveDate'] for a in relevant})==len(relevant),'ambiguous split sources')
                v=adjusted([{**r,'isin':q['isin'],'seriesKey':q['key']} for r in selected],actions,q['isin'],origin['cutoff'],origin['publication'],'split')
                need(len(v['adjusted'])==len(selected) and len(v['manifest']['actions'])==len(relevant),'incomplete split coverage')
                adjusted_rows=[{**r,**{k:float(r[k]) for k in ('open','high','low','close','volume')}} for r in v['adjusted']]
                need(all(abs(b['close']/a['close']-1)*100<=q['policy']['maxJumpPct'] for a,b in zip(adjusted_rows,adjusted_rows[1:])),'adjusted series still contains unexplained jump')
                derived={'manifest':v['manifest'],'variant':v['variant'],'raw':v['raw'],'rows':adjusted_rows};issues=[]
            except (ValueError,KeyError,TypeError,OverflowError,ArithmeticError) as e:
                issues=blockers+[{'date':None,'code':'split-adjustment-not-admissible','reason':str(e)[:180]}]
    # Missing rows with revisions are specifically diagnosed (no auto substitution).
    for v in vintages:
        if v['selectedBatchId'] is None:issues.append({'date':v['date'],'code':'no-eligible-final-revision'})
        if not split and not v['nextOpen'] and v['date']<timestamp(origin['cutoff']).date().isoformat():issues.append({'date':v['date'],'code':'missing-next-session-deadline'})
    # Gate 452 normal raw readiness, or explicitly reviewed split path only.
    state='READY_GUARDED' if not issues else 'BLOCKED'
    modelrows=(derived['rows'] if derived else selected) if state=='READY_GUARDED' else []
    doc={'kind':'moex-guarded-input453','schema':1,'algorithm':'frozen-vintage-453-v1','request':x,'origin':origin,
         'source':m,'state':state,'issues':issues,'rawReport':report,'vintages':vintages,'rows':modelrows,
         'derived':derived,'revisionSetSha256':digest(revisions),'engineProfile':'split-reference-drift' if split else 'legacy-js-frozen-vintage',
         'note':'Frozen rows at next-open deadline, no late backfill. Split-adjusted data is for single-cut forecast only; no adjusted execution or historical metrics.'}
    return {'packet':doc,'packetSha256':digest(doc)}
