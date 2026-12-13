from pathlib import Path
import subprocess,json,re,sys
root=Path(__file__).resolve().parents[1]
files=sorted((root/'tests').glob('*.cjs'))
r=subprocess.run(['node','--test',*[str(p.relative_to(root)) for p in files]],cwd=root,text=True,capture_output=True,timeout=300)
log=r.stdout+r.stderr;(root/'reports'/'NODE_TESTS_040.log').write_text(log,encoding='utf-8')
m=re.search(r'^# tests (\d+)\n# suites (\d+)\n# pass (\d+)\n# fail (\d+)',log,re.M)
if not m or r.returncode:raise SystemExit('Node test suite failed:\n'+log[-8000:])
report={'status':'PASS','node':subprocess.run(['node','--version'],capture_output=True,text=True).stdout.strip(),'testFiles':len(files),'tests':int(m.group(1)),'suites':int(m.group(2)),'passed':int(m.group(3)),'failed':int(m.group(4)),'files':[p.name for p in files]}
(root/'reports'/'NODE_TESTS_040.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='files'},ensure_ascii=False,indent=2))
