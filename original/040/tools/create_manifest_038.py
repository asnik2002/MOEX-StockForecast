from pathlib import Path
import hashlib
root=Path(__file__).resolve().parents[1]
exclude={
 'MASTER_VERSION.json','PROJECT_STATE.json','SOURCE_MANIFEST_038.sha256','SHA256SUMS_038.txt',
 'reports/QA_038.json','reports/RELEASE_GATE_038.json'
}
files=[]
for p in root.rglob('*'):
 if not p.is_file(): continue
 rel=p.relative_to(root).as_posix()
 if rel in exclude or '__pycache__' in p.parts or p.suffix=='.pyc' or p.suffix=='.zip' or rel.startswith('.git/'):
  continue
 files.append((rel,hashlib.sha256(p.read_bytes()).hexdigest()))
files.sort()
out=''.join(f'{digest}  {rel}\n' for rel,digest in files)
(root/'SOURCE_MANIFEST_038.sha256').write_text(out,encoding='utf-8')
print(f'{len(files)} files; manifest SHA-256 {hashlib.sha256(out.encode()).hexdigest()}')
