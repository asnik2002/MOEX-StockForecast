"""Daily equity adjustment: append-only evidence, explicit origin, no future inputs."""
from decimal import Decimal,localcontext
from model import need,day,digest
from datetime import datetime,timezone
def ts(x):
    need(isinstance(x,str) and "T" in x,"explicit timestamp required")
    t=datetime.fromisoformat(x.replace("Z","+00:00"));need(t.tzinfo is not None,"timezone required");return t.astimezone(timezone.utc)
from reference418 import isin_check,reference

def adjusted(rows,actions,isin,cutoff,publication,mode):
    need(isin_check(isin) and mode in ('raw','split','total-return') and type(publication) is int and publication>=0,'invalid adjustment parameters')
    cutoff=ts(cutoff);origin=cutoff.date().isoformat()
    selected={}
    for r in rows:
        d=day(r['date'])
        if d>=origin or ts(r['knownAt'])>cutoff or r['publication']>publication or (r.get('retrievedAt') and ts(r['retrievedAt'])>cutoff):continue
        need(type(r['publication']) is int and r['publication']>=0 and r.get('isin')==isin and r.get('adjustment')=='raw' and not r.get('migration'),'raw non-migrated ISIN row required')
        old=selected.get(d)
        if old is None or r['publication']>old['publication']:selected[d]=r
        elif r['publication']==old['publication']:need(r==old,'conflicting quote revision')
    raw=[selected[d] for d in sorted(selected)]
    need(raw,'no point-in-time raw data')
    need(len({(r['currency'],r['seriesKey'],r['unit']) for r in raw})==1 and raw[0]['unit']=='price','mixed series/currency/unit or unsupported unit')
    currency=raw[0]['currency'];need(len(currency)==3,'known currency required')
    latest={}
    for a in actions:
        if ts(a['knownAt'])>cutoff or a['publication']>publication:continue
        v=reference('corporate_action',a['action'])
        need(v['key']==a['key'] and v['isin']==isin,'invalid action identity')
        old=latest.get(a['key'])
        if old is None or a['publication']>old['publication']:latest[a['key']]=a
        elif a['publication']==old['publication']:need(a==old,'conflicting action revision')
    # Only confirmed events effective by forecast origin. Announcement in future is invalid.
    events={}
    for a in latest.values():
        x=a['action'];d=x['effectiveDate']
        if x['status']!='confirmed' or d>origin or d<=raw[0]['date'] or (x.get('announcementDate') or '')>origin:continue
        events.setdefault(d,[]).append(a)
    with localcontext() as ctx:
        ctx.prec=40
        factors=[]
        if mode!='raw':
            for d,es in sorted(events.items()):
                # No double counting same-day events from different sources; reviewed combined event required.
                need(len(es)==1,'ambiguous same-day actions; review required')
                a=es[0];x=a['action'];typ=x['actionType'];p=v=Decimal(1)
                if typ in ('split','reverse_split'):
                    need(any(r['date']>=d for r in raw),'split needs post-event trading data')
                    p=Decimal(x['ratioFrom'])/Decimal(x['ratioTo']);v=1/p
                elif typ=='dividend':
                    if mode=='split':continue
                    need(x['currency']==currency,'dividend currency mismatch')
                    prior=[r for r in raw if r['date']<d]
                    need(prior and any(r['date']>=d for r in raw),'dividend needs pre/post event trading data')
                    close=Decimal(str(prior[-1]['close']));cash=Decimal(x['amount']);need(0<cash<close,'invalid dividend factor')
                    p=(close-cash)/close
                else:raise ValueError('unsupported corporate action requires review: '+typ)
                factors.append((d,p,v,a['key'],a['publication']))
        out=[]
        for r in raw:
            vals={};p=v=Decimal(1)
            for d,pf,vf,_,_ in factors:
                if r['date']<d:p*=pf;v*=vf
            for k in ('open','high','low','close','volume'):
                z=r.get(k)
                if k=='volume' and z is None:vals[k]=None;continue
                n=Decimal(str(z));need(n.is_finite() and (n>=0 if k=='volume' else n>0),'invalid quote')
                q=n*(v if k=='volume' else p);need(q.is_finite() and abs(q)<=Decimal('1e100'),'adjustment overflow');vals[k]=format(q,'f')
            need(Decimal(vals['low'])<=min(Decimal(vals['open']),Decimal(vals['close']))<=max(Decimal(vals['open']),Decimal(vals['close']))<=Decimal(vals['high']),'invalid OHLC')
            out.append(dict(date=r['date'],**vals))
    manifest=dict(algorithm='419-equity-v1',mode=mode,isin=isin,cutoff=cutoff.isoformat(),publication=publication,rawHash=digest(raw),adjustedHash=digest(out),actionsHash=digest(sorted(latest.values(),key=lambda a:a['key'])),actions=[dict(date=d,key=k,publication=n,priceFactor=str(p),volumeFactor=str(v)) for d,p,v,k,n in factors],seriesKey=raw[0]['seriesKey'])
    return dict(raw=raw,adjusted=out,manifest=manifest,variant=digest(manifest))
