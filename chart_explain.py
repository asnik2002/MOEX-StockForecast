"""Read-only chart query plan, no ANALYZE, no index creation."""
from tools.common import *
def main():
    import psycopg
    from extended_model import series_parts
    series=input('Exact archive series key: ').strip(); series_parts(series)
    lo=int(input('From epoch ms: ')); hi=int(input('To epoch ms: '))
    need(0<=lo<=hi,'Invalid range')
    with psycopg.connect(dsn(RUNTIME,password('Runtime password')),connect_timeout=5) as c:
        c.execute('SET TRANSACTION READ ONLY')
        c.execute("SET LOCAL statement_timeout='5s'")
        c.execute("SET LOCAL lock_timeout='1s'")
        need(c.execute('SELECT current_database(),current_user').fetchone()==(DB,RUNTIME),'Unexpected target')
        plan=c.execute('''EXPLAIN (FORMAT JSON) SELECT payload_text,digest FROM (
          SELECT DISTINCT ON(market_ms) market_ms,payload_text,digest FROM moex417.event
          WHERE namespace='bulk/bars' AND series=%s AND market_ms BETWEEN %s AND %s
          ORDER BY market_ms DESC,publication DESC LIMIT %s
          ) AS recent ORDER BY market_ms''',(series,lo,hi,501)).fetchone()[0]
        marker=c.execute('SELECT coalesce(max(id),0) FROM moex417.publication').fetchone()[0]
        fenced=c.execute("""EXPLAIN (FORMAT JSON) SELECT DISTINCT ON(market_ms) payload_text,digest FROM moex417.event
          WHERE namespace='bulk/bars' AND series=%s AND market_ms BETWEEN %s AND %s AND publication<=%s
          ORDER BY market_ms,publication DESC LIMIT %s""",(series,lo,hi,marker,2001)).fetchone()[0]
        show({'mode':'estimated plan only; no ANALYZE','plan':plan,'fencedForward':fenced,'publication':marker})
if __name__=='__main__':run(main)
