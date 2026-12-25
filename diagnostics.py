"""Read-only diagnostics for the dedicated target."""
from tools.common import *
import platform,socket,shutil
def main():
    import psycopg
    from repository456 import PolicyRepository
    print('Python:',platform.python_version(),'psycopg:',psycopg.__version__)
    cli_path()
    for x in ('psql','pg_dump','pg_restore','initdb'):print(x,shutil.which(x) or 'NOT FOUND')
    cfg=dsn(RUNTIME,password('moex416_runtime password'))
    with psycopg.connect(cfg,connect_timeout=5) as c:
        with c.transaction():
            c.execute('SET TRANSACTION READ ONLY')
            info=c.execute("SELECT current_database(),current_user,current_setting('server_version'),inet_server_addr()::text,inet_server_port()").fetchone()
            print('DB / role / PostgreSQL / address / port:',info)
            need(info[0:2]==(DB,RUNTIME),'Unexpected target')
            need(c.info.server_version//10000==19,'Expected PostgreSQL 19')
            print('Archive tables:',c.execute("SELECT count(*) FROM pg_tables WHERE schemaname LIKE 'moex%'").fetchone()[0])
    repo=PolicyRepository(cfg);h=repo.health();health_ok(h);show(h)
    from dividends.service import check
    check(repo)
    with repo.connect() as c:
        print('Dividend observations:',c.execute('SELECT count(*) FROM moex479.event').fetchone()[0])
        print('Dividend jobs:',c.execute('SELECT provider,state,count(*) FROM moex479.job GROUP BY provider,state').fetchall())
    with socket.socket() as s:
        print('8786 occupied:',s.connect_ex((HOST,8786))==0)
    print('PASS: SQL health (read-only). Release Gate remains BLOCKED.')
if __name__=='__main__':run(main)
