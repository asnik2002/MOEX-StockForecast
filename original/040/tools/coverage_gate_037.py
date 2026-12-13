"""Node V8 branch-coverage gate for the engine modules exercised by the 037 suite.
This is not whole-application or browser-UI branch coverage.
"""
from pathlib import Path
import json, re, subprocess
root=Path(__file__).resolve().parents[1]
files=sorted((root/'tests').glob('*.cjs'))
cmd=['node','--experimental-test-coverage','--test',*[str(p) for p in files]]
r=subprocess.run(cmd,cwd=root,text=True,capture_output=True,timeout=180)
log=r.stdout+r.stderr
(root/'reports'/'NODE_COVERAGE_037.log').write_text(log,encoding='utf-8')
if r.returncode:
    raise SystemExit('Node V8 coverage run failed:\n'+log[-6000:])
rows={}
for line in log.splitlines():
    m=re.match(r'#\s+([a-z0-9_-]+\.js)\s+\|\s+([0-9.]+)\s+\|\s+([0-9.]+)\s+\|\s+([0-9.]+)',line)
    if m: rows[m.group(1)]={'linePct':float(m.group(2)),'branchPct':float(m.group(3)),'functionPct':float(m.group(4))}
targets=['dividend-engine.js','iss-provider.js','multicurrency-engine.js']
missing=[x for x in targets if x not in rows]
if missing: raise SystemExit('Coverage rows missing: '+', '.join(missing))
checks=[]
for name in targets:
    x=rows[name]
    checks.append({'module':name,**x,'gate':x['linePct']>=99 and x['branchPct']>=60 and x['functionPct']>=90,'thresholds':{'linePct':99,'branchPct':60,'functionPct':90}})
aggregate={'linePct':round(sum(x['linePct'] for x in rows.values())/len(rows),2),'branchPct':round(sum(x['branchPct'] for x in rows.values())/len(rows),2),'functionPct':round(sum(x['functionPct'] for x in rows.values())/len(rows),2)}
report={'status':'PASS' if all(x['gate'] for x in checks) else 'FAIL','runner':'Node.js --experimental-test-coverage','nodeSuites':len(files),'sourceModulesMeasured':len(rows),'targetModules':checks,'allSourceFilesAggregate':aggregate,'scope':'Node V8 coverage for source modules loaded by the Node test suites. Browser-only UI code and unexecuted paths are not represented; this is not full application branch coverage.'}
(root/'reports'/'BRANCH_COVERAGE_GATE_037.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))
if report['status']!='PASS': raise SystemExit(1)
