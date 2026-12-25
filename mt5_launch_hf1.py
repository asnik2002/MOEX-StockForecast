"""Run only allowed read-only MT5 tools with the isolated interpreter."""
import sys,subprocess
from mt5_setup_hf1 import ROOT,venv_python,probe
def main():
    args=sys.argv[1:]
    if not args or args[0] not in ('probe','worker'):
        print('Usage: python mt5_launch_hf1.py probe|worker --terminal PATH [worker options]');return 2
    exe=venv_python()
    if not exe.is_file():print('BLOCKED: run python mt5_setup_hf1.py');return 1
    probe([str(exe)])
    script='mt5_probe_hf1.py' if args[0]=='probe' else 'mt5_worker.py'
    return subprocess.call([str(exe),str(ROOT/script),*args[1:]])
if __name__=='__main__':
    try:sys.exit(main())
    except (RuntimeError,OSError,subprocess.CalledProcessError) as e:
        print('BLOCKED:',str(e) if type(e) is RuntimeError else type(e).__name__);sys.exit(1)
