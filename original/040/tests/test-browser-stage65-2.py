from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
html=root/'MOEX_STAGE65_2_VALIDATION_PREVIEW.html'
r={'status':'BLOCKED','passed':0,'scope':'Real file:// navigation, execution example, save, invalid input, worker cancel, visual rules and fixed lot sizing; network disabled for test.'}
try:
 from playwright.sync_api import sync_playwright
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);c=b.new_context();c.route('https://**/*',lambda route:route.abort());c.route('http://**/*',lambda route:route.abort());page=c.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(html.as_uri(),timeout=8000);r['status']='FAIL';page.wait_for_function('typeof SF4Execution!=="undefined" && typeof store!=="undefined" && store!==null',timeout=8000)
  page.locator('[data-page="portfolioLab"]').click(timeout=3000);page.wait_for_selector('#exec-run',timeout=5000);page.locator('#exec-run').click();page.wait_for_function('!document.querySelector("#exec-export").disabled',timeout=5000);r['passed']+=1
  page.locator('#exec-save').click();page.wait_for_function('store.settings.sf4Execution.assets[0].ticker==="DEMO"',timeout=5000);r['passed']+=1
  page.locator('#exec-profile').fill('{broken');page.locator('#exec-run').click();assert page.locator('#exec-export').is_disabled();r['passed']+=1
  page.locator('#exec-example').click();page.locator('#exec-run').click();page.locator('#exec-cancel').click();assert page.locator('#exec-export').is_disabled();r['passed']+=1
  page.locator('#exec-example').click();page.locator('details').filter(has=page.locator('[data-v=rules]')).locator('summary').click();page.locator('[data-v=commit]').click();page.wait_for_function('JSON.parse(document.querySelector("#exec-profile").value).assets[0].entry.includes("RSI")',timeout=3000);r['passed']+=1
  page.locator('[data-v=lots]').fill('2');page.locator('[data-v=size]').click();page.wait_for_function('JSON.parse(document.querySelector("#exec-profile").value).assets[0].entryLots===2',timeout=3000);r['passed']+=1
  r.update(status='PASS' if not errors else 'FAIL',pageErrors=errors);b.close()
except Exception as e:r['error']=str(e)[:1200]
(root/'reports/BROWSER_REPORT_STAGE65_2.json').write_text(json.dumps(r,indent=2));print(r)
