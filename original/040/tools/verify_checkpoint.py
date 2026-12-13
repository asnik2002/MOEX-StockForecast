"""Offline reproducibility and test gate for Stage65.2. Browser test separately invoked; no network API claims."""
from pathlib import Path
import base64, hashlib, json, re, subprocess, tempfile, concurrent.futures
root=Path(__file__).resolve().parents[1]
html=root/'MOEX_StockForecast.html'
sha=lambda data:hashlib.sha256(data).hexdigest()
def call(args):
    return subprocess.run(args,cwd=root,text=True,capture_output=True,timeout=90)
for _ in range(2):
    r=call(['python','tools/build.py']);r.check_returncode()
    if _==0: digest=sha(html.read_bytes())
    else: assert sha(html.read_bytes())==digest
s=html.read_text();base=(root/'src/stage35_4_base.html').read_text();scripts=re.findall(r'<script(?:\s[^>]*)?>(.*?)</script>',s,re.S|re.I);checks=[]
for i,script in enumerate(scripts,1):
    with tempfile.NamedTemporaryFile(mode='w',suffix='.js',encoding='utf-8') as tmp:
        tmp.write(script);tmp.flush();r=call(['node','--check',tmp.name]);h=base64.b64encode(hashlib.sha256(script.encode()).digest()).decode();checks.append({'script':i,'syntax_ok':r.returncode==0,'csp_hash_present':("'sha256-"+h+"'") in s,'error':r.stderr[:1000]})
nav=lambda x:set(re.findall(r'<button\b[^>]*\bdata-page="([^"]+)"',x,re.I))
a,b=nav(base),nav(s);report={'sha256':digest,'base_sha256':sha((root/'src/stage35_4_base.html').read_bytes()),'script_checks':checks,'all_original_nav_present':a<=b,'original_nav_count':len(a),'script_external_src':bool(re.search(r'<script\b[^>]*\bsrc\s*=',s,re.I)),'file_bytes':html.stat().st_size,'new_pages':sorted(b-a),'nav_count':len(b),'deterministic':True}
(root/'reports/BUILD_REPORT.json').write_text(json.dumps(report,indent=2));assert all(x['syntax_ok'] and x['csp_hash_present'] for x in checks) and a<=b and not report['script_external_src']
def test(p):
    r=call(['node',str(p)]);return {'suite':p.name,'exitCode':r.returncode,'output':(r.stdout+r.stderr)[-2000:]}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as e: results=list(e.map(test,sorted((root/'tests').glob('*.cjs'))))
(root/'reports/REGRESSION_RUN.json').write_text(json.dumps(results,indent=2));assert all(x['exitCode']==0 for x in results)
r=call(['node','tools/audit-indicators.cjs']);r.check_returncode()
print(f'{len(checks)} scripts, {len(results)} suites, {len(a)}/{len(a)} original pages, deterministic: PASS')
