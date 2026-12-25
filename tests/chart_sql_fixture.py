"""Run only on temporary PostgreSQL 19 cluster from isolated_pg.py."""
from chartpro.cache import AggregateCache
from chartpro.service import chart_action
from downloader.providers import item,meta,series,frame
from tools.common import need,ROOT
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
import json
def test_chart(repo,owner_dsn):
    import psycopg
    with psycopg.connect(owner_dsn) as c:
        need(c.info.server_version//10000==19,'Expected PostgreSQL 19')
        # The isolated harness has already verified temporary cluster identity.
        c.execute((ROOT/'chartpro/cache_schema.sql').read_text(),prepare=False)
    cache=AggregateCache(repo);cache.check();repo.chart_aggregate_cache=cache
    lo=1704204000000;hi=lo+60000*1999
    instrument=item('QA482','QA482','QA','shares','stock')
    m=meta('moex',instrument,frame('M1','1',60000,lo,hi,'synthetic'))
    key=series(m)
    rows=[dict(t=lo+i*60000,o=100,h=101,l=99,c=100,v=2) for i in range(2000)]
    with repo.connect() as c:
        repo.lock(c);repo.bulk_groups(c,[dict(meta=m,rows=rows,covered=None,completed=False)])
    x=dict(provider='moex',symbol='QA482',series=key,minutes=5,**{'from':lo,'to':hi})
    t=perf_counter();first=chart_action(repo,'aggregate',x);cold=(perf_counter()-t)*1000
    t=perf_counter();second=chart_action(repo,'aggregate',x);warm=(perf_counter()-t)*1000
    need(first['derivedCache']=='miss' and second['derivedCache']=='hit','cache miss/hit')
    need(first['rows']==second['rows'] and first['sourceCount']==2000,'cache values')
    old=first['publication']
    other=meta('moex',item('QA482OTHER','QA482OTHER','QA','shares','stock'),frame('M1','1',60000,lo,hi,'synthetic'))
    with repo.connect() as c:
        repo.lock(c);repo.bulk_groups(c,[dict(meta=other,rows=rows[:1],covered=None,completed=False)])
    unaffected=chart_action(repo,'aggregate',x)
    need(unaffected['publication']>old and unaffected['derivedCache']=='hit','unrelated revision invalidated cache')
    with repo.connect() as c:
        repo.lock(c);repo.bulk_groups(c,[dict(meta=m,rows=[{**rows[0],'c':101}],covered=None,completed=False)])
    latest=chart_action(repo,'aggregate',x)
    need(latest['publication']>old and latest['derivedCache']=='miss','revision invalidation')
    # Older snapshot may be replayed but not overwrite a newer publication's slot.
    replay=chart_action(repo,'aggregate',{**x,'publication':old})
    need(replay['rows']==first['rows'],'publication replay')
    need(chart_action(repo,'aggregate',x)['derivedCache']=='hit','old replay displaced latest slot')
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(lambda _:chart_action(repo,'aggregate',x),range(6)))
    need(all(r['rows']==latest['rows'] for r in results),'concurrent cache result')
    with repo.connect() as c:
        c.execute('SET TRANSACTION READ ONLY')
        c.execute("SET LOCAL statement_timeout='15s'")
        plan=c.execute("""EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) SELECT DISTINCT ON(market_ms) payload_text,digest
            FROM moex417.event WHERE namespace='bulk/bars' AND series=%s AND market_ms BETWEEN %s AND %s AND publication<=%s
            ORDER BY market_ms,publication DESC LIMIT 20001""",(key,lo,hi,latest['publication'])).fetchone()[0]
    print(json.dumps({'fixture':'synthetic 2000 M1 bars','coldMs':cold,'warmMs':warm,'plan':plan},default=str))
    # Preview 37: new path, same isolated database with multiple revisions.
    from chartpro.tiles import TileCache
    tiles=TileCache(repo,cache,recoverable_errors=(psycopg.Error,))
    repo.chart_tile_cache=tiles
    cold=chart_action(repo,'aggregate',x)
    warm=chart_action(repo,'aggregate',x)
    need(cold['rows']==latest['rows'] and warm['rows']==cold['rows'],'tile equivalence')
    need(warm['tiles']['scannedMinutes']==0,'warm tile payload scan')
    before=cold['publication']
    with repo.connect() as c:
        repo.lock(c);repo.bulk_groups(c,[dict(meta=m,rows=[{**rows[0],'c':99}],covered=None,completed=False)])
    changed=chart_action(repo,'aggregate',x)
    need(changed['derivedCache']=='partial' and 0<changed['tiles']['scannedMinutes']<2000,'tile incremental revision')
    need(chart_action(repo,'aggregate',{**x,'publication':before})['rows']==cold['rows'],'tile replay mismatch')
    need(repo.bulk_read_latest(key,lo,hi,37)==repo.bulk_read(key,lo,hi,2001)[-37:],'latest window mismatch')
    fresh=TileCache(repo,cache,recoverable_errors=(psycopg.Error,));repo.chart_tile_cache=fresh
    loaded=chart_action(repo,'aggregate',x)
    need(loaded['rows']==changed['rows'],'persistent tiles after restart')
    print(json.dumps({'fixture':'Preview37 tile cache','cold':cold['tiles'],'warm':warm['tiles'],'changed':changed['tiles'],'restart':loaded['tiles']}))
    # Preview38: two synthetic trading days, one source, same actual SQL cursor.
    from chartpro.calendar_tiles import aggregate_calendar_tiles
    from chartpro.aggregation import aggregate_trading_days
    days=[dict(date='2024-01-02',intervals=[[lo,lo+1000*60000]]),
          dict(date='2024-01-03',intervals=[[lo+1000*60000,hi+60000]])]
    def calendar(period='D1',publication=None):
        return aggregate_calendar_tiles(fresh,key,lo,hi,days,period,publication,20000)
    a=calendar();b=calendar('W1')
    need(a[1:3]==aggregate_trading_days(repo.bulk_read(key,lo,hi,2001),days,lo,hi),'calendar day parity')
    need(b[-1]['tiles']['scannedMinutes']==0,'weekly calendar reuse')
    with repo.connect() as c:
        repo.lock(c);repo.bulk_groups(c,[dict(meta=m,rows=[{**rows[1000],'c':101}],covered=None,completed=False)])
    d=calendar('MN1')
    need(d[-1]['tiles']['scannedMinutes']==1000,'only revised trading day recalculated')
    need(calendar(publication=a[0])[1]==a[1],'calendar historical replay')
    with ThreadPoolExecutor(max_workers=3) as pool:
        values=list(pool.map(lambda _:calendar('MN1'),range(6)))
    need(all(v[1:5]==d[1:5] for v in values),'concurrent calendar tile result')
    with repo.connect() as c:
        c.execute('SET TRANSACTION READ ONLY')
        c.execute("SET LOCAL statement_timeout='15s'")
        plan=c.execute("""EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON)
            SELECT q.i,coalesce(r.rev,0)
            FROM jsonb_to_recordset(%s::jsonb) AS q(i int,a bigint,b bigint)
            CROSS JOIN LATERAL (SELECT max(publication) AS rev FROM moex417.event
                WHERE namespace='bulk/bars' AND series=%s AND market_ms BETWEEN q.a AND q.b
                AND publication<=%s) r ORDER BY q.i""",
            (json.dumps([dict(i=0,a=lo,b=lo+1000*60000-1),dict(i=1,a=lo+1000*60000,b=hi)]),key,d[0])).fetchone()[0]
    print(json.dumps({'fixture':'Preview38 calendar cache','cold':a[-1],'weekly':b[-1],'corrected':d[-1],'plan':plan},default=str))
    del repo.chart_tile_cache
    del repo.chart_aggregate_cache
