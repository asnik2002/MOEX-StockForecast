"""Current-candidate Node V8 function coverage; branch coverage is intentionally not inferred."""
from pathlib import Path
import os, subprocess, json, tempfile, concurrent.futures
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    env={**os.environ,'NODE_V8_COVERAGE':tmp}
    def run(p):
        r=subprocess.run(['node',str(p)],cwd=root,env=env,capture_output=True,text=True,timeout=120)
        if r.returncode: raise RuntimeError(p.name+' '+r.stderr[-1500:])
    tests=sorted((root/'tests').glob('*.cjs'))
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(run,tests))
    modules={}
    for path in Path(tmp).glob('*.json'):
        for script in json.loads(path.read_text())['result']:
            url=script['url'];prefix=(root/'src').as_uri()+'/'
            if not url.startswith(prefix) or not url.endswith('.js'):continue
            name=url[len(prefix):];m=modules.setdefault(name,{})
            for f in script['functions']:
                outer=f['ranges'][0];key=(outer['startOffset'],outer['endOffset'],f['functionName'])
                entry=m.setdefault(key,{'count':0,'ranges':{}});entry['count']+=outer['count']
                for r in f['ranges'][1:]:
                    k=(r['startOffset'],r['endOffset']);entry['ranges'][k]=entry['ranges'].get(k,0)+r['count']
    result={}
    for name,m in sorted(modules.items()):
        total=len(m);covered=sum(x['count']>0 for x in m.values());ranges=[v for x in m.values() for v in x['ranges'].values()]
        result[name]={'functions':total,'executedFunctions':covered,'functionPct':round(100*covered/total,2) if total else None,'observedInnerRanges':len(ranges),'positiveInnerRanges':sum(v>0 for v in ranges),'unexecutedFunctions':[{'name':key[2],'startOffset':key[0],'endOffset':key[1]} for key,x in m.items() if not x['count']]}
    missing=sorted(p.name for p in (root/'src').glob('*.js') if p.name not in result)
    report={'scope':'Node V8 coverage from all current tests/*.cjs; functions only for src modules actually loaded by these tests. Inner V8 ranges are diagnostic ranges, not a certified branch-coverage metric. UI modules executed through VM may be omitted. Browser runtime coverage is reported separately.','suitesExecuted':len(tests),'modules':result,'unobservedModules':missing,'branchCoverage':'NOT_MEASURED'}
    (root/'reports/COVERAGE_STAGE65_5.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({'suitesExecuted':len(tests),'modules':len(result),'unobservedModules':missing,'functionSummary':{k:{'functions':v['functions'],'executed':v['executedFunctions'],'pct':v['functionPct']} for k,v in result.items()},'branchCoverage':'NOT_MEASURED'},indent=2))
