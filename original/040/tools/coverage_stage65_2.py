"""Node V8 coverage: function/recorded block ranges, not branch or statement coverage.
Run dev-only; raw profiles are temporary, all CJS tests must pass."""
from pathlib import Path
import os, subprocess, json, tempfile, concurrent.futures
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 env={**os.environ,'NODE_V8_COVERAGE':tmp}
 def run(p):
  r=subprocess.run(['node',str(p)],cwd=root,env=env,capture_output=True,text=True,timeout=90)
  if r.returncode: raise RuntimeError(p.name+' '+r.stderr[-1500:])
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(run,sorted((root/'tests').glob('*.cjs'))))
 modules={}
 for path in Path(tmp).glob('*.json'):
  for script in json.loads(path.read_text())['result']:
   url=script['url'];prefix=(root/'src').as_uri()+'/'
   if not url.startswith(prefix) or not url.endswith('.js'):continue
   name=url[len(prefix):];m=modules.setdefault(name,{})
   for f in script['functions']:
    outer=f['ranges'][0];key=(outer['startOffset'],outer['endOffset'],f['functionName']);entry=m.setdefault(key,{'count':0,'ranges':{}});entry['count']+=outer['count']
    # V8 may omit inner blocks on some runs; use only positively observed ranges, not invented branches.
    for r in f['ranges'][1:]:
     k=(r['startOffset'],r['endOffset']);entry['ranges'][k]=entry['ranges'].get(k,0)+r['count']
 result={}
 for name,m in sorted(modules.items()):
  total=len(m);covered=sum(x['count']>0 for x in m.values());ranges=[v for x in m.values() for v in x['ranges'].values()];result[name]={'functions':total,'executedFunctions':covered,'functionPct':round(100*covered/total,2),'observedInnerRanges':len(ranges),'positiveInnerRanges':sum(v>0 for v in ranges),'unexecutedFunctions':[{'name':key[2],'startOffset':key[0],'endOffset':key[1]} for key,x in m.items() if not x['count']]} 
 missing=sorted(p.name for p in (root/'src').glob('*.js') if p.name not in result)
 report={'scope':'CJS Node suites; only src modules loaded by actual file URL. V8 observed range coverage is not branch coverage; UI modules executed via VM may not appear. No release gate claimed.','modules':result,'unobservedModules':missing}
 (root/'reports/COVERAGE_STAGE65_2.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
