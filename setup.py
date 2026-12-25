"""One-time install into a NEW dedicated database on the local PostgreSQL 19 service."""
from tools.common import *
import psycopg
from psycopg import sql
def main():
    from repository456 import PolicyRepository
    print(f'NEW database only: {DB}; roles: {OWNER}, {RUNTIME}; host {HOST}:{PORT}')
    print('Existing database and existing roles cause a hard stop. No DROP, no ALTER of existing objects.')
    need(input('Type CREATE '+DB+' to proceed: ')=='CREATE '+DB,'Cancelled before changes')
    adm=password('Existing postgres administrator password')
    own=password('NEW moex_owner password',True)
    rt=password('NEW moex416_runtime password',True)
    need(len({adm,own,rt})==3,'Use different passwords')
    admin_dsn=dsn('postgres',adm,'postgres')
    with psycopg.connect(admin_dsn,autocommit=True,connect_timeout=5) as c:
        need(c.info.server_version//10000==19,'Expected PostgreSQL major 19')
        # Serialize concurrent invocations of THIS installer, no changes to other databases.
        need(c.execute('SELECT pg_try_advisory_lock(474,8786)').fetchone()[0],'Another MOEX installation is running')
        try:
            need(not c.execute('SELECT 1 FROM pg_database WHERE datname=%s',(DB,)).fetchone(),'Target DB exists; do not rerun setup. Use diagnostics.')
            need(not c.execute('SELECT 1 FROM pg_roles WHERE rolname=ANY(%s)',([OWNER,RUNTIME],)).fetchone(),'A target role already exists. Stop; consult administrator.')
            for role,pw in ((OWNER,own),(RUNTIME,rt)):
                c.execute(sql.SQL('CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD {}').format(sql.Identifier(role),sql.Literal(pw)))
            c.execute(sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0").format(sql.Identifier(DB),sql.Identifier(OWNER)))
            c.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(DB)))
            c.execute(sql.SQL('GRANT CONNECT ON DATABASE {} TO {}').format(sql.Identifier(DB),sql.Identifier(RUNTIME)))
            with psycopg.connect(dsn(OWNER,own),autocommit=True,connect_timeout=5) as o:
                need(o.execute('SELECT current_database(), current_user').fetchone()==(DB,OWNER),'Database identity mismatch')
                o.execute('REVOKE ALL ON SCHEMA public FROM PUBLIC')
                for name in MIGRATIONS:
                    print('Apply '+name,flush=True)
                    o.execute((ROOT/'pgarchive'/name).read_text(encoding='utf8'),prepare=False)
            health_ok(PolicyRepository(dsn(RUNTIME,rt)).health())
        finally:
            c.execute('SELECT pg_advisory_unlock(474,8786)')
    print('PASS: schema 16 + runtime health. Next: python upgrade476.py, then python upgrade477.py, then upgrade478.py with verified backup, then backup478.py and upgrade479.py; see UPDATE_479_DIVIDENDS_RU.md')
if __name__=='__main__':run(main)
