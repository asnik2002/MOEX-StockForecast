"""Create deterministic MASTER 040 archive outside the project tree."""
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import hashlib,shutil
root=Path(__file__).resolve().parents[1]
out=Path('/mnt/data/MOEX_StockForecast_040_LOT_ENTITLEMENT_BROKER_RECONCILIATION_CANDIDATE.zip')
short=Path('/mnt/data/MOEX_040.zip')
html_short=Path('/mnt/data/MOEX_040.html')
exclude_parts={'__pycache__','.git','legacy_logs'}
exclude_names={'REGRESSION_RUN.json','NODE_TESTS_040.log','NODE_COVERAGE_040.log','SOURCE_MANIFEST_039.sha256','SHA256SUMS_039.txt'}
files=[]
for p in root.rglob('*'):
 if not p.is_file():continue
 rel=p.relative_to(root).as_posix()
 if any(part in exclude_parts for part in p.parts) or p.suffix in {'.pyc','.zip'} or p.name in exclude_names or rel.startswith('reports/legacy_logs/'):
  continue
 files.append((rel,p))
files.sort()
with ZipFile(out,'w',compression=ZIP_DEFLATED,compresslevel=9,strict_timestamps=True) as z:
 for rel,p in files:
  info=ZipInfo(rel,date_time=(2026,12,12,23,0,0));info.compress_type=ZIP_DEFLATED;info.create_system=3;info.external_attr=(0o100644&0xffff)<<16
  z.writestr(info,p.read_bytes(),compress_type=ZIP_DEFLATED,compresslevel=9)
shutil.copy2(out,short);shutil.copy2(root/'MOEX_StockForecast.html',html_short)
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
print({'archive':str(out),'shortArchive':str(short),'html':str(html_short),'fileCount':len(files),'archiveBytes':out.stat().st_size,'sha256':digest(out),'shortSha256':digest(short),'identical':digest(out)==digest(short),'htmlSha256':digest(html_short)})
