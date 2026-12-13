"""Run the modular and legacy functional regression against the same compiled MASTER."""
from pathlib import Path
import concurrent.futures, json, re, subprocess, sys, hashlib
root=Path(__file__).resolve().parents[1]
subprocess.run([sys.executable,str(root/'tools/verify_checkpoint.py')],cwd=root,check=True)
subprocess.run([sys.executable,str(root/'qa_legacy/tests/csp_hash_check.py')],cwd=root,check=True)
logs=root/'reports/legacy_logs';logs.mkdir(exist_ok=True)
files=[p for p in sorted((root/'qa_legacy/tests').glob('*.cjs')) if 'benchmark' not in p.name]
def run(p):
    try:
        r=subprocess.run(['node','--test',str(p)],cwd=root,text=True,capture_output=True,timeout=180)
        code=r.returncode;log=r.stdout+r.stderr
    except subprocess.TimeoutExpired as e:
        code=124;log=str(e.stdout)+str(e.stderr)
    (logs/(p.stem+'.log')).write_text(log)
    def count(k):
        m=re.search(r'^# '+k+r' (\d+)',log,re.M);return int(m[1]) if m else None
    return dict(suite=p.name,exitCode=code,passed=count('pass'),failed=count('fail'),skipped=count('skipped'))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(run,files))
(root/'reports/LEGACY_REGRESSION.json').write_text(json.dumps(results,indent=2))
assert all(x['exitCode']==0 for x in results),results
print('MASTER legacy functional regression:',len(results),'suites;',sum(x['passed'] for x in results),'passed')
