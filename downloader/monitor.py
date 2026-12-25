"""Read-only, explicitly requested statistics. Exact counts may be expensive."""
def snapshot(repo,options):
    if options not in ({},{'exact':True}):raise ValueError('Invalid statistics options')
    with repo.connect() as c:
        c.execute('SET TRANSACTION READ ONLY')
        c.execute("SET LOCAL statement_timeout='15s'")
        size,limit,connections=c.execute("SELECT pg_database_size(current_database()),current_setting('max_connections')::int,(SELECT count(*) FROM pg_stat_activity WHERE backend_type='client backend')").fetchone()
        tables=c.execute("SELECT schemaname,relname,n_live_tup,pg_total_relation_size(relid) FROM pg_stat_user_tables WHERE schemaname IN ('moex417','moex476','moex477','moex478') ORDER BY 4 DESC").fetchall()
        result={'database_bytes':size,'connections':connections,'max_connections':limit,'tables':[dict(schema=a,table=b,estimated_rows=n,bytes=z) for a,b,n,z in tables]}
        if options:
            result['exact']={name:c.execute(sql).fetchone()[0] for name,sql in [('bar_revisions',"SELECT count(*) FROM moex417.event WHERE namespace='bulk/bars'"),('mt5_bars','SELECT count(*) FROM moex477.bar'),('mt5_ticks','SELECT count(*) FROM moex477.tick'),('global_raw_revisions','SELECT count(*) FROM moex478.observation')]}
        return result
