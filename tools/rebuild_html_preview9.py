from pathlib import Path
import re,hashlib,base64
root=Path(__file__).resolve().parents[1]
h=Path('/mnt/data/preview8_dist.html').read_text(encoding='utf8')
old=Path('/mnt/data/preview8_ui.js').read_text(encoding='utf8')
new=(root/'chartpro/ui.js').read_text(encoding='utf8')
pat=r'<script\b[^>]*>([\s\S]*?)</script>'
ms=[m for m in re.finditer(pat,h,re.I) if old in m.group(1)]
assert len(ms)==1
m=ms[0];body=m.group(1);newbody=body.replace(old,new)
h=h[:m.start(1)]+newbody+h[m.end(1):]
def sha(x):return 'sha256-'+base64.b64encode(hashlib.sha256(x.encode()).digest()).decode()
a,b=sha(body),sha(newbody);assert h.count(a)==1,(a,h.count(a));h=h.replace(a,b)
(root/'dist/MOEX_StockForecast_040_4_78.html').write_text(h,encoding='utf8',newline='\n')
print('rebuilt CSP',b)
