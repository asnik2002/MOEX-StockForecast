"""Local migration without HTTP size overhead; bounded and read-only preview by default."""
import argparse,getpass,json,os,pathlib
from extended_repository import ExtendedRepository
from model import need
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('file');ap.add_argument('--apply-sha256');a=ap.parse_args()
    p=pathlib.Path(a.file);need(p.stat().st_size<=128*1024*1024,'local migration limit 128 MiB')
    raw=p.read_text(encoding='utf-8')
    try:raw=json.loads(raw)
    except json.JSONDecodeError:pass
    dsn=os.environ.get('MOEX417_DSN') or getpass.getpass('Runtime DSN: ')
    repo=ExtendedRepository(dsn);repo.health()
    print(json.dumps(repo.migrate_all(raw,a.apply_sha256 is None,a.apply_sha256),ensure_ascii=False,indent=2))
