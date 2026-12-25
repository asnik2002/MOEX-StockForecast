"""Bounded, read-only UTC aggregation over a publication-fenced archive."""
import math

def aggregate_utc(rows, minutes):
    return aggregate_intervals(rows, minutes)

def aggregate_intervals(rows, minutes, sessions=None):
    if type(minutes) is not int or minutes not in (5,15,30,60,240,1440):
        raise ValueError('Invalid UTC interval')
    step=minutes*60000; out=[]; last=-1; index=0
    if sessions is not None:
        if not isinstance(sessions,list) or not 1<=len(sessions)<=366:raise ValueError('Invalid sessions')
        end=-1
        for pair in sessions:
            if not isinstance(pair,list) or len(pair)!=2 or any(type(t) is not int or t<0 or t>2**53-1 or t%60000 for t in pair) or pair[0]<end or pair[0]>=pair[1]:raise ValueError('Invalid session bounds')
            end=pair[1]
    for r in rows:
        t=r.get('t'); values=[r.get(k) for k in ('o','h','l','c')]
        if type(t) is not int or t<0 or t>2**53-1 or t%60000 or t<=last:
            raise ValueError('Invalid or unordered M1 timestamp')
        if not all(type(v) in (int,float) and math.isfinite(v) for v in values):
            raise ValueError('Invalid OHLC')
        o,h,l,c=values
        if l>min(o,c) or h<max(o,c):raise ValueError('Invalid OHLC bounds')
        last=t; v=r.get('v');v=v if type(v) in (int,float) and math.isfinite(v) and v>=0 else None
        if sessions is None:
            bucket=t//step*step; expected=minutes
        else:
            while index<len(sessions) and t>=sessions[index][1]:index+=1
            if index==len(sessions) or t<sessions[index][0]:raise ValueError('Bar outside declared sessions')
            start,end=sessions[index];bucket=start+(t-start)//step*step;expected=min(step,end-bucket)//60000
        if not out or out[-1]['t']!=bucket:
            out.append(dict(t=bucket,o=o,h=h,l=l,c=c,v=v,count=1,expected=expected))
        else:
            b=out[-1];b['h']=max(b['h'],h);b['l']=min(b['l'],l);b['c']=c;b['count']+=1
            b['v']=None if b['v'] is None or v is None else b['v']+v
            if b['v'] is not None and not math.isfinite(b['v']):raise ValueError('Aggregate volume overflow')
    for b in out:
        b.update(missing=b['expected']-b['count'],complete=b['count']==b['expected'],calendar='UTC' if sessions is None else 'explicit-sessions')
    return out


def trading_day_layout(days):
    """Return ordered disjoint sessions and mapping to reviewed trading dates."""
    from datetime import date
    if not isinstance(days,list) or not 1<=len(days)<=366:
        raise ValueError('Invalid trading dates')
    flat=[]; owners={}; previous=''
    for day in days:
        if not isinstance(day,dict):raise ValueError('Invalid trading date')
        d=day.get('date')
        try:
            if date.fromisoformat(d).isoformat()!=d or d<=previous:raise ValueError()
        except (ValueError,TypeError):raise ValueError('Invalid or unordered trading date') from None
        previous=d
        sessions=day.get('intervals')
        aggregate_intervals([],1440,sessions)
        if sessions is None:raise ValueError('Missing trading sessions')
        for a,b in sessions:
            flat.append([a,b]);owners[a]=d
    flat.sort()
    aggregate_intervals([],1440,flat)
    return flat,owners


