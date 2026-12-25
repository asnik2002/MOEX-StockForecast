"""Strict, read-only single-series model input gate and deterministic reference models."""
import math
from collections import Counter
from datetime import date
from model import need,digest,day,keymeta,num,row
from calendar_compare442 import annotate,timestamp,ZONES
from reference418 import isin_check

def request(x):
    need(isinstance(x,dict) and set(x)=={'key','isin','from','to','originId','calendarZone','policy'},'exact model gate fields required')
    m=keymeta(x['key']);need(isin_check(x['isin']),'valid ISIN required')
    lo,hi=day(x['from']),day(x['to']);need(0<=(date.fromisoformat(hi)-date.fromisoformat(lo)).days<1096,'range 1–1096 days')
    need(type(x['originId']) is int and x['originId']>0,'captured origin required')
    need(x['calendarZone'] in ZONES,'calendar zone required')
    p=x['policy'];need(isinstance(p,dict) and set(p)=={'minBars','maxJumpPct','mode'},'exact model policy fields')
    need(type(p['minBars']) is int and 80<=p['minBars']<=1096,'minBars 80–1096')
    need(num(p['maxJumpPct']) and 1<=p['maxJumpPct']<=100,'jump threshold 1–100 percent')
    need(p['mode'] in ('forecast','backtest'),'model mode')
    return m

def evaluate(q,origin,rows,calendar,links,actions):
    m=request(q);cut=timestamp(origin['cutoff']);pub=origin['publication'];need(origin['id']==q['originId'],'origin mismatch')
    need(type(pub) is int and pub>=0,'invalid publication')
    bydate={};excluded=[];issues=[];accepted=[];warnings=[]
    def issue(d,code):issues.append({'date':d,'code':code})
    cal={r['date']:r for r in calendar};need(len(cal)==len(calendar),'duplicate calendar revision')
    for c in calendar:
        if c['publication']>pub or timestamp(c['knownAt'])>cut:issue(c['date'],'future-calendar-revision')
    # Do not let future calendar evidence classify any date.
    calendar=[c for c in calendar if c['publication']<=pub and timestamp(c['knownAt'])<=cut];cal={r['date']:r for r in calendar}
    for l in links:
        if l['publication']>pub:issue(None,'future-isin-link')
    links=[l for l in links if l['publication']<=pub]
    for item in rows:
        d=item['date']
        if not q['from']<=d<=q['to']:issue(d,'row-outside-window');continue
        if d in bydate:issue(d,'duplicate-date');continue
        bydate[d]=item
    # Calendar classification: no weekday guessing and no forward fill.
    report={'origin':origin,'window':{'from':q['from'],'to':q['to']},'series':{'a':m},
       'rows':[{'date':d,'a':r,'b':None} for d,r in sorted(bydate.items())]}
    coverage=annotate(report,calendar,q['calendarZone'])
    prev=None
    for v in coverage['rows']:
        d=v['date'];r=v['a'];state=v['coverageStatus'];why=[]
        if state in ('calendarUnknown','calendarConflict','future','sessionUnclosed','dataOnNonTrading'):why.append(state)
        elif state=='nonTrading':
            if r:why.append('nontrading-candle')
            else:excluded.append({'date':d,'reasons':['nontrading']});continue
        elif not r:why.append('potential-missing-candle')
        if r:
            try:
                normalized=row(r,m)
                if digest(normalized)!=r['rowSha256']:why.append('row-hash')
                if r['publication']>pub or timestamp(r['knownAt'])>cut or timestamp(r['retrievedAt'])>cut:why.append('future-revision')
                if r['migration']:why.append('migration-provenance-unverified')
                if r['adjustment']!='raw' or r['unit']!='price' or not r['currency'] or r['venue']=='unknown' or r['board']!=m['board']:why.append('unsupported-or-unknown-dimensions')
                if r['volume'] is None:why.append('missing-volume')
                match={l['isin'] for l in links if l['validFrom']<=d<=(l.get('validTo') or '9999-12-31')}
                if match!={q['isin']}:why.append('missing-or-ambiguous-pit-isin')
                if prev:
                    if any(prev[k]!=r[k] for k in ('currency','unit','board','adjustment','venue')):why.append('mixed-dimensions')
                    if abs(r['close']/prev['close']-1)*100>q['policy']['maxJumpPct']:why.append('unexplained-price-jump')
            except (ValueError,TypeError,KeyError,OverflowError,ZeroDivisionError):why.append('invalid-row')
        if why:
            excluded.append({'date':d,'reasons':sorted(set(why))})
            for w in sorted(set(why)):issue(d,w)
        elif r:
            accepted.append(r)
        if r:prev=r
    # Reviewed, visible actions are blockers in this raw-only reference model. No automatic factor or total-return inference.
    relevant=[]
    for a in actions:
        v=a['action'];d=v['effectiveDate']
        if a['publication']<=pub and timestamp(a['knownAt'])<=cut and q['from']<=d<=q['to']:
            relevant.append({'date':d,'type':v['actionType'],'status':v['status'],'publication':a['publication'],
              'knownAt':a['knownAt'],'evidenceId':a['evidenceId'],'key':a['key'],'actionSha256':digest(a)})
            if v['status']!='cancelled':issue(d,'corporate-action-review-required')
    if len(accepted)<q['policy']['minBars']:issue(None,'insufficient-bars')
    if q['policy']['mode']=='backtest':
        # Static latest-visible rows are admissible only if each signal could have been known before next session open.
        # This is conservative: no attempt to reconstruct older alternate revisions.
        for i,r in enumerate(accepted):
            c=cal[r['date']];opening=min(timestamp(v['open']) for v in c['intervals'])
            if timestamp(c['knownAt'])>opening:issue(r['date'],'calendar-not-known-at-open')
            if i+1<len(accepted):
                nxt=cal[accepted[i+1]['date']];nextopen=min(timestamp(v['open']) for v in nxt['intervals'])
                if timestamp(r['knownAt'])>=nextopen or timestamp(r['retrievedAt'])>=nextopen:issue(r['date'],'signal-revision-after-next-open')
    # All raw input rows, proof, link/actions, policy and exclusions are part of the manifest.
    input_manifest={'algorithm':'model-gate-452-v1','request':q,'origin':origin,'rows':accepted,
                    'calendar':calendar,'links':links,'actions':relevant}
    data={'kind':'moex-model-readiness452','schema':1,'request':q,'origin':origin,'source':m,
          'state':'BLOCKED' if issues else 'READY_REFERENCE','inputSha256':digest(input_manifest),
          'rows':accepted,'excluded':excluded,'issues':issues,'issueCounts':dict(Counter(x['code'] for x in issues)),
          'coverage':coverage['coverage'],'visibleCorporateActions':relevant,
          'calendarProof':calendar,'isinLinks':links,'observedRowsSha256':digest(rows),
          'note':'Raw D1 reference-model gate only; no automatic gap fill, adjustment or assertion of complete corporate-action coverage. Release Gate remains BLOCKED.'}
    return {**data,'reportSha256':digest(data)}

