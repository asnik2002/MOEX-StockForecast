from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
html=root/'MOEX_STAGE64_1_MULTICURRENCY_RISK.html'
r={'status':'BLOCKED','passed':0,'scope':'Actual file:// navigation; multi-currency UI example, save profile, reject invalid input; no live APIs.'}
try:
 from playwright.sync_api import sync_playwright
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);c=b.new_context();c.route('https://**/*',lambda route:route.abort());c.route('http://**/*',lambda route:route.abort());page=c.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(html.as_uri(),timeout=8000);r['status']='FAIL';page.wait_for_function('typeof SF4Multi!=="undefined" && typeof store!=="undefined" && store!==null',timeout=8000)
  page.locator('[data-page="portfolioLab"]').click(timeout=3000);page.wait_for_selector('#mc-value');page.locator('#mc-value').click();page.wait_for_function('document.querySelector("#mc-result").textContent.includes("historicalVaR")');r['passed']+=1
  page.locator('#mc-save').click();page.wait_for_function('store.settings.sf4Multi.base==="RUB"');r['passed']+=1
  page.locator('#mc-profile').fill('{broken');page.locator('#mc-value').click();assert page.locator('#mc-export').is_disabled();r['passed']+=1
  r.update(status='PASS' if not errors else 'FAIL',pageErrors=errors);b.close()
except Exception as e:r['error']=str(e)[:1200]
(root/'reports/BROWSER_REPORT.json').write_text(json.dumps(r,indent=2));print(r)
