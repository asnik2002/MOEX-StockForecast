"""Verify package manifest before setup."""
import pathlib,hashlib,json,sys
root=pathlib.Path(__file__).resolve().parent
m=json.loads((root/'MANIFEST_SHA256.json').read_text(encoding='utf8'))
bad=[]
for name,wanted in m.items():
    p=root/name
    if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=wanted:bad.append(name)
if bad:
    print('FAIL integrity:',*bad,sep='\n');sys.exit(1)
print('PASS manifest:',len(m),'files. SHA integrity, not a digital signature.')
