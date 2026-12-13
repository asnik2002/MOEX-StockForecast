from pathlib import Path
import hashlib
root=Path(__file__).resolve().parents[1]
exclude={
 'MASTER_VERSION.json','PROJECT_STATE.json','SOURCE_MANIFEST_039.sha256','SHA256SUMS_039.txt',
 'reports/QA_039.json','reports/RELEASE_GATE_039.json','reports/REGRESSION_RUN.json',
 'reports/NODE_TESTS_039.log','reports/NODE_COVERAGE_039.log'
}
files=[]
for p in root.rglob('*'):
 if not p.is_file(): continue
 rel=p.relative_to(root).as_posix()
 if rel in exclude or '__pycache__' in p.parts or p.suffix=='.pyc' or p.suffix=='.zip' or rel.startswith('.git/') or rel.startswith('reports/legacy_logs/'):
  continue
 files.append((rel,hashlib.sha256(p.read_bytes()).hexdigest()))
files.sort();content=''.join(f'{h}  {name}\n' for name,h in files)
(root/'SOURCE_MANIFEST_039.sha256').write_text(content,encoding='utf-8')
print(f'{len(files)} entries; SHA-256 {hashlib.sha256(content.encode()).hexdigest()}')
