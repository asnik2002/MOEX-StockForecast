from pathlib import Path
from playwright.sync_api import sync_playwright
import json,datetime,math
root=Path(__file__).resolve().parents[1]; report=[];errors=[]
def check(name,fn):
 try: fn();report.append({'name':name,'status':'PASS'})
 except Exception as e:report.append({'name':name,'status':'FAIL','error':str(e)[:800]})
def expect(v):
 assert v
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);ctx=browser.new_context(accept_downloads=True);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));ctx.route('https://**/*',lambda route:route.abort());ctx.route('http://**/*',lambda route:route.abort())
 url='http://127.0.0.1:8766/MOEX_STAGE43_2_RESEARCH_LAB.html';ctx.route(url,lambda route:route.fulfill(path=str(root/'MOEX_STAGE43_2_RESEARCH_LAB.html'),content_type='text/html'));page.goto(url);page.wait_for_function('typeof SF4Lab!=="undefined" && typeof store!=="undefined" && store!==null',timeout=20000)
 check('runtime boot and 200 registry',lambda:expect(page.evaluate('SF4IndicatorEngine.list().length===200')))
 # Fixture deliberately synthetic; do not include in runtime user data.
 rows=[]
 for i in range(260):
  c=100+i*.08+math.sin(i*.21)*8;o=c+math.sin(i*.49)*.8;rows.append(dict(date=(datetime.date(2025,1,1)+datetime.timedelta(days=i)).isoformat(),open=o,high=max(c,o)+1,low=min(c,o)-1,close=c,volume=1000+i,source='test fixture'))
 page.evaluate('async rows=>{await commitStoreMutation(b=>({...b,importedData:{...b.importedData,SBER:rows,GAZP:rows},settings:{...b.settings,dataSourceProfile:"offline",primaryDataSource:"file",autoRefresh:false}}))}',rows)
 page.locator('[data-page="indicatorlab"]').click();page.wait_for_selector('#sf4-run')
 check('navigation and catalogue',lambda:expect(page.locator('#sf4-catalog [data-add]').count()==200))
 page.locator('#sf4-search').fill('MACD');check('search',lambda:expect(page.locator('#sf4-catalog [data-add]').count()==1));page.locator('[data-add="MACD"]').click();check('add instance',lambda:expect(page.locator('[data-instance]').count()==3))
 page.locator('[data-instance="0"] [data-param="period"]').fill('21');page.locator('#sf4-save').click();page.wait_for_function('document.querySelector("#sf4-status").textContent.includes("сохранён")')
 check('persist profile',lambda:expect(page.evaluate('store.settings.sf4.instances[0].params.period===21')))
 page.locator('#sf4-run').click();page.wait_for_function('document.querySelector("#sf4-status").textContent.includes("3/3 рассчитано")',timeout=20000)
 check('calculate + actual chart DOM',lambda:expect(page.locator('#sf4-results .chart').count()==3))
 check('worker or main-thread calculation output',lambda:expect(page.locator('#sf4-results .muted').first.inner_text().find('SMA')>=0))
 with page.expect_download() as dl:page.locator('#sf4-csv').click()
 check('CSV download',lambda:expect(dl.value.suggested_filename=='SF4_indicators.csv'))
 page.locator('#sf4-scan').click();page.wait_for_function('document.querySelector("#sf4-status").textContent.includes("Сканирование завершено")');check('local screener',lambda:expect(page.locator('#sf4-scan-result tbody tr').count()==2))
 page.locator('[data-page="universalsettings"]').click();page.wait_for_selector('#sf4-usave');check('universal fields',lambda:expect(page.locator('[data-setting]').count()>30))
 page.locator('[data-setting="rsiPeriod"]').fill('19');page.locator('[data-theme-enabled="accent"]').check();page.locator('[data-theme-key="accent"]').fill('#123456');page.locator('#sf4-usave').click();page.wait_for_function('document.querySelector("#sf4-ustatus").textContent.includes("сохранены")');check('settings and theme',lambda:expect(page.evaluate('store.settings.rsiPeriod===19 && document.body.style.getPropertyValue("--accent")==="#123456"')))
 page.reload();page.wait_for_function('typeof SF4Lab!=="undefined" && store!==null');check('reload persistent state',lambda:expect(page.evaluate('store.settings.sf4.instances[0].params.period===21 && store.settings.rsiPeriod===19')))
 page.locator('[data-page="indicatorlab"]').click();page.wait_for_selector('#sf4-run');check('reload profile UI',lambda:expect(page.locator('[data-instance]').count()==3))
 page.locator('#quickLang').select_option('en');page.wait_for_function('document.querySelector("#crumb").textContent==="Indicator Laboratory"');check('English UI',lambda:expect(page.locator('#sf4-run').inner_text()=='Calculate'))
 page.locator('[data-page="researchlab"]').click();page.wait_for_selector('#sf4r-run');check('research registry',lambda:expect(page.evaluate('SF4Patterns.list().length===61 && SF4Patterns.figures().length===6')));page.locator('#sf4r-run').click();page.wait_for_function('document.querySelector("#sf4r-status").textContent.includes("Done")');check('research chart and formula',lambda:expect(page.locator('#sf4r-output .chart').count()==2));page.locator('#sf4r-sim').click();page.wait_for_function('document.querySelector("#sf4r-status").textContent.includes("Simulation complete")');check('research simulation',lambda:expect(page.locator('#sf4r-output .chart').count()==3));page.locator('[data-page="portfolio"]').click();page.wait_for_selector('#view .pagehead');check('legacy portfolio render',lambda:expect(page.locator('#view').inner_text()!=''))
 check('no uncaught JS errors',lambda:expect(not errors));browser.close()
result={'passed':sum(x['status']=='PASS' for x in report),'failed':sum(x['status']=='FAIL' for x in report),'checks':report,'pageErrors':errors,'scope':'Headless Chromium, mocked localhost HTTP standalone (not FastAPI); external HTTP blocked, synthetic imported data. Not live provider or FastAPI tests.'};(root/'reports'/'BROWSER_REPORT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2));raise SystemExit(bool(result['failed']))
