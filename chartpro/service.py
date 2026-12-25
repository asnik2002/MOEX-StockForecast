"""Explicit chart requests: source-specific stored series; bounded on-demand equity request.
No queue creation, no claimed scan coverage, no provider mixing."""
import re,time,math
from contextlib import closing
from chartpro.aggregation import aggregate_intervals, aggregate_trading_days, trading_day_layout, aggregate_trading_periods
from chartpro.codec import encode_columns,encode_http

def chart_response(result,x):
    fmt=x.get("format","json")
    if fmt=="json":return result
    if fmt=="ohlcv-http-v1":return encode_http(result)
    if fmt!="ohlcv-f64le-v1":raise ValueError("Unknown chart format")
    return {**{k:v for k,v in result.items() if k!="rows"},"columns":encode_columns(result["rows"])}
from downloader.providers import item,meta,frame,series,epoch,D,ProviderError
from downloader.global_ids import EQUITY,CRYPTO
NATIVE=re.compile(r'^[A-Za-z0-9][A-Za-z0-9._:/=+-]{0,99}$')
LIVE=('alpaca','tiingo','stooq','twelvedata','alphavantage','eodhd','fmp')
def ident(s):
    if not isinstance(s,str) or not NATIVE.fullmatch(s) or '://' in s:raise ValueError('Invalid provider-native symbol')
    return s
def provider(p):
    if p not in ('moex','alor','finam','tbank',*EQUITY,*CRYPTO):raise ValueError('Unsupported chart provider')
    return p
def inputs(x):
    p=provider(x.get('provider'));s=ident(x.get('symbol'))
    return p,s
def lookup(repo,p,s):
    return repo.bulk_lookup(p,s.upper())
def validate_page(rows,lo,hi,limit,require_ohlc=False):
    if not isinstance(rows,list):raise ValueError("Invalid archive page type")
    if len(rows)>limit:raise ValueError("Invalid archive page size")
    last=lo-1
    for r in rows:
        if not isinstance(r,dict):raise ValueError("Invalid archive row")
        t=r.get("t")
        if type(t) is not int or not 0<=t<=2**53-1 or not lo<=t<=hi or t<=last:raise ValueError("Invalid or unordered archive page")
        last=t
        # Legacy timestamp-only test fixtures remain supported; actual OHLC rows must be complete.
        if require_ohlc or any(k in r for k in ("o","h","l","c","v")):
            o,h,l,c=(r.get(k) for k in ("o","h","l","c"))
            if not all(type(v) in (int,float) and math.isfinite(v) for v in (o,h,l,c)) or l>min(o,c) or h<max(o,c):raise ValueError("Invalid archive OHLC")
            v=r.get("v")
            if v is not None and (type(v) not in (int,float) or not math.isfinite(v) or v<0):raise ValueError("Invalid archive volume")

