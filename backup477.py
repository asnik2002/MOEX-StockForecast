"""Use schema 16 + queue 1 + MT5 schema 1 fingerprinted backup; never restore into working DB."""
from tools.common import *
import argparse
from backup477 import backup,verify,restore,TARGET
def main():
    import psycopg
    from psycopg import sql
    p=argparse.ArgumentParser();p.add_argument('operation',choices=['backup','verify','restore-test']);p.add_argument('path');p.add_argument('--database');a=p.parse_args()
    cli_path()
    if a.operation=='verify':show(verify(a.path));return
    if a.operation=='backup':
        d=dsn(OWNER,password('moex_owner password'))
        with psycopg.connect(d) as c:need(c.execute("SELECT to_regclass('moex478.version')").fetchone()[0] is None,'Use backup478.py after global upgrade')
        show(backup(d,a.path));return
    db=a.database or ''
    need(TARGET.fullmatch(db),'Use a fresh moex477_test_restore_<name> database name')
    show(verify(a.path))
    need(input('Type RESTORE '+db+' (trusted local archive): ')=='RESTORE '+db,'Cancelled')
    own=password('moex_owner password')
    with psycopg.connect(dsn('postgres',password('postgres administrator password'),'postgres'),autocommit=True,connect_timeout=5) as c:
        need(not c.execute('SELECT 1 FROM pg_database WHERE datname=%s',(db,)).fetchone(),'Restore database already exists')
        c.execute(sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8' TEMPLATE template0").format(sql.Identifier(db),sql.Identifier(OWNER)))
        c.execute(sql.SQL('REVOKE ALL ON DATABASE {} FROM PUBLIC').format(sql.Identifier(db)))
    show(restore(dsn(OWNER,own,db),a.path,trusted_backup=True,confirm_database=db))
if __name__=='__main__':run(main)
