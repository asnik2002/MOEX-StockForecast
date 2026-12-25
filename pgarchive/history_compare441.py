"""Two saved D1 series, one point-in-time snapshot. No live providers or writes."""
from datetime import date
from decimal import Decimal, localcontext
import re
from model import day, keymeta, need

FIELDS=('open','high','low','close','volume','value','trades')
DIMS=('currency','board','unit','venue','adjustment')
UNKNOWN={None,'','unknown','unk','xxx','xts','zzz'}
MAX_SPAN=1096

def criteria(x):
    need(isinstance(x,dict) and set(x)=={'keyA','keyB','from','to','tolerancePct','originId'},'exact daily comparison fields required')
    a,b=keymeta(x['keyA']),keymeta(x['keyB'])
    need(a['provider']!=b['provider'],'select two different providers')
    need(all(a[k]==b[k] for k in ('ticker','group','board','interval')),'ticker, market, board and timeframe must match')
    lo,hi=day(x['from']),day(x['to'])
    need(0<=(date.fromisoformat(hi)-date.fromisoformat(lo)).days<MAX_SPAN,'daily comparison range must contain 1–1096 days')
    t=x['tolerancePct'];need(isinstance(t,str) and re.fullmatch(r'(?:0|[1-9]\d?)(?:\.\d{1,8})?|100(?:\.0{1,8})?',t),'tolerance must be a decimal percentage from 0 to 100')
    o=x['originId'];need(o is None or type(o) is int and 0<o<=9007199254740991,'invalid captured originId')
    return a,b,Decimal(t)

def compare(criteria_input,rows_a,rows_b,origin):
    a,b,t=criteria(criteria_input)
    ma,mb=({r['date']:r for r in rr} for rr in (rows_a,rows_b))
    counts={k:0 for k in ('equal','different','onlyA','onlyB','notComparable')}
    omitted=0;out=[]
    for d in sorted(ma.keys()|mb.keys()):
        p,q=ma.get(d),mb.get(d)
        r={'date':d,'a':p,'b':q,'status':None,'reason':None,'delta':None,'pct':None,
           'differences':[],'fields':{},'incompleteFields':[],'dimensions':[]}
        if p is None or q is None:
            r['status']='onlyB' if p is None else 'onlyA'
        else:
            unknown=[k for k in DIMS if any(v is None or str(v).lower() in UNKNOWN for v in (p.get(k),q.get(k)))]
            mismatch=[k for k in DIMS if k not in unknown and p[k]!=q[k]]
            if unknown or mismatch:
                r.update(status='notComparable',reason='unknownDimensions' if unknown else 'differentDimensions',
                         dimensions=unknown+mismatch)
            else:
                with localcontext() as ctx:
                    ctx.prec=90
                    for k in FIELDS:
                        u,v=p[k],q[k]
                        if u is None or v is None:
                            r['incompleteFields'].append(k)
                            continue
                        u,v=Decimal(str(u)),Decimal(str(v));diff=v-u;den=max(abs(u),abs(v))
                        percent=abs(diff)*100/den if den else Decimal(0)
                        isdiff=abs(diff)*100>t*den
                        r['fields'][k]={'delta':str(diff),'pct':format(percent,'.8f'),'different':isdiff}
                        if isdiff:r['differences'].append(k)
                    r.update(status='different' if r['differences'] else 'equal',delta=r['fields']['close']['delta'],pct=r['fields']['close']['pct'])
                    if r['incompleteFields']:omitted+=1
        counts[r['status']]+=1;out.append(r)
    return {'kind':'archiveDailyComparison441','origin':origin,'series':{'a':a,'b':b},
            'window':{k:criteria_input[k] for k in ('from','to')},'tolerancePct':criteria_input['tolerancePct'],
            'counts':counts,'datesWithUnavailableFields':omitted,'rows':out,
            'scope':'Only saved dates in at least one selected D1 series. No trading-calendar completeness inference or publication authentication.'}
