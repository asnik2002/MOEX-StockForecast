"""Explicit terminal path; discover public broker server name without account ID or credentials."""
import argparse,sys
from pathlib import Path
def main():
    p=argparse.ArgumentParser();p.add_argument('--terminal',required=True);a=p.parse_args()
    if not Path(a.terminal).is_file():raise RuntimeError('Terminal EXE not found')
    import MetaTrader5 as m
    if not m.initialize(a.terminal,timeout=30000):raise RuntimeError('MT5 initialize failed, code '+str(m.last_error()[0]))
    try:
        t=m.terminal_info();acc=m.account_info()
        if not t or not acc or not t.connected:raise RuntimeError('Open MT5 and sign in to the broker manually first')
        print('Company:',t.company)
        print('Server:',acc.server)
        print('Max bars:',t.maxbars)
        symbols=m.symbols_get()
        print('Symbols:',len(symbols) if symbols is not None else 'unavailable')
    finally:m.shutdown()
if __name__=='__main__':
    try:main()
    except Exception as e:
        print('BLOCKED:',str(e) if type(e) is RuntimeError else type(e).__name__,file=sys.stderr);sys.exit(1)
