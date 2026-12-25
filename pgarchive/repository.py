from contextlib import nullcontext
import json
from model import canonical,digest,need,keymeta,stamp,MAX_ROWS,row

class Repository:
    def __init__(self,dsn):
        import psycopg
        self.connect=lambda: psycopg.connect(dsn,connect_timeout=5,options='-c statement_timeout=30000 -c lock_timeout=10000')
    def health(self):
        with self.connect() as c:
            v=c.execute('SELECT version FROM moex416.schema_version').fetchall()
            need(v==[(1,)],'wrong schema version')
            # Refuse privileged runtime, including owner via inherited grants.
            r=c.execute("""SELECT rolsuper,rolcreatedb,rolcreaterole,
             has_schema_privilege(current_user,'moex416','CREATE'),
             EXISTS(SELECT 1 FROM unnest(ARRAY['series','batch','revision','schema_version']) t
             WHERE has_table_privilege(current_user,'moex416.'||t,'UPDATE,DELETE,TRUNCATE'))
             FROM pg_roles WHERE rolname=current_user""").fetchone()
            need(r and not any(r),'runtime role too privileged')
        return {'version':1,'storage':'PostgreSQL'}
    def write(self,batches,preview=False,connection=None):
        results=[]
        with (nullcontext(connection) if connection is not None else self.connect()) as c:
            c.execute('SELECT pg_advisory_xact_lock(417,417)')
            for k in sorted({b['key'] for b in batches}):
                c.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,416))',(k,))
            for b in batches:
                k=b['key']; h=digest(b); w=b['window']; dims=b['dimensions']
                prev=c.execute('SELECT dimensions FROM moex416.batch WHERE series_key=%s AND dimensions IS NOT NULL LIMIT 1',(k,)).fetchone()
                need(not prev or dims is None or prev[0]==dims,'quote dimensions changed; explicit separate variant required')
                old=c.execute('SELECT id,row_count FROM moex416.batch WHERE series_key=%s AND digest=%s',(k,h)).fetchone()
                if old:
                    hashes=c.execute('SELECT row_hash,payload FROM moex416.revision WHERE batch_id=%s ORDER BY market_day',(old[0],)).fetchall()
                    need([x[0] for x in hashes]==[digest(x) for x in b['rows']] and all(digest(row(payload,b['meta']))==hash_value for hash_value,payload in hashes) and old[1]==len(hashes),'existing batch reconciliation failed')
                    results.append({'key':k,'digest':h,'rows':old[1],'status':'duplicate'});continue
                if preview:
                    results.append({'key':k,'digest':h,'rows':len(b['rows']),'status':'ready'});continue
                c.execute('INSERT INTO moex416.series(key,meta) VALUES(%s,%s::jsonb) ON CONFLICT DO NOTHING',(k,canonical(b['meta'])))
                bid=c.execute('''INSERT INTO moex416.batch(series_key,digest,from_day,to_day,attempted_ms,confirmed,migration,quality,dimensions,row_count)
                  VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s) RETURNING id''',
                  (k,h,w['from'],w['to'],b['at'],b['complete'],b['migration'],canonical(b['quality']),canonical(dims) if dims else None,len(b['rows']))).fetchone()[0]
                with c.cursor() as cur:
                    cur.executemany('''INSERT INTO moex416.revision(batch_id,series_key,market_day,retrieved_at,row_hash,payload)
                        VALUES(%s,%s,%s,%s,%s,%s::jsonb)''',[(bid,k,r['date'],r['retrievedAt'],digest(r),canonical(r)) for r in b['rows']])
                hashes=c.execute('SELECT row_hash,payload FROM moex416.revision WHERE batch_id=%s ORDER BY market_day',(bid,)).fetchall()
                need([x[0] for x in hashes]==[digest(x) for x in b['rows']] and all(digest(row(payload,b['meta']))==hash_value for hash_value,payload in hashes),'insert reconciliation failed')
                results.append({'key':k,'digest':h,'rows':len(hashes),'status':'inserted'})
        return results
    def read(self,k,asof=None,publication=None):
        m=keymeta(k)
        if asof: asof=stamp(asof)
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            cutoff=asof or ('infinity' if publication is not None else c.execute('SELECT clock_timestamp()').fetchone()[0])
            pub=publication if publication is not None else c.execute('SELECT coalesce(max(id),0) FROM moex417.publication').fetchone()[0]
            if not c.execute('SELECT 1 FROM moex416.batch WHERE series_key=%s AND known_at<=%s AND publication<=%s LIMIT 1',(k,cutoff,pub)).fetchone(): return None
            rows=c.execute('''SELECT DISTINCT ON(r.market_day) r.payload FROM moex416.revision r JOIN moex416.batch b ON b.id=r.batch_id
             WHERE r.series_key=%s AND b.known_at<=%s AND b.publication<=%s ORDER BY r.market_day,r.retrieved_at DESC,r.batch_id DESC LIMIT %s''',(k,cutoff,pub,MAX_ROWS+1)).fetchall()
            need(len(rows)<=MAX_ROWS,'series exceeds D1 read limit')
            attempts=c.execute('''SELECT from_day::text,to_day::text,attempted_ms,confirmed,row_count,quality FROM moex416.batch
             WHERE series_key=%s AND NOT migration AND known_at<=%s AND publication<=%s ORDER BY attempted_ms DESC,id DESC LIMIT 32''',(k,cutoff,pub)).fetchall()
            windows=c.execute('''SELECT from_day::text,to_day::text FROM moex416.batch WHERE series_key=%s AND confirmed AND known_at<=%s AND publication<=%s
             GROUP BY from_day,to_day ORDER BY from_day,to_day LIMIT 5001''',(k,cutoff,pub)).fetchall()
            need(len(windows)<=5000,'coverage window limit')
            stats=c.execute('SELECT max(attempted_ms),max(to_day)::text FROM moex416.batch WHERE series_key=%s AND known_at<=%s AND publication<=%s',(k,cutoff,pub)).fetchone()
            # Migration is not a verified network attempt and cannot suppress retries.
            freshness=max((x[2] for x in attempts),default=0)
            return {'key':k,'kind':'series','meta':m,'rows':[x[0] for x in rows],'checked':[],
                'confirmed':[{'from':a,'to':b} for a,b in windows],
                'attempts':[{'from':a,'to':b,'at':t,'complete':complete,'accepted':n,'rejected':0,'quality':q} for a,b,t,complete,n,q in reversed(attempts)],
                'checkedAt':freshness,'updatedAt':stats[0],'latestRequestedTo':stats[1],'revisionCount':0}
    def catalog(self):
        with self.connect() as c:
            out=c.execute('''SELECT s.key,s.meta,count(DISTINCT r.market_day),max(b.attempted_ms)
              FROM moex416.series s JOIN moex416.batch b ON b.series_key=s.key
              LEFT JOIN moex416.revision r ON r.batch_id=b.id GROUP BY s.key,s.meta ORDER BY s.key LIMIT 10001''').fetchall()
            need(len(out)<=10000,'catalog limit')
            return [{'key':k,'meta':m,'kind':'series','count':n,'updatedAt':t} for k,m,n,t in out]
    def revisions(self,k,d,limit=100,after=0):
        from model import day
        keymeta(k); d=day(d);need(type(limit) is int and 1<=limit<=500 and type(after) is int and after>=0,'invalid page')
        with self.connect() as c:
            out=c.execute('''SELECT r.batch_id,b.known_at::text,r.row_hash,r.payload,b.migration FROM moex416.revision r JOIN moex416.batch b ON b.id=r.batch_id
              WHERE r.series_key=%s AND r.market_day=%s AND r.batch_id>%s ORDER BY r.batch_id LIMIT %s''',(k,d,after,limit)).fetchall()
            return [{'id':i,'knownAt':t,'sha256':h,'row':p,'migration':m} for i,t,h,p,m in out]
