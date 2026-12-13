"""Verify the distributed MASTER 039 archive after extraction."""
from pathlib import Path
from zipfile import ZipFile
import hashlib,shutil,tempfile,subprocess,sys
archive=Path(sys.argv[1] if len(sys.argv)>1 else '/mnt/data/MOEX_StockForecast_039_ENTITLEMENT_RECONSTRUCTION_ISSUER_EVIDENCE_CANDIDATE.zip')
with ZipFile(archive) as z:
 bad=z.testzip()
 if bad: raise SystemExit('ZIP CRC failure: '+bad)
 with tempfile.TemporaryDirectory(prefix='moex039-verify-') as tmp:
  z.extractall(tmp);root=Path(tmp)
  for cmd in [['python','tools/verify_manifest_039.py'],['python','tools/verify_version.py'],['node','--test',*map(str,sorted((root/'tests').glob('*.cjs')))]]:
   r=subprocess.run(cmd,cwd=root,text=True,capture_output=True,timeout=300)
   if r.returncode: raise SystemExit((r.stdout+r.stderr)[-8000:])
   if cmd[0]=='python': print(r.stdout.strip())
   else:
    text=r.stdout+r.stderr
    import re
    m=re.search(r'# tests (\d+)\n# suites (\d+)\n# pass (\d+)\n# fail (\d+)',text)
    if not m or m.group(4)!='0': raise SystemExit('Extracted archive Node test gate failed')
    print('Extracted archive Node tests:',m.group(1),'passed')
print('ZIP CRC and extracted archive gates PASS')
