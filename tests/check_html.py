"""Exact CSP and JS syntax: all executable scripts, including embedded chart."""
import re,sys,subprocess,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from csp_audit import HTML,check,frame_text
s=HTML.read_text(encoding='utf8')
print('PASS exact CSP:',check(s))
n=0
for text in (s,frame_text(s)):
    for m in re.finditer(r'<script\b([^>]*)>([\s\S]*?)</script>',text,re.I):
        if 'type="application/json"' in m[1]:continue
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'script.js';p.write_text(m[2],encoding='utf8',newline='\n')
            subprocess.run(['node','--check',str(p)],check=True)
        n+=1
assert n==55 and 'bg476mount' in s and "B48FLOOR='1970-01-02'" in s
print('PASS JS syntax:',n,'scripts')
