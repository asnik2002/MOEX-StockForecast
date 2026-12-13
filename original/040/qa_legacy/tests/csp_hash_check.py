import re, hashlib, base64, pathlib, sys
p=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else (pathlib.Path(__file__).resolve().parents[2]/'MOEX_StockForecast.html')
s=p.read_text(encoding='utf-8')
hashes=list(dict.fromkeys("'sha256-"+base64.b64encode(hashlib.sha256(m[2].encode()).digest()).decode()+"'" for m in re.finditer(r'<script\b([^>]*)>(.*?)</script\s*>',s,re.S|re.I) if not re.search(r'\bsrc\s*=',m[1],re.I)))
# Graph scripts are decoded into an embedded document at runtime.
graph=re.search(r"function graphsPage\(v\)\{const encoded='([^']+)'",s)
if graph:
 embedded=base64.b64decode(graph[1]).decode('utf-8')
 for m in re.finditer(r'<script\b([^>]*)>(.*?)</script\s*>',embedded,re.S|re.I):
  if m[2].strip() and not re.search(r'\bsrc\s*=',m[1],re.I):
   h="'sha256-"+base64.b64encode(hashlib.sha256(m[2].encode()).digest()).decode()+"'"
   if h not in hashes: hashes.append(h)
pattern=r"(?<=script-src )[^;\"]+"
expected="'self' "+' '.join(hashes)
if '--fix' in sys.argv:
 s,n=re.subn(pattern,expected,s,count=1); assert n==1; p.write_text(s,encoding='utf-8',newline='\n')
assert re.search(pattern,s).group()==expected
print('PASS: script-src matches all',len(hashes),'inline script hashes; no unsafe-inline in script-src')
