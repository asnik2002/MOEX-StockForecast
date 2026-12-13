from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
r={'status':'BLOCKED','passed':0,'scope':'Local file navigation; new build; scanner and 50 strategies; network disabled; no live APIs.'}
try:
 from playwright.sync_api import sync_playwright
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);c=b.new_context();c.route('https://**/*',lambda r:r.abort());c.route('http://**/*',lambda r:r.abort());page=c.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto((root/'MOEX_STAGE62_1_WORKSPACE_MODELS.html').as_uri(),timeout=8000);r['status']='FAIL';page.wait_for_function('typeof SF4SignalUI!=="undefined" && typeof store!=="undefined" && store!==null',timeout=8000);page.locator('[data-page="signalsLab"]').click(timeout=3000);page.wait_for_selector('#sig-run',timeout=3000);page.locator('#sig-run').click();page.wait_for_function('document.querySelector("#sig-status").textContent.includes("завершён") || document.querySelector("#sig-status").textContent.includes("complete")',timeout=5000);r['passed']+=1;page.locator('[data-page="portfolioLab"]').click();page.wait_for_selector('#pl-return');assert page.locator('#pl-template option').count()==50;r['passed']+=1;page.locator('[data-page="financiallab"]').click();page.wait_for_selector('#fin-csv-input');r['passed']+=1;page.locator('[data-page="evidence"]').click();page.wait_for_selector('#ev-local');assert page.locator('[data-ev-model]').count()==22;page.wait_for_selector('#ev-ensemble-save');page.wait_for_selector('#ev-votes-save');r['passed']+=1;r.update(status='PASS' if not errors else 'FAIL',pageErrors=errors);b.close()
except Exception as e:r['error']=str(e)[:1200]
(root/'reports/BROWSER_REPORT.json').write_text(json.dumps(r,indent=2));print(r)
