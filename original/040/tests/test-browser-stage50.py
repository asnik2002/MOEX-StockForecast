from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
report={'status':'BLOCKED','passed':0,'scope':'Local file navigation, offline fixture, portfolio laboratory, no real API or FastAPI.'}
try:
 from playwright.sync_api import sync_playwright
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);ctx=browser.new_context();ctx.route('https://**/*',lambda r:r.abort());ctx.route('http://**/*',lambda r:r.abort());page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto((root/'MOEX_STAGE50_1_STRATEGY_PORTFOLIO.html').as_uri(),timeout=8000);report['status']='FAIL';page.wait_for_function('typeof SF4PortfolioUI!=="undefined" && typeof store!=="undefined" && store!==null',timeout=8000);page.locator('[data-page="portfolioLab"]').click(timeout=3000);page.wait_for_selector('#pl-account',timeout=3000);page.locator('#pl-ledger').fill('[{"id":"1","date":"2025-01-01","type":"DEPOSIT","amount":1000}]');page.locator('#pl-account').click();page.wait_for_function('document.querySelector("#pl-result").textContent.includes("1000")',timeout=3000);report.update(status='PASS' if not errors else 'FAIL',passed=1 if not errors else 0,pageErrors=errors);browser.close()
except Exception as e:report['error']=str(e)[:1200]
(root/'reports/BROWSER_REPORT.json').write_text(json.dumps(report,indent=2));print(report)
