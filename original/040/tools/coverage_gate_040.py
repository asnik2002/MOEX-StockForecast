"""Node V8 source coverage gate for MASTER 040; browser-only full-app paths remain out of scope."""
from pathlib import Path
import json,re,subprocess
root=Path(__file__).resolve().parents[1]
files=sorted(p for p in (root/'tests').glob('*.cjs') if p.name!='test-coverage-gate-040.cjs')
r=subprocess.run(['node','--experimental-test-coverage','--test',*[str(p) for p in files]],cwd=root,text=True,capture_output=True,timeout=300)
log=r.stdout+r.stderr;(root/'reports'/'NODE_COVERAGE_040.log').write_text(log,encoding='utf-8')
if r.returncode: raise SystemExit('Node V8 coverage run failed:\n'+log[-8000:])
rows={}
for line in log.splitlines():
 m=re.match(r'#\s+([a-z0-9_-]+\.js)\s+\|\s+([0-9.]+)\s+\|\s+([0-9.]+)\s+\|\s+([0-9.]+)',line)
 if m: rows[m.group(1)]={'linePct':int(round(float(m.group(2)))),'branchPct':int(round(float(m.group(3)))),'functionPct':int(round(float(m.group(4))))}
targets={
 'dividend-engine.js':{'linePct':99,'branchPct':60,'functionPct':85},
 'iss-provider.js':{'linePct':99,'branchPct':60,'functionPct':85},
 'multicurrency-engine.js':{'linePct':99,'branchPct':60,'functionPct':85},
 'financial-engine.js':{'linePct':99,'branchPct':60,'functionPct':85},
 'position-entitlement-engine.js':{'linePct':99,'branchPct':60,'functionPct':85},
 'issuer-document-engine.js':{'linePct':99,'branchPct':60,'functionPct':85},
 'entitlement-ledger-engine.js':{'linePct':99,'branchPct':60,'functionPct':80},
 'revision-chain-engine.js':{'linePct':95,'branchPct':60,'functionPct':85},
 'cbr-archive-engine.js':{'linePct':99,'branchPct':60,'functionPct':85},
}
checks=[]
for name,thresholds in targets.items():
 x=rows.get(name)
 if x is None:checks.append({'module':name,'gate':False,'reason':'coverage row missing','thresholds':thresholds});continue
 checks.append({'module':name,**x,'gate':all(x[k]>=v for k,v in thresholds.items()),'thresholds':thresholds})
report={'status':'PASS' if all(x['gate'] for x in checks) else 'FAIL','runner':'Node.js --experimental-test-coverage','coverageTestFiles':len(files),'sourceModulesMeasured':len(rows),'targetModules':checks,'allLoadedSourceFilesAggregate':{'linePct':int(round(sum(x['linePct'] for x in rows.values())/len(rows))),'branchPct':int(round(sum(x['branchPct'] for x in rows.values())/len(rows))),'functionPct':int(round(sum(x['functionPct'] for x in rows.values())/len(rows))),'precision':'nearest whole percentage point'},'scope':'Node V8 coverage for source modules loaded by Node test suites. It does not measure the full browser UI, native IndexedDB/Web Locks, Windows 11, or live external APIs.'}
(root/'reports'/'BRANCH_COVERAGE_GATE_040.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
if report['status']!='PASS':raise SystemExit(1)
