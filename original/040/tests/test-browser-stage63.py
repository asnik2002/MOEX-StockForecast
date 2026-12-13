from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
html=root/'MOEX_STAGE63_1_MODEL_CHART_INTEGRATION.html'
r={'status':'BLOCKED','passed':0,'scope':'Actual file:// navigation; 30 models and two independent chart panels; network blocked; no live APIs.'}
try:
 from playwright.sync_api import sync_playwright
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);c=b.new_context();c.route('https://**/*',lambda r:r.abort());c.route('http://**/*',lambda r:r.abort());page=c.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(html.as_uri(),timeout=8000);r['status']='FAIL';page.wait_for_function('typeof SF4Pro!=="undefined" && typeof store!=="undefined" && store!==null',timeout=8000)
  page.locator('[data-page="evidence"]').click(timeout=3000);page.wait_for_selector('#ev-gamma');assert page.locator('[data-ev-model]').count()==30;r['passed']+=1
  page.locator('[data-page="prolab"]').click();page.wait_for_selector('#pro-panel-save');page.locator('#pro-panel-id').select_option('RSI');page.locator('#pro-panel-key').fill('rsi7');page.locator('#pro-panel-params [data-panel-param="period"]').fill('7');page.locator('#pro-panel-save').click();page.wait_for_function('store.settings.sf4Pro?.chartInstances?.D1?.some(x=>x.key==="rsi7"&&x.params.period===7)');r['passed']+=1
  page.locator('#pro-panel-key').fill('rsi28');page.locator('#pro-panel-params [data-panel-param="period"]').fill('28');page.locator('#pro-panel-save').click();page.wait_for_function('store.settings.sf4Pro?.chartInstances?.D1?.some(x=>x.key==="rsi28"&&x.params.period===28)');r['passed']+=1
  r.update(status='PASS' if not errors else 'FAIL',pageErrors=errors);b.close()
except Exception as e:r['error']=str(e)[:1200]
(root/'reports/BROWSER_REPORT.json').write_text(json.dumps(r,indent=2));print(r)