def aggregate_trading_days(rows,days,lo,hi):
    """Merge actual minute observations across every session of a trading date.
    No synthetic OHLC on holidays or completely missing days.
    """
    flat,owners=trading_day_layout(days)
    first=(lo+59999)//60000*60000;last=hi//60000*60000+60000
    info={}
    for day in days:
        sessions=day['intervals'];d=day['date']
        info[d]=dict(t=sessions[0][0],tradingDate=d,
            expected=sum((b-a)//60000 for a,b in sessions),
            requestExpected=sum(max(0,min(last,b)-max(first,a))//60000 for a,b in sessions))
    # Session buckets reuse the validated OHLC/volume reducer. A long session
    # may contain multiple 1440-minute chunks; every chunk maps to its date.
    def scoped_rows():
        for row in rows:
            t=row.get('t')
            if type(t) is not int or not lo<=t<=hi:raise ValueError('Bar outside requested range')
            yield row
    buckets=aggregate_intervals(scoped_rows(),1440,flat)
    out={};index=0
    for b in buckets:
        while b['t']>=flat[index][1]:index+=1
        d=owners[flat[index][0]]
        if d not in out:
            out[d]={**info[d],**{k:b[k] for k in ('o','h','l','c','v','count')}}
        else:
            r=out[d];r['h']=max(r['h'],b['h']);r['l']=min(r['l'],b['l'])
            r['c']=b['c'];r['count']+=b['count']
            r['v']=None if r['v'] is None or b['v'] is None else r['v']+b['v']
            if r['v'] is not None and not math.isfinite(r['v']):raise ValueError('Aggregate volume overflow')
    coverage=[]
    for d,i in info.items():
        n=out[d]['count'] if d in out else 0
        if n>i['requestExpected']:raise ValueError('Trading day observations exceed requested minutes')
        q=dict(**i,count=n,missing=i['expected']-n,complete=n==i['expected'],
            requestMissing=i['requestExpected']-n,requestComplete=i['requestExpected']>0 and n==i['requestExpected'])
        coverage.append(q)
        if d in out:out[d].update(q,calendar='reviewed-archive')
    return sorted(out.values(),key=lambda b:b['t']),coverage


def aggregate_trading_periods(rows,days,lo,hi,period):
    """Combine session-aware D1 observations by ISO week or civil month."""
    if period not in ('W1','MN1'):raise ValueError('Invalid trading period')
    if any(a['intervals'][-1][1]>b['intervals'][0][0] for a,b in zip(days,days[1:])):raise ValueError('Interleaved trading dates')
    candles,coverage=aggregate_trading_days(rows,days,lo,hi)
    return combine_trading_periods(candles,coverage,period)

def combine_trading_periods(candles,coverage,period):
    from datetime import date
    from chartpro.global_calendar import period_bounds
    if period not in ('W1','MN1'):raise ValueError('Invalid trading period')
    groups={}
    for d in coverage:
        a,b=period_bounds(date.fromisoformat(d['tradingDate']),period)
        k=a.isoformat()
        q=groups.setdefault(k,dict(t=d['t'],periodStart=k,periodEnd=b.isoformat(),expected=0,requestExpected=0,count=0,days=0,completeDays=0))
        q['t']=min(q['t'],d['t'])
        for key in ('expected','requestExpected','count'):q[key]+=d[key]
        q['days']+=1;q['completeDays']+=int(d['complete'])
    # OHLC must be merged chronologically (earliest observed session first).
    for r in candles:
        a,_=period_bounds(date.fromisoformat(r['tradingDate']),period)
        q=groups[a.isoformat()]
        if 'o' not in q:q.update({k:r[k] for k in ('o','h','l','c','v')})
        else:
            q['h']=max(q['h'],r['h']);q['l']=min(q['l'],r['l']);q['c']=r['c']
            q['v']=None if q['v'] is None or r['v'] is None else q['v']+r['v']
            if q['v'] is not None and not math.isfinite(q['v']):raise ValueError('Aggregate volume overflow')
    summary=[];out=[]
    for q in groups.values():
        q.update(missing=q['expected']-q['count'],complete=q['expected']>0 and q['expected']==q['count'],
            requestMissing=q['requestExpected']-q['count'],requestComplete=q['requestExpected']>0 and q['requestExpected']==q['count'])
        summary.append({k:v for k,v in q.items() if k not in ('o','h','l','c','v')})
        if 'o' in q:out.append(dict(q,calendar='session-period'))
    return out,coverage,summary
