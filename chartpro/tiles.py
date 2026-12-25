"""Revision-fenced UTC daily aggregate tiles, RAM + optional existing SQL cache.
No persisted source rows are changed; calendars retain their separate reducer.
"""
from collections import OrderedDict
from contextlib import closing
import json,threading,time,math
from chartpro.aggregation import aggregate_intervals
from chartpro.cache import canonical,identity
DAY=86400000
MAX_TILES=16 # 20,000-minute UTC request spans at most 15 civil days
TILE_KIND={'kind':'utc-day-tile-v1'}

class TileRevisionUnavailable(Exception):
    pass

def tile_ranges(lo,hi):
    ranges=[]
    while lo<=hi:
        end=min(hi,(lo//DAY+1)*DAY-1)
        ranges.append((lo,end))
        lo=end+1
    if len(ranges)>MAX_TILES:raise ValueError('Too many aggregate tiles')
    return ranges

def missing_runs(ranges,missing):
    run=[]
    for i,r in enumerate(ranges):
        if i in missing:run.append(i)
        elif run:yield run;run=[]
    if run:yield run

def finite(v):
    try:return type(v) in (int,float) and math.isfinite(v)
    except OverflowError:return False

def valid_tile(value,a,b,minutes,revision):
    """Reject malformed persisted derived data, including impossible counts."""
    if not isinstance(value,dict) or set(value)!={'rows','sourceCount'}:return False
    rows=value['rows'];n=value['sourceCount'];step=minutes*60000
    if type(n) is not int or n<0 or not isinstance(rows,list) or len(rows)>1440//minutes+1:return False
    if (revision==0)!=(n==0):return False
    last=-1;count=0
    first=(a+59999)//60000*60000;end=b//60000*60000+60000
    for r in rows:
        if not isinstance(r,dict):return False
        t=r.get('t');c=r.get('count')
        if type(t) is not int or not a//step*step<=t<=b or t%step or t<=last or type(c) is not int:return False
        scoped=max(0,min(end,t+step)-max(first,t))//60000
        if not 1<=c<=scoped or r.get('expected')!=minutes or r.get('missing')!=minutes-c or r.get('complete') is not (c==minutes) or r.get('calendar')!='UTC':return False
        o,h,l,k=(r.get(x) for x in ('o','h','l','c'))
        if not all(finite(v) for v in (o,h,l,k)) or h<max(o,k) or l>min(o,k):return False
        v=r.get('v')
        if v is not None and (not finite(v) or v<0):return False
        last=t;count+=c
    return count==n

class TileCache:
    def __init__(self,repo,persistent=None,max_bytes=8*1024*1024,max_entries=256,recoverable_errors=()):
        self.repo=repo;self.persistent=persistent
        self.max_bytes=max_bytes;self.max_entries=max_entries;self.recoverable_errors=recoverable_errors
        self.lock=threading.Lock();self.ram=OrderedDict();self.bytes=0
        self.stats=dict(ramHits=0,sqlHits=0,misses=0,evictions=0,scannedMinutes=0,sqlFailures=0)
    def status(self):
        with self.lock:return {**self.stats,'entries':len(self.ram),'bytes':self.bytes}
    def inc(self,**kwargs):
        with self.lock:
            for k,v in kwargs.items():self.stats[k]+=v
    def get(self,key,rev):
        with self.lock:
            item=self.ram.get((key,rev))
            if item is not None:self.ram.move_to_end((key,rev));self.stats['ramHits']+=1
        return json.loads(item) if item is not None else None
    def put(self,key,rev,value):
        raw=canonical(value).encode()
        if len(raw)>self.max_bytes:return
        with self.lock:
            old=self.ram.pop((key,rev),None)
            if old is not None:self.bytes-=len(old)
            self.ram[(key,rev)]=raw;self.bytes+=len(raw)
            while self.bytes>self.max_bytes or len(self.ram)>self.max_entries:
                _,v=self.ram.popitem(last=False);self.bytes-=len(v);self.stats['evictions']+=1

    def aggregate(self,series,lo,hi,minutes,publication):
        from chartpro.service import validate_page
        started=time.perf_counter()
        aggregate_intervals([],minutes)
        if type(lo) is not int or type(hi) is not int or not 0<=lo<=hi<=2**53-1 or hi-lo>=20000*60000:raise ValueError('Invalid UTC tile range')
        ranges=tile_ranges(lo,hi)
        try:marker,revisions=self.repo.bulk_tile_revisions(series,lo,hi,publication)
        except self.recoverable_errors as e:
            self.inc(sqlFailures=1)
            raise TileRevisionUnavailable('Tile revision query unavailable') from e
        if type(marker) is not int or not 0<=marker<=2**53-1 or (publication is not None and marker!=publication):raise ValueError('Publication changed')
        if not isinstance(revisions,dict) or any(type(d) is not int or not lo//DAY<=d<=hi//DAY or type(v) is not int or not 0<v<=marker for d,v in revisions.items()):raise ValueError('Invalid tile revisions')
        keys=[(*identity(series,a,b,minutes,TILE_KIND),revisions.get(a//DAY,0)) for a,b in ranges]
        values={};ram_hits=sql_hits=scanned=0
        for i,(_,key,rev) in enumerate(keys):
            value=self.get(key,rev)
            if value is not None:values[i]=value;ram_hits+=1
        if self.persistent is not None:
            try:
                found=self.persistent.get_tiles([k for i,k in enumerate(keys) if i not in values])
            except self.persistent.recoverable_errors:
                self.inc(sqlFailures=1);found={}
            for i,(_,key,rev) in enumerate(keys):
                if i not in values and (key,rev) in found and valid_tile(found[key,rev],*ranges[i],minutes,rev):
                    values[i]=found[key,rev];self.put(key,rev,values[i]);sql_hits+=1
            self.inc(sqlHits=sql_hits)
        missing=set(range(len(ranges)))-values.keys()
        self.inc(misses=len(missing))
        writes=[]
        for run in missing_runs(ranges,missing):
            a,b=ranges[run[0]][0],ranges[run[-1]][1]
            cursor=a
            def stream():
                nonlocal cursor,scanned
                with closing(self.repo.bulk_aggregate_pages(series,a,b,marker)) as pages:
                    seen=False
                    for m,page in pages:
                        seen=True
                        if m!=marker or type(m) is not int:raise ValueError('Publication changed')
                        validate_page(page,cursor,b,2000,require_ohlc=True)
                        for r in page:
                            if r['t']%60000:raise ValueError('Unaligned M1 archive timestamp')
                            cursor=r['t']+1;scanned+=1
                            if scanned>20000:raise ValueError('Aggregate limit exceeded')
                            yield r
                    if not seen:raise ValueError('Missing aggregate publication')
            with closing(stream()) as records:rows=aggregate_intervals(records,minutes)
            by_day={}
            for r in rows:by_day.setdefault(r['t']//DAY,[]).append(r)
            for i in run:
                tile=by_day.get(ranges[i][0]//DAY,[])
                value={'rows':tile,'sourceCount':sum(r['count'] for r in tile)}
                slot,key,rev=keys[i]
                if not valid_tile(value,*ranges[i],minutes,rev):raise ValueError('Tile revision/observations mismatch')
                values[i]=value
                self.put(key,rev,value)
                writes.append((slot,key,rev,value))
        self.inc(scannedMinutes=scanned)
        if self.persistent is not None and writes:
            try:self.persistent.put_tiles(writes)
            except self.persistent.recoverable_errors:self.inc(sqlFailures=1)
        rows=[r for i in range(len(ranges)) for r in values[i]['rows']]
        count=sum(values[i]['sourceCount'] for i in range(len(ranges)))
        first=(lo+59999)//60000*60000;last=hi//60000*60000
        expected=max(0,(last-first)//60000+1)
        for row in rows:
            scoped=max(0,min(last+60000,row['t']+row['expected']*60000)-max(first,row['t']))//60000
            row.update(requestExpected=scoped,requestMissing=scoped-row['count'],requestComplete=scoped>0 and scoped==row['count'])
        return {'series':series,'publication':marker,'base':'M1','minutes':minutes,'calendar':'UTC','rows':rows,'sourceCount':count,
                'quality':{'expectedMinutes':expected,'observedMinutes':count,'missingMinutes':expected-count,'complete':expected>0 and count==expected,'scope':'requested-range'},
                'derivedCache':'hit' if not missing else 'partial' if ram_hits+sql_hits else 'miss',
                'tiles':{'total':len(ranges),'ramHits':ram_hits,'sqlHits':sql_hits,'misses':len(missing),'scannedMinutes':scanned},
                'readMs':round((time.perf_counter()-started)*1000,2)}
