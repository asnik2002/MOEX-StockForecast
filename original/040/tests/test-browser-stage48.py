from playwright.sync_api import sync_playwright
from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
report={'status':'BLOCKED','passed':0,'scope':'Standalone file:// navigation, external HTTP blocked; four research pages smoke test. Not live provider or FastAPI test.'}
with sync_playwright() as p:
 try:
  browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);ctx=browser.new_context();ctx.route('https://**/*',lambda r:r.abort());ctx.route('http://**/*',lambda r:r.abort());page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto((root/'MOEX_STAGE48_2_EVIDENCE_LAB.html').as_uri(),timeout=8000);report['status']='FAIL';page.wait_for_function('typeof SF4ProUI!=="undefined" && typeof store!=="undefined" && store!==null',timeout=8000);page.locator('[data-page="prolab"]').click(timeout=3000);page.wait_for_selector('#pro-pair',timeout=3000);page.locator('[data-page="datapolicy"]').click(timeout=3000);page.wait_for_selector('#d-save',timeout=3000);page.locator('[data-page="evidence"]').click(timeout=3000);page.wait_for_selector('#ev-run',timeout=3000);page.locator('[data-page="financiallab"]').click(timeout=3000);page.wait_for_selector('#fin-fund',timeout=3000);report.update(status='PASS' if not errors else 'FAIL',passed=5 if not errors else 0,pageErrors=errors);browser.close()
 except Exception as e:report['error']=str(e)[:1200]
(root/'reports/BROWSER_REPORT.json').write_text(json.dumps(report,indent=2));print(report)
