"""Install official MT5 wheel in a private Windows CPython 3.14 x64 venv."""
import argparse,json,os,platform,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PROBE="import json,sys,platform,struct; print(json.dumps([sys.version_info[:2],platform.machine(),struct.calcsize('P'),sys.implementation.name,sys.executable]))"
def env_path():
    if not os.environ.get('LOCALAPPDATA'):raise RuntimeError('LOCALAPPDATA is missing')
    return Path(os.environ['LOCALAPPDATA'])/'MOEXStockForecast'/'mt5-py314'
def venv_python():return env_path()/'Scripts'/'python.exe'
def probe(cmd):
    r=subprocess.run([*cmd,'-c',PROBE],check=True,capture_output=True,text=True)
    version,machine,bits,impl,exe=json.loads(r.stdout.strip())
    if version!=[3,14] or bits!=8 or machine.upper() not in ('AMD64','X86_64') or impl!='cpython':
        raise RuntimeError('Expected CPython 3.14 Windows x64, NOT 3.15 or ARM64')
    return exe
def check(exe):
    probe([str(exe)])
    subprocess.run([str(exe),'-c',"import MetaTrader5 as mt5,psycopg,numpy; print('MT5',mt5.__version__,'psycopg',psycopg.__version__,'numpy',numpy.__version__); assert mt5.__version__=='5.0.6231' and psycopg.__version__=='3.3.10'"],check=True)
    subprocess.run([str(exe),'-m','pip','check'],check=True)
def main():
    p=argparse.ArgumentParser();p.add_argument('--python',help='Explicit path to installed Python 3.14 x64 python.exe');p.add_argument('--check',action='store_true');a=p.parse_args()
    if os.name!='nt':raise RuntimeError('Official MT5 sidecar requires Windows')
    exe=venv_python()
    if not a.check:
        if exe.is_file():probe([str(exe)])
        else:
            if env_path().exists():raise RuntimeError('Incomplete environment exists; inspect it before reusing (no automatic deletion)')
            try:base=probe([a.python] if a.python else ['py','-3.14'])
            except (OSError,subprocess.CalledProcessError):
                raise RuntimeError('Install CPython 3.14 x64 first: py install 3.14, or use python.org Windows installer. Then retry.')
            subprocess.run([base,'-m','venv',str(env_path())],check=True)
            probe([str(exe)])
        # Use configured pip index/policy; never disable TLS or alter the main Python.
        cmd=[str(exe),'-m','pip','install','--only-binary=:all:','-r',str(ROOT/'requirements-mt5.txt')]
        subprocess.run([*cmd,'--dry-run'],check=True)
        subprocess.run(cmd,check=True)
    if not exe.is_file():raise RuntimeError('Run python mt5_setup_hf1.py first')
    check(exe)
    print('PASS sidecar packages (not a live broker check):',exe)
if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,subprocess.CalledProcessError) as e:
        print('BLOCKED:',str(e) if isinstance(e,RuntimeError) else type(e).__name__,file=sys.stderr);sys.exit(1)
