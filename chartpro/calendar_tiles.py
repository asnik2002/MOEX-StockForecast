"""Publication-fenced, reusable trading-day aggregates (not UTC-day tiles)."""
from contextlib import closing
import time
from chartpro.aggregation import aggregate_trading_days,combine_trading_periods
from chartpro.tiles import TileRevisionUnavailable,finite
from chartpro.cache import identity

def partition(days,lo,hi):
    """Envelopes and gaps partition the entire inclusive request, including lunch."""
    if any(a['intervals'][-1][1]>b['intervals'][0][0] for a,b in zip(days,days[1:])):
        return None
    segments=[];cursor=lo
    for i,day in enumerate(days):
        a=max(lo,day['intervals'][0][0]);b=min(hi,day['intervals'][-1][1]-1)
        if a>b:continue
        if cursor<a:segments.append((cursor,a-1,None))
        segments.append((a,b,i));cursor=b+1
    if cursor<=hi:segments.append((cursor,hi,None))
    return segments

def valid_day(value,empty,rev):
    if not isinstance(value,dict) or set(value)!={'row','coverage'}:return False
    q=value['coverage'];r=value['row']
    if not isinstance(q,dict) or set(q)!=set(empty):return False
    n=q.get('count')
    if type(n) is not int or not 0<=n<=empty['requestExpected'] or (rev==0)!=(n==0):return False
    expected={**empty,'count':n,'missing':empty['expected']-n,'complete':n==empty['expected'],
              'requestMissing':empty['requestExpected']-n,'requestComplete':n>0 and n==empty['requestExpected']}
    if q!=expected:return False
    if n==0:return r is None
    if not isinstance(r,dict) or set(r)!=set(q)|{'o','h','l','c','v','calendar'} or any(r[k]!=v for k,v in q.items()) or r['calendar']!='reviewed-archive':return False
    o,h,l,c=(r[k] for k in ('o','h','l','c'));v=r['v']
    return all(finite(x) for x in (o,h,l,c)) and l<=min(o,c)<=max(o,c)<=h and (v is None or finite(v) and v>=0)

def aggregate_calendar_tiles(cache,series,lo,hi,days,period,publication,cap):
    from chartpro.service import validate_page
    started=time.perf_counter()
    segments=partition(days,lo,hi)
    if segments is None or not callable(getattr(cache.repo,'bulk_calendar_revisions',None)):
        raise TileRevisionUnavailable('Calendar partition unavailable')
    ranges=[(a,b) for a,b,_ in segments]
    try:marker,revs=cache.repo.bulk_calendar_revisions(series,lo,hi,ranges,publication)
    except cache.recoverable_errors as e:
        cache.inc(sqlFailures=1)
        raise TileRevisionUnavailable('Calendar revision query unavailable') from e
    if type(marker) is not int or not 0<=marker<=2**53-1 or publication is not None and marker!=publication:raise ValueError('Publication changed')
    if not isinstance(revs,list) or len(revs)!=len(ranges) or any(type(v) is not int or not 0<=v<=marker for v in revs):raise ValueError('Invalid calendar revisions')
    empties=[aggregate_trading_days([],[d],lo,hi)[1][0] for d in days]
    keys={};values={};ram=sql=scanned=0
    for j,(a,b,i) in enumerate(segments):
        rev=revs[j]
        if i is None:
            if rev:raise ValueError('Bar outside declared sessions')
            continue
        # Only this date/session mapping affects the day reducer. A changed
        # calendar elsewhere or a new unrelated publication does not evict it.
        keys[j]=(*identity(series,a,b,1440,{'kind':'calendar-day-v1','day':days[i]}),rev)
        _,key,rev=keys[j]
        v=cache.get(key,rev)
        if v is not None and valid_day(v,empties[i],rev):values[j]=v;ram+=1
    if cache.persistent is not None:
        try:found=cache.persistent.get_tiles([k for j,k in keys.items() if j not in values])
        except cache.persistent.recoverable_errors:
            cache.inc(sqlFailures=1);found={}
        for j,(_,key,rev) in keys.items():
            v=found.get((key,rev))
            if j not in values and valid_day(v,empties[segments[j][2]],rev):
                values[j]=v;cache.put(key,rev,v);sql+=1
        cache.inc(sqlHits=sql)
    missing=set(keys)-values.keys();cache.inc(misses=len(missing))
    # Merge successive missing trading days into one scan, across provably
    # empty gaps; never reread a cached trading day.
    runs=[];run=[]
    for j,(_,_,i) in enumerate(segments):
        if j in missing:run.append(j)
        elif i is not None and run:runs.append(run);run=[]
    if run:runs.append(run)
    writes=[]
    for run in runs:
        a,b=segments[run[0]][0],segments[run[-1]][1];cursor=a
        def stream():
            nonlocal cursor,scanned
            with closing(cache.repo.bulk_aggregate_pages(series,a,b,marker)) as pages:
                seen=False
                for m,page in pages:
                    seen=True
                    if type(m) is not int or m!=marker:raise ValueError('Publication changed')
                    validate_page(page,cursor,b,2000,require_ohlc=True)
                    for r in page:
                        if r['t']%60000:raise ValueError('Unaligned M1 archive timestamp')
                        scanned+=1;cursor=r['t']+1
                        if scanned>cap:raise ValueError('Aggregate limit exceeded')
                        yield r
                if not seen:raise ValueError('Missing aggregate publication')
        with closing(stream()) as records:
            current=next(records,None)
            for j in run:
                a1,b1,i=segments[j]
                def day_rows():
                    nonlocal current
                    while current is not None and current['t']<=b1:
                        if current['t']<a1:raise ValueError('Bar outside declared sessions')
                        row=current;current=next(records,None);yield row
                rows,coverage=aggregate_trading_days(day_rows(),[days[i]],lo,hi)
                v={'row':rows[0] if rows else None,'coverage':coverage[0]}
                slot,key,rev=keys[j]
                if not valid_day(v,empties[i],rev):raise ValueError('Calendar revision/observations mismatch')
                values[j]=v;writes.append((slot,key,rev,v))
            if current is not None:raise ValueError('Bar outside declared sessions')
    rows=[];coverage=list(empties)
    for j,v in values.items():
        coverage[segments[j][2]]=v['coverage']
        if v['row'] is not None:rows.append(v['row'])
    rows.sort(key=lambda r:r['t'])
    count=sum(q['count'] for q in coverage)
    if count>cap:raise ValueError('Aggregate limit exceeded')
    if period!='D1':rows,coverage,periods=combine_trading_periods(rows,coverage,period)
    else:periods=None
    # No partial cache commit if validation/reducer of another day failed.
    for _,key,rev,v in writes:cache.put(key,rev,v)
    cache.inc(scannedMinutes=scanned)
    if cache.persistent is not None and writes:
        try:cache.persistent.put_tiles(writes)
        except cache.persistent.recoverable_errors:cache.inc(sqlFailures=1)
    return marker,rows,coverage,periods,count,{'derivedCache':'hit' if not missing else 'partial' if ram+sql else 'miss',
        'tiles':{'kind':'trading-day','total':len(keys),'ramHits':ram,'sqlHits':sql,'misses':len(missing),'scannedMinutes':scanned},
        'readMs':round((time.perf_counter()-started)*1000,2)}
