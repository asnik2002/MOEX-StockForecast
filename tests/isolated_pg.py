"""Real SQL integration in a newly initialized disposable cluster; never service 5432."""
import argparse,os,secrets,socket,subprocess,tempfile,time,sys,pathlib
from datetime import datetime,timezone
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from tools.common import *
from repository445 import ArchiveFileGapRepository
from repository453 import GuardedEngineRepository
from repository456 import PolicyRepository
from backup456 import backup,verify,restore
from model import key,batch
def main():
    import psycopg
    from psycopg import sql
    p=argparse.ArgumentParser();p.add_argument('--bin',type=Path,default=BIN);a=p.parse_args()
    def exe(n):return str(a.bin/(n+('.exe' if os.name=='nt' else '')))
    for n in ('initdb','postgres','pg_ctl','pg_dump','pg_restore'):need(Path(exe(n)).is_file(),n+' missing')
    os.environ['PATH']=str(a.bin)+os.pathsep+os.environ.get('PATH','')
    # A port is assigned by the OS, then verified against the cluster data directory.
    with socket.socket() as s:
        s.bind((HOST,0));port=s.getsockname()[1]
    need(port!=PORT,'Refusing service port')
    with tempfile.TemporaryDirectory(prefix='moex474-isolated-') as d:
        d=Path(d);data=d/'data';pw=secrets.token_urlsafe(32);rp=secrets.token_urlsafe(32)
        pwfile=d/'initpw';pwfile.write_text(pw+'\n',encoding='utf8')
        try:subprocess.run([exe('initdb'),'-D',str(data),'-U',OWNER,'--auth-host=scram-sha-256','--auth-local=scram-sha-256','--no-locale','-E','UTF8','--pwfile='+str(pwfile)],check=True)
        finally:pwfile.unlink(missing_ok=True)
        admin=dsn(OWNER,pw,'postgres',port)
        src=dsn(OWNER,pw,DB,port);rt=dsn(RUNTIME,rp,DB,port)
        target='moex456_test_restore_474'
        with (d/'postgres.log').open('w+',encoding='utf8') as log:
            proc=subprocess.Popen([exe('postgres'),'-D',str(data),'-c','listen_addresses=127.0.0.1','-c','unix_socket_directories=','-p',str(port)],stdout=log,stderr=subprocess.STDOUT)
            try:
                for _ in range(100):
                    need(proc.poll() is None,'Isolated postgres exited; inspect initdb and configuration')
                    try:
                        with psycopg.connect(admin,connect_timeout=1) as c:
                            actual=Path(c.execute('SHOW data_directory').fetchone()[0]).resolve()
                            need(actual==data.resolve(),'Temporary cluster identity mismatch')
                        break
                    except psycopg.OperationalError:time.sleep(.15)
                else:raise RuntimeError('Temporary PostgreSQL not ready')
                with psycopg.connect(admin,autocommit=True) as c:
                    need(c.info.server_version//10000==19,'Expected PostgreSQL 19')
                    # Test cluster owner is initdb superuser; runtime is strictly limited.
                    c.execute(sql.SQL('CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD {}').format(sql.Identifier(RUNTIME),sql.Literal(rp)))
                    for name in (DB,target,'moex476_test_restore_qa','moex477_test_restore_qa'):c.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
                def install(names):
                    with psycopg.connect(src,autocommit=True) as c:
                        for name in names:
                            c.execute((ROOT/'pgarchive'/name).read_text(encoding='utf8'),prepare=False)
                pos=MIGRATIONS.index('upgrade_448.sql')
                install(MIGRATIONS[:pos])
                r13=ArchiveFileGapRepository(rt);need(r13.health()['version']==13,'Schema 13 health failed')
                meta={'provider':'file','ticker':'QA474','group':'shares','board':'QA','variant':'a'*64,'interval':'D1'}
                row=dict(date='2024-01-02',open=100,high=110,low=95,close=105,board='QA',currency='RUB',unit='share',adjustment='unadjusted',venue='MOEX',retrievedAt='2024-01-03T00:00:00Z')
                raw={'meta':meta,'window':{'from':row['date'],'to':row['date']},'rows':[row],'at':1704240000000,'complete':True}
                r13.write([batch(raw)]);k=key(meta);need(r13.read(k)['rows'][0]['close']==105,'Schema 13 write/read failed')
                print('PASS SQL schema 13 + D1',flush=True)
                install(MIGRATIONS[pos:-2]);r15=GuardedEngineRepository(rt);health_ok(r15.health(),15);need(r15.read(k)['rows'][0]['close']==105,'Migration 15 lost data')
                print('PASS SQL schema 13 -> 15, data preserved',flush=True)
                install(MIGRATIONS[-2:]);r16=PolicyRepository(rt);health_ok(r16.health());need(r16.read(k)['rows'][0]['close']==105,'Migration 16 lost data')
                print('PASS SQL schema 15 -> 16, data preserved',flush=True)
                m2={**meta,'provider':'custom'};q=key(m2)
                data2={'schema':'moex-archive-v1','records':[{'kind':'series','key':q,'meta':m2,'rows':[{**row,'close':106}],'updatedAt':1704240000000}]}
                preview=r16.migrate_all(data2,True)
                need(not preview['committed'] and r16.read(q) is None,'Preview modified data')
                try:r16.migrate_all(data2,False,'0'*64)
                except ValueError:pass
                else:raise RuntimeError('Bad preview hash accepted')
                need(r16.migrate_all(data2,False,preview['sha256'])['committed'],'Import failed')
                need(r16.read(q)['rows'][0]['close']==106 and r16.read(k)['rows'][0]['close']==105,'Source isolation failed')
                print('PASS SQL migrate-all preview/hash/apply and source separation',flush=True)
                with psycopg.connect(rt) as c:
                    need(not c.execute("SELECT has_table_privilege(current_user,'moex416.revision','DELETE')").fetchone()[0],'Unsafe DELETE grant')
                f=d/'test.dump';show(backup(src,f));show(verify(f));show(restore(dsn(OWNER,pw,target,port),f,trusted_backup=True,confirm_database=target))
                print('PASS SQL backup/restore fingerprints')
                with psycopg.connect(src) as c:c.execute((ROOT/'downloader/schema.sql').read_text(encoding='utf8'),prepare=False)
                from queue_sql_fixture import test_queue
                test_queue(r16)
                from stability_sql_fixture import test_stability
                test_stability(r16)
                need(r16.read(k)['rows'][0]['close']==105,'Existing D1 lost after queue upgrade')
                from backup476 import backup as b76,verify as v76,restore as r76
                f76=d/'test476.dump';show(b76(src,f76));show(v76(f76))
                show(r76(dsn(OWNER,pw,'moex476_test_restore_qa',port),f76,trusted_backup=True,confirm_database='moex476_test_restore_qa'))
                print('PASS SQL schema 16 plus queue backup/restore fingerprints')
                with psycopg.connect(src) as c:c.execute((ROOT/'mt5archive/schema.sql').read_text(encoding='utf8'),prepare=False)
                from mt5_sql_fixture import test_mt5
                test_mt5(r16)
                need(r16.read(k)['rows'][0]['close']==105,'Existing D1 lost after MT5 migration')
                from backup477 import backup as b77,verify as v77,restore as r77
                f77=d/'test477.dump';show(b77(src,f77));show(v77(f77))
                show(r77(dsn(OWNER,pw,'moex477_test_restore_qa',port),f77,trusted_backup=True,confirm_database='moex477_test_restore_qa'))
                print('PASS SQL schema 16 plus HF1 plus MT5 backup/restore fingerprints')
                from parallel_sql_fixture import test_parallel
                test_parallel(r16)
                from chart_sql_fixture import test_chart
                test_chart(r16,src)

            finally:
                if proc.poll() is None:
                    subprocess.run([exe('pg_ctl'),'-D',str(data),'-m','fast','-w','-t','10','stop'],capture_output=True)
                    try:proc.wait(timeout=15)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
    print('PASS isolated SQL (not production acceptance)')
if __name__=='__main__':run(main)