def chart_action(repo,action,x):
    if action=='performance':
        gate=getattr(repo,'chart_admission',None);tiles=getattr(repo,'chart_tile_cache',None)
        return {'admission':gate.status() if gate is not None else None,'tiles':tiles.status() if tiles is not None else None}
    if action=='providers':
        return {'live':[p for p in LIVE if p in repo.background.adapters],'archive':['moex','alor','finam','tbank',*EQUITY,*CRYPTO]}
    if action=='lookup':
        p,s=inputs(x)
        return {'series':lookup(repo,p,s)}
    if action=='aggregate':
        p,s=inputs(x);k=x.get('series');lo=x.get('from');hi=x.get('to');minutes=x.get('minutes')
        matched=[m for m in lookup(repo,p,s) if m.get('tf')=='M1' and m['series']==k]
        if len(matched)!=1:raise ValueError('Unknown or ambiguous M1 series')
        if type(minutes) is not int or minutes not in (5,15,30,60,240,1440):raise ValueError('Invalid UTC interval')
        period=x.get('period','D1')
        if period not in ('D1','W1','MN1') or (period!='D1' and minutes!=1440):raise ValueError('Invalid trading period')
        cap=90000 if period!='D1' else 20000
        if type(lo) is not int or type(hi) is not int or not 0<=lo<=hi<=2**53-1 or hi-lo>=cap*60000:raise ValueError('Invalid or excessive aggregate range')
        marker=x.get("publication");cursor=lo;count=0
        if marker is not None and (type(marker) is not int or not 0<=marker<=2**53-1):raise ValueError("Invalid publication")
        sessions=x.get('sessions');proof=None
        mode=x.get('calendarMode','explicit')
        if mode not in ('explicit','reviewed-archive','operator-calendar','published-schedule'):raise ValueError('Invalid calendar mode')
        if period!='D1' and mode=='explicit':raise ValueError('Trading periods require a session calendar')
        if mode!='operator-calendar' and 'calendarDocument' in x:raise ValueError('Unexpected calendar document')
        if mode!='published-schedule' and 'calendarProfile' in x:raise ValueError('Unexpected calendar profile')
        if mode=='reviewed-archive':
            if p!='moex' or sessions is not None:raise ValueError('Reviewed calendar requires MOEX M1 and no explicit sessions')
            m=matched[0]
            query_lo,query_hi=lo,hi
            if period!='D1':
                from datetime import datetime,timedelta,time as dt_time
                from chartpro.calendar import bounds,MOSCOW,EPOCH
                from chartpro.global_calendar import period_bounds,select_period_days
                a,b=bounds(lo,hi)
                a=period_bounds(a,period)[0];b=period_bounds(b,period)[1]
                query_lo=int((datetime.combine(a,dt_time.min,MOSCOW)-EPOCH).total_seconds()*1000)
                query_hi=int((datetime.combine(b+timedelta(days=1),dt_time.min,MOSCOW)-EPOCH).total_seconds()*1000)-1
            prior=marker
            marker,sessions,proof=repo.chart_calendar(m['market'],m['board'],query_lo,query_hi,marker)
            if type(marker) is not int or not 0<=marker<=2**53-1 or (prior is not None and marker!=prior):raise ValueError('Publication changed')
            if period!='D1':
                selected=select_period_days(proof['sessionDays'],[r['date'] for r in proof['records']],lo,hi,period)
                proof={**proof,'sessionDays':selected}
                sessions=sorted(pair for d in selected for pair in d['intervals'] if pair[0]<=hi and pair[1]>lo)
        elif mode in ('operator-calendar','published-schedule'):
            if sessions is not None:raise ValueError('Calendar mode disallows explicit sessions')
            from chartpro.global_calendar import imported_calendar,profile_document
            profile=x.get('calendarProfile') if mode=='published-schedule' else None
            if mode=='published-schedule':
                if p=='moex' or p in CRYPTO:raise ValueError('Equity schedule not applicable to selected provider')
                if not isinstance(profile,str):raise ValueError('Missing calendar profile')
                doc=profile_document(profile,k)
            else:doc=x.get('calendarDocument')
            sessions,proof=imported_calendar(doc,k,lo,hi,period,profile)
        def calendar_response(response):
            return {**response,'calendar':mode,'calendarEvidence':proof} if proof is not None else response
        # Validate sessions before cache lookup, including for cache hits.
        no_sessions=proof is not None and sessions==[]
        if not no_sessions:aggregate_intervals([],minutes,sessions)
        daily=proof is not None and minutes==1440
        days=proof['sessionDays'] if daily else None
        if daily and not no_sessions:
            daily_flat,_=trading_day_layout(days)
            if [pair for pair in daily_flat if pair[0]<=hi and pair[1]>lo]!=sessions:
                raise ValueError('Trading date and session coverage mismatch')
        cache_sessions={'kind':'trading-day-v1','days':days} if daily else sessions
        if proof is not None and (mode!='reviewed-archive' or period!='D1'):
            cache_sessions={'kind':'calendar-v2','mode':mode,'period':period,'fingerprint':proof['fingerprint'],'days':proof['sessionDays']}
        tiles=getattr(repo,'chart_tile_cache',None)
        if tiles is not None and mode=='explicit' and sessions is None:
            from chartpro.tiles import TileRevisionUnavailable
            try:return tiles.aggregate(k,lo,hi,minutes,marker)
            except TileRevisionUnavailable:pass # optional revision probe failed, not a failed payload scan
        if tiles is not None and daily and not no_sessions:
            from chartpro.tiles import TileRevisionUnavailable
            from chartpro.calendar_tiles import aggregate_calendar_tiles
            try:
                marker,result,coverage,periods,count,metrics=aggregate_calendar_tiles(
                    tiles,k,lo,hi,days,period,marker,cap)
            except TileRevisionUnavailable:pass
            else:
                expected=sum(q['requestExpected'] for q in coverage)
                for row in result:row['calendar']=mode
                response={'series':k,'publication':marker,'base':'M1','minutes':minutes,
                    'calendar':mode,'rows':result,'sourceCount':count,'tradingDays':coverage,
                    'quality':{'expectedMinutes':expected,'observedMinutes':count,
                        'missingMinutes':expected-count,'complete':expected>0 and expected==count,
                        'scope':'requested-range'},**metrics}
                if period!='D1':response.update(period=period,tradingPeriods=periods)
                return calendar_response(response)
        cache=getattr(repo,'chart_aggregate_cache',None)
        if cache is not None:
            try:
                marker,cached=cache.get(k,lo,hi,minutes,cache_sessions,marker)
                if cached is not None:return calendar_response({**cached,'derivedCache':'hit'})
            except cache.recoverable_errors:
                # Optional cache failure must not stop archive reads.
                pass
        def stream():
            nonlocal marker,cursor,count
            # New repository supports a single snapshot and server-side cursor.
            # Preserve the older paged API as a compatibility path for existing callers.
            scan=getattr(repo,'bulk_aggregate_pages',None)
            if callable(scan):
                with closing(scan(k,lo,hi,marker)) as pages:
                    for new_marker,page in pages:
                        if type(new_marker) is not int or not 0<=new_marker<=2**53-1 or (marker is not None and new_marker!=marker):raise ValueError('Publication changed')
                        marker=new_marker
                        validate_page(page,cursor,hi,2000,require_ohlc=True)
                        for r in page:
                            if r['t']%60000:raise ValueError('Unaligned M1 archive timestamp')
                            count+=1
                            if count>cap:raise ValueError('Aggregate limit exceeded')
                            cursor=r['t']+1
                            yield r
                        if len(page)<2000:break
                if marker is None:raise ValueError('Missing aggregate publication')
                return
            for _ in range(cap//2000+1):
                previous=marker
                marker,page=repo.bulk_read_fenced(k,cursor,hi,2001,marker)
                if type(marker) is not int or not 0<=marker<=2**53-1 or (previous is not None and marker!=previous):raise ValueError('Publication changed')
                validate_page(page,cursor,hi,2001,require_ohlc=True)
                if any(r["t"]%60000 for r in page):raise ValueError("Unaligned M1 archive timestamp")
                if not page:break
                for r in page[:2000]:
                    count+=1
                    if count>cap:raise ValueError('Aggregate limit exceeded')
                    yield r
                if len(page)<=2000:break
                cursor=page[1999]['t']+1
            else:raise ValueError('Aggregate page limit exceeded')
        with closing(stream()) as records:
            if no_sessions:
                if next(records,None) is not None:raise ValueError('Bar outside declared sessions')
                result,coverage,periods=[],[],[]
            elif daily and period!='D1':result,coverage,periods=aggregate_trading_periods(records,days,lo,hi,period)
            elif daily:result,coverage=aggregate_trading_days(records,days,lo,hi)
            else:result=aggregate_intervals(records,minutes,sessions)
        # Count missing minutes even when an entire bucket has no observations.
        # Scope is the requested inclusive range, not the whole trading calendar.
        first=(lo+59999)//60000*60000; last=hi//60000*60000
        intervals=[(first,last+60000)] if sessions is None else [(max(first,a),min(last+60000,b)) for a,b in sessions]
        expected=sum(max(0,b-a)//60000 for a,b in intervals)
        # Distinguish clipped request edges from incomplete full buckets.
        for b in ([] if daily else result):
            end=b['t']+b['expected']*60000
            scoped=max(0,min(last+60000,end)-max(first,b['t']))//60000
            b.update(requestExpected=scoped,requestMissing=scoped-b['count'],requestComplete=scoped>0 and scoped==b['count'])
        quality={'expectedMinutes':expected,'observedMinutes':count,'missingMinutes':expected-count,'complete':expected>0 and expected==count,'scope':'requested-range'}
        response={'series':k,'publication':marker,'base':'M1','minutes':minutes,'calendar':'UTC' if sessions is None else 'explicit-sessions','rows':result,'sourceCount':count,'quality':quality}
        if no_sessions:response['noTradingSessions']=True
        if daily:
            response['tradingDays']=coverage
            response['calendar']=mode
            for row in result:row['calendar']=mode
            if period!='D1':response.update(period=period,tradingPeriods=periods)
        if cache is not None:
            try:cache.put(k,lo,hi,minutes,cache_sessions,response)
            except cache.recoverable_errors:pass
            response['derivedCache']='miss'
        return calendar_response(response)
    if action in ('read','window','forward'):
        p,s=inputs(x);k=x.get('series')
        if k not in {m['series'] for m in lookup(repo,p,s)}:raise ValueError('Unknown series')
        lo=x.get('from');hi=x.get('to')
        if type(lo) is not int or type(hi) is not int or not 0<=lo<=hi<=2**53-1:raise ValueError('Invalid dates')
        if action=='forward':
            limit=x.get('limit',2000)
            if type(limit) is not int or not 1<=limit<=2000:raise ValueError('Invalid window limit')
            publication=x.get('publication')
            if publication is not None and (type(publication) is not int or not 0<=publication<=9007199254740991):raise ValueError('Invalid publication')
            marker,rows=repo.bulk_read_fenced(k,lo,hi,limit+1,publication)
            if type(marker) is not int or not 0<=marker<=2**53-1 or (publication is not None and marker!=publication):raise ValueError("Publication changed")
            validate_page(rows,lo,hi,limit+1)
            return chart_response({'rows':rows[:limit],'series':k,'hasNewer':len(rows)>limit,'publication':marker},x)
        if action=='window':
            limit=x.get('limit',500)
            if type(limit) is not int or not 1<=limit<=2000:raise ValueError('Invalid window limit')
            started=time.perf_counter()
            rows=repo.bulk_read_latest(k,lo,hi,limit+1)
            validate_page(rows,lo,hi,limit+1)
            return chart_response({'rows':rows[-limit:],'series':k,'hasOlder':len(rows)>limit,'readMs':round((time.perf_counter()-started)*1000,2)},x)
        rows=repo.bulk_read(k,lo,hi,20001)
        if len(rows)>20000:raise ValueError('More than 20000 bars; narrow the time range')
        validate_page(rows,lo,hi,20000)
        return chart_response({'rows':rows,'series':k},x)
    if action=='fetch':
        p,s=inputs(x);tf=x.get('tf');lo=x.get('from');hi=x.get('to')
        if p not in LIVE or p not in repo.background.adapters:raise ValueError('Start server with authorized provider credentials first')
        if type(lo) is not int or type(hi) is not int or not 0<=lo<hi<=epoch()+60000:raise ValueError('Invalid date range')
        engine=repo.background
        if engine.interrupted() or engine.blocked:raise ValueError('Engine unavailable')
        if engine.disk.status()['state'] in ('low','unavailable'):raise ValueError('Disk reserve check blocked')
        lock=engine.provider_gates[p]
        if not lock.acquire(blocking=False):raise ValueError('Provider busy in background queue; try again')
        try:
            a=engine.adapters[p];qrepo=engine.q.repo;x=item(s,s,'configured','global',p)
            fs=[f for f in a.frames(x,lo,hi) if f['tf']==tf]
            if not fs:raise ValueError('Timeframe or history range unavailable')
            f=fs[0];end=f['hi'];start=max(f['lo'],end-f['span']+1)
            # Free plan bounds; no history or entitlement escalation.
            if p=='alpaca':start=max(start,1451606400000);end=min(end,epoch()-15*60000)
            if p=='eodhd':start=max(start,epoch()-365*D)
            if start>end:raise ValueError('No free-tier date range')
            try:rows,n,more,split=a.page(x,f,start,end,0)
            except ProviderError as e:raise ValueError('Provider rejected request'+(' (HTTP '+str(e.status)+')' if e.status else ' (network/response)')) from None
            if split or more:raise ValueError('Response may be truncated; choose shorter period')
            if not rows:raise ValueError('Source returned no bars in selected interval')
            m=meta(p,x,f)
            # Commit validated observations only; never mark the requested range as complete.
            if engine.interrupted():raise ValueError('Engine restarted during request; retry')
            with qrepo.connect() as c:
                repo.lock(c);repo.bulk_groups(c,[dict(meta=m,rows=rows,covered=None,completed=False)])
            return {'series':series(m),'rows':rows,'requestedFrom':start,'requestedTo':end,'partial':start>lo or end<hi}
        finally:lock.release()
    raise ValueError('Unknown chart action')
