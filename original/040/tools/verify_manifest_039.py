from pathlib import Path
import hashlib
root=Path(__file__).resolve().parents[1];manifest=root/'SOURCE_MANIFEST_039.sha256';rows=manifest.read_text(encoding='utf-8').splitlines();seen=set();errors=[]
for line in rows:
 try: digest,rel=line.split('  ',1)
 except ValueError: errors.append('malformed manifest row');continue
 if rel in seen: errors.append('duplicate '+rel);continue
 seen.add(rel);p=root/rel
 if not p.is_file(): errors.append('missing '+rel);continue
 actual=hashlib.sha256(p.read_bytes()).hexdigest()
 if actual!=digest: errors.append('hash mismatch '+rel)
if errors: raise SystemExit('\n'.join(errors[:100]))
print(f'Manifest PASS: {len(rows)} files; SHA-256 {hashlib.sha256(manifest.read_bytes()).hexdigest()}')
