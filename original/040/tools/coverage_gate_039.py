"""Node V8 coverage gate for the 039 financial, entitlement, source and calendar engines.
Browser-only UI and live external services are outside this coverage report."""
from pathlib import Path
import json,re,subprocess
root=Path(__file__).resolve().parents[1]
files=sorted((root/'tests').glob('*.cjs'))
r=subprocess.run(['node','--experimental-test-coverage','--test',*[str(p) for p in files]],cwd=root,text=True,capture_output=True,timeout=240)
log=r.stdout+r.stderr;(root/'reports'/'NODE_COVERAGE_039.log').write_text(log,encoding='utf-8')
if r.returncode: raise SystemExit('Node V8 coverage run failed:\n'+log[-6000:])
rows={}
for line in log.splitlines():
 m=re.match(r'#\s+([a-z0-9_-]+\.js)\s+\|\s+([0-9.]+)\s+\|\s+([0-9.]+)\s+\|\s+([0-9.]+)',line)
 if m: rows[m.group(1)]={'linePct':float(m.group(2)),'branchPct':float(m.group(3)),'functionPct':float(m.group(4))}
targets=['dividend-engine.js','iss-provider.js','multicurrency-engine.js','financial-engine.js','position-entitlement-engine.js','issuer-document-engine.js']
missing=[x for x in targets if x not in rows]
if missing: raise SystemExit('Coverage rows missing: '+', '.join(missing))
checks=[]
for name in targets:
 x=rows[name];thresholds={'linePct':99,'branchPct':60,'functionPct':85}
 checks.append({'module':name,**x,'gate':x['linePct']>=thresholds['linePct'] and x['branchPct']>=thresholds['branchPct'] and x['functionPct']>=thresholds['functionPct'],'thresholds':thresholds})
aggregate={'linePct':round(sum(x['linePct'] for x in rows.values())/len(rows),2),'branchPct':round(sum(x['branchPct'] for x in rows.values())/len(rows),2),'functionPct':round(sum(x['functionPct'] for x in rows.values())/len(rows),2)}
report={'status':'PASS' if all(x['gate'] for x in checks) else 'FAIL','runner':'Node.js --experimental-test-coverage','nodeSuites':len(files),'sourceModulesMeasured':len(rows),'targetModules':checks,'allLoadedSourceFilesAggregate':aggregate,'scope':'Node V8 coverage for source modules loaded by Node test suites. Chromium component harness is separate. Browser-only full application, native multi-tab storage and live external network paths are not covered.'}
(root/'reports'/'BRANCH_COVERAGE_GATE_039.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
if report['status']!='PASS': raise SystemExit(1)
