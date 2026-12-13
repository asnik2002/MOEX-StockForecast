"""Full local MASTER 040 verification. Does not assert live API or native Windows acceptance."""
from pathlib import Path
import subprocess,sys,json,concurrent.futures,re
root=Path(__file__).resolve().parents[1]
def run(cmd,timeout=300):
 r=subprocess.run(cmd,cwd=root,text=True,capture_output=True,timeout=timeout)
 if r.returncode:raise SystemExit('FAILED: '+' '.join(map(str,cmd))+'\n'+(r.stdout+r.stderr)[-8000:])
 return r.stdout+r.stderr
run([sys.executable,'tools/verify_checkpoint.py'])
run([sys.executable,'qa_legacy/tests/csp_hash_check.py'])
run([sys.executable,'tools/coverage_gate_040.py'])
run([sys.executable,'tests/browser_entitlement_040.py'])
files=[p for p in sorted((root/'qa_legacy/tests').glob('*.cjs')) if 'benchmark' not in p.name]
def legacy(p):
 r=subprocess.run(['node','--test',str(p)],cwd=root,text=True,capture_output=True,timeout=180)
 log=r.stdout+r.stderr
 m=re.search(r'^# pass (\d+)\n# fail (\d+)',log,re.M)
 return {'suite':p.name,'exitCode':r.returncode,'passed':int(m.group(1)) if m else None,'failed':int(m.group(2)) if m else None}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(legacy,files))
if any(x['exitCode'] for x in results):raise SystemExit(json.dumps(results,indent=2))
(root/'reports'/'LEGACY_REGRESSION_040.json').write_text(json.dumps(results,indent=2)+'\n')
print('MASTER 040 QA PASS:',len(list((root/'tests').glob('*.cjs'))),'Node test files;',len(files),'legacy suites;',sum(x['passed'] or 0 for x in results),'legacy checks')
