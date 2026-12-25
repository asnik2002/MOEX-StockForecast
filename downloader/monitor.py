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
        # Planner estimates and maintenance diagnostics are inexpensive compared
        # with counting every historical revision or queue row.
        health=c.execute("""SELECT relname,n_live_tup,n_dead_tup,
            last_autovacuum,last_autoanalyze,n_mod_since_analyze
            FROM pg_stat_user_tables WHERE schemaname='moex476'
            AND relname IN ('task','run','coverage') ORDER BY relname""").fetchall()
        result['queue_maintenance']=[
            dict(table=name,estimated_live=live,estimated_dead=dead,
                 dead_pct=round(100*dead/max(1,live+dead),2),
                 last_autovacuum=vac.isoformat() if vac else None,
                 last_autoanalyze=ana.isoformat() if ana else None,
                 modifications_since_analyze=modified)
            for name,live,dead,vac,ana,modified in health]
        indexes=c.execute("""SELECT relname,indexrelname,idx_scan,
            idx_tup_read,idx_tup_fetch,pg_relation_size(indexrelid)
            FROM pg_stat_user_indexes WHERE schemaname='moex476'
            ORDER BY relname,indexrelname""").fetchall()
        result['queue_indexes']=[
            dict(table=table,index=index,scans=scans,tuples_read=read,
                 tuples_fetched=fetched,bytes=size)
            for table,index,scans,read,fetched,size in indexes]
        activity=c.execute("""SELECT count(*) FILTER (WHERE wait_event_type='Lock'),
            count(*) FILTER (WHERE state='idle in transaction'),
            count(*) FILTER (WHERE xact_start<now()-interval '60 seconds'),
            coalesce(max(extract(epoch FROM now()-xact_start)),0)
            FROM pg_stat_activity WHERE datname=current_database()
            AND backend_type='client backend' AND pid<>pg_backend_pid()""").fetchone()
        result['database_activity']=dict(lock_waiters=activity[0],
            idle_in_transaction=activity[1],transactions_over_60s=activity[2],
            oldest_transaction_seconds=round(float(activity[3]),2))
        recommendations=[]
        for row in result['queue_maintenance']:
            if row['estimated_dead']>=10000 and row['dead_pct']>=20:
                recommendations.append(dict(code='QUEUE_DEAD_TUPLES',table=row['table'],
                    severity='warning',action='Review autovacuum settings and recent maintenance; do not run VACUUM FULL automatically.'))
            if row['modifications_since_analyze']>=max(10000,row['estimated_live']*0.2):
                recommendations.append(dict(code='QUEUE_ANALYZE',table=row['table'],
                    severity='info',action='Review planner statistics and consider ANALYZE during maintenance.'))
        if result['database_activity']['lock_waiters']:
            recommendations.append(dict(code='DB_LOCK_WAIT',severity='warning',
                action='Inspect blocking transactions before changing worker concurrency.'))
        if result['database_activity']['idle_in_transaction']:
            recommendations.append(dict(code='DB_IDLE_TRANSACTION',severity='warning',
                action='Inspect idle transactions and connection lifecycle.'))
        result['recommendations']=recommendations
        result['diagnostics_note']='Estimated statistics and point-in-time activity; advisory only, no maintenance executed.'
        return result