def run(report,params):
    need(report['state']=='READY_REFERENCE','model input gate BLOCKED')
    mode=report['request']['policy']['mode'];rows=report['rows'];need(len(rows)>=80,'minimum 80 rows')
    if mode=='forecast':
        need(isinstance(params,dict) and set(params)=={'horizon'} and type(params['horizon']) is int and 1<=params['horizon']<=250,'horizon 1–250')
        h=params['horizon'];cl=[r['close'] for r in rows]
        logs=[math.log(b/a) for a,b in zip(cl,cl[1:])];mu=sum(logs)/len(logs)
        need(abs(mu*h)<100,'forecast exponent outside reference range')
        result={'model':'log-drift-reference-v1','horizon':h,'asOf':rows[-1]['date'],'lastPrice':cl[-1],
          'price':cl[-1]*math.exp(mu*h),'observations':len(cl),'historicalValidation':'not-assessed'}
    else:
        need(isinstance(params,dict) and set(params)=={'fast','slow','capital','feeBps','lotSize'},'exact backtest parameters')
        fast,slow=params['fast'],params['slow'];cap=params['capital'];fee=params['feeBps'];lot=params['lotSize']
        need(type(fast) is int and type(slow) is int and 2<=fast<slow<=250 and slow+1<len(rows),'invalid SMA windows')
        need(num(cap) and 1000<=cap<=1e9 and num(fee) and 0<=fee<=500 and type(lot) is int and 1<=lot<=1000000,'invalid execution parameters')
        fee/=10000;cash=float(cap);units=0;trades=[];equity=[];cl=[r['close'] for r in rows]
        for i in range(slow+1,len(rows)):
            pf=sum(cl[i-fast-1:i-1])/fast;ps=sum(cl[i-slow-1:i-1])/slow
            f=sum(cl[i-fast:i])/fast;s=sum(cl[i-slow:i])/slow
            px=rows[i]['open'];d=rows[i]['date']
            if units==0 and f>s and pf<=ps:
                n=math.floor(cash/(px*(1+fee)*lot))*lot
                if n>0 and n*px*(1+fee)<=cash:
                    cash-=n*px*(1+fee);units=n;trades.append({'date':d,'signalDate':rows[i-1]['date'],'side':'BUY','quantity':n,'price':px})
            elif units and f<s and pf>=ps:
                cash+=units*px*(1-fee);trades.append({'date':d,'signalDate':rows[i-1]['date'],'side':'SELL','quantity':units,'price':px});units=0
            equity.append({'date':d,'value':cash+units*rows[i]['close']})
        end=cash+units*cl[-1]
        result={'model':'sma-next-open-reference-v1','initialCapital':cap,'finalEquity':end,'returnPct':100*(end/cap-1),
                'trades':trades,'equity':equity,'note':'Price-only, no tax, dividends or slippage; not full portfolio accounting.'}
    doc={'kind':'moex-guarded-model-run452','inputSha256':report['inputSha256'],'reportSha256':report['reportSha256'],
         'origin':report['origin'],'params':params,'result':result,'readOnly':True,'productionReady':False}
    return {**doc,'runSha256':digest(doc)}
