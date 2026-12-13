from pathlib import Path
import hashlib
root=Path(__file__).resolve().parents[1]
exclude={
 'MASTER_VERSION.json','PROJECT_STATE.json','SOURCE_MANIFEST_040.sha256','SHA256SUMS_040.txt','SOURCE_MANIFEST_039.sha256','SHA256SUMS_039.txt',
 'reports/QA_040.json','reports/RELEASE_GATE_040.json','reports/ARCHIVE_VERIFY_040.json',
 'reports/NODE_TESTS_040.log','reports/NODE_COVERAGE_040.log','reports/REGRESSION_RUN.json'
}
files=[]
for p in root.rglob('*'):
 if not p.is_file():continue
 rel=p.relative_to(root).as_posix()
 if rel in exclude or '__pycache__' in p.parts or p.suffix=='.pyc' or p.suffix=='.zip' or rel.startswith('.git/') or rel.startswith('reports/legacy_logs/'):
  continue
 files.append((rel,hashlib.sha256(p.read_bytes()).hexdigest()))
files.sort();content=''.join(f'{h}  {name}\n' for name,h in files)
(root/'SOURCE_MANIFEST_040.sha256').write_text(content,encoding='utf-8')
digest=hashlib.sha256(content.encode()).hexdigest()
(root/'SHA256SUMS_040.txt').write_text(f"{hashlib.sha256((root/'MOEX_StockForecast.html').read_bytes()).hexdigest()}  MOEX_StockForecast.html\n{digest}  SOURCE_MANIFEST_040.sha256\n",encoding='utf-8')
print(f'{len(files)} entries; manifest SHA-256 {digest}')
