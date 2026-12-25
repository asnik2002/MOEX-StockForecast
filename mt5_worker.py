"""One process per installed MT5 terminal, explicitly selected broker server; market data only."""
from tools.common import *
import argparse,time
from repository456 import PolicyRepository
from mt5archive.adapter import MT5,date_ms,D
from mt5archive import store
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--terminal',required=True,help='Full path to installed terminal64.exe')
    p.add_argument('--server',required=True,help='Exact currently logged-in broker server name')
    p.add_argument('--label',required=True,help='Stable broker label, e.g. finamfx or alfaforex')
    g=p.add_mutually_exclusive_group(required=True)
    for x in ('check','new','resume','retry'):g.add_argument('--'+x,action='store_true')
    p.add_argument('--from',dest='start',default='1970-01-01');p.add_argument('--to');p.add_argument('--bars-only',action='store_true')
    a=p.parse_args();need(Path(a.terminal).is_file(),'Terminal executable not found')
    need(1<=len(a.label)<=80 and 1<=len(a.server)<=160,'Invalid label/server')
    try:import MetaTrader5 as mt5
    except ImportError:raise RuntimeError('Official MetaTrader5 wheel missing; use separate Python 3.14 x64, see MT5_SETUP_RU.md')
    adapter=MT5(mt5,a.terminal,a.server,a.label).connect()
    try:
        print('MT5 connected:',adapter.label,adapter.server,adapter.company,'Max bars:',adapter.maxbars,flush=True)
        if a.check:print('Symbols available:',len(adapter.symbols()));return
        repo=PolicyRepository(dsn(RUNTIME,password('Existing moex416_runtime password')));health_ok(repo.health());store.check(repo)
        lease=repo.connect();lease.autocommit=True
        try:
            need(lease.execute('SELECT pg_try_advisory_lock(hashtextextended(%s,477))',(adapter.source,)).fetchone()[0],'Worker for this source already running')
            store.register(repo,adapter)
            if a.new:
                store.recover(repo,adapter.source,False)
                lo=date_ms(a.start);hi=min(int(time.time()*1000),date_ms(a.to)+D-1 if a.to else int(time.time()*1000))
                need(0<=lo<=hi,'Invalid UTC range')
                need(input('Type START HISTORY: ')=='START HISTORY','Cancelled')
                rid=store.start(repo,adapter,lo,hi,not a.bars_only)
            elif a.resume:rid=store.recover(repo,adapter.source,True)
            else:rid=store.retry(repo,adapter.source)
            print('MT5 queue:',rid,'Ctrl+C pauses safely',flush=True)
            try:store.Worker(repo,adapter,rid).run()
            finally:store.pause(repo,adapter.source)
        finally:lease.close()
    finally:adapter.close()
if __name__=='__main__':run(main)
