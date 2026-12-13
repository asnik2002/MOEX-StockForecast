"""Extract and re-run offline gates against the distributed MASTER 040 ZIP."""
from pathlib import Path
from zipfile import ZipFile
import hashlib,tempfile,subprocess,sys,json
archive=Path(sys.argv[1] if len(sys.argv)>1 else '/mnt/data/MOEX_040.zip')
with ZipFile(archive) as z:
 bad=z.testzip()
 if bad:raise SystemExit('ZIP CRC failure: '+bad)
 entry_count=len(z.namelist())
 with tempfile.TemporaryDirectory(prefix='moex040-verify-',dir='/mnt/data/work040') as tmp:
  root=Path(tmp);z.extractall(root)
  legacy=sorted(p for p in (root/'qa_legacy/tests').glob('*.cjs') if 'benchmark' not in p.name)
  print('RUN combined legacy suites',len(legacy),flush=True)
  r=subprocess.run(['node','--test',*[str(p.relative_to(root)) for p in legacy]],cwd=root,text=True,capture_output=True,timeout=300)
  legacy_text=r.stdout+r.stderr
  if r.returncode:raise SystemExit('Extracted combined legacy regression failed:\n'+legacy_text[-10000:])
  import re
  m=re.search(r'^# tests (\d+)\n# suites (\d+)\n# pass (\d+)\n# fail (\d+)',legacy_text,re.M)
  if not m or int(m.group(4))!=0:raise SystemExit('Unable to verify combined legacy test totals')
  legacy_checks=int(m.group(3));print('PASS combined legacy suites:',len(legacy),'checks:',legacy_checks,flush=True)
  commands=[['python','tools/verify_version.py'],['python','qa_legacy/tests/csp_hash_check.py'],['python','tools/run_node_tests_040.py'],['node','tools/audit-indicators.cjs']]
  results=[]
  for cmd in commands:
   print('RUN',' '.join(cmd[:3]),flush=True)
   r=subprocess.run(cmd,cwd=root,text=True,capture_output=True,timeout=300);text=r.stdout+r.stderr
   results.append({'command':' '.join(cmd[:3]),'exitCode':r.returncode,'tail':text[-1200:]})
   if r.returncode:raise SystemExit('Extracted archive gate failed: '+' '.join(cmd)+'\n'+text[-8000:])
   print('PASS',' '.join(cmd[:3]),flush=True)
  r=subprocess.run(['python','tools/verify_manifest_040.py'],cwd=root,text=True,capture_output=True,timeout=120)
  if r.returncode:raise SystemExit('Extracted manifest gate failed:\n'+(r.stdout+r.stderr)[-8000:])
  summary={'status':'PASS','archive':archive.name,'archiveSha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'entries':entry_count,'nodeTests':'PASS','legacySuites':len(legacy),'legacyChecksPassed':legacy_checks,'coverage':'VERIFIED_SEPARATELY_ON_EXTRACTED_ARCHIVE','csp':'PASS','browserComponent':'VERIFIED_SEPARATELY_ON_EXTRACTED_ARCHIVE','manifest':'PASS','version':'PASS','results':results}
  print(json.dumps(summary,ensure_ascii=False,indent=2))
  Path('/mnt/data/MOEX_040_ARCHIVE_VERIFY.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('ZIP CRC and extracted MASTER 040 gates PASS')
