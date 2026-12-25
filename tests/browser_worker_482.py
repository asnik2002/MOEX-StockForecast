"""Optional Chromium integration test; no SQL or network."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import hashlib,base64,json,tempfile
source=Path('chartpro/ui.js').read_text().split('function sf479ChartPanel(')[0]
script=source+'''
(async()=>{try{const rows=Array.from({length:10000},(_,i)=>({c:100+Math.sin(i/7)}));const expected=sf486Indicators(null,rows),actual=await sf492Worker(rows);for(const k of Object.keys(expected)){if(k==='recomputed')continue;if(expected[k].length!==actual[k].length||!expected[k].every((v,i)=>Object.is(v,actual[k][i])))throw Error(k)}const c=new AbortController();c.abort();try{await sf492Worker(rows,c.signal);throw Error('not cancelled')}catch(e){if(e.name!=='AbortError')throw e}const d=new AbortController();const pending=sf492Worker(rows,d.signal);d.abort();try{await pending;throw Error('not cancelled')}catch(e){if(e.name!=='AbortError')throw e}document.body.textContent='PASS worker parity and cancellation'}catch(e){document.body.textContent='FAIL '+e.stack}})();'''
h=base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp)/'test.html';p.write_text(f'''<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{h}'; worker-src 'self' blob:"><body><script>{script}</script>''')
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page();page.goto(p.as_uri());page.wait_for_function("document.body.textContent.startsWith('PASS') || document.body.textContent.startsWith('FAIL')");result=page.locator('body').inner_text();print(result);assert result.startswith('PASS'),result;b.close()
