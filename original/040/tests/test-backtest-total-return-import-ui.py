from pathlib import Path
from playwright.sync_api import sync_playwright
import datetime, json
root=Path(__file__).resolve().parents[1]
rows=[]
for i,d in enumerate(['2025-01-02','2025-01-03','2025-01-06']):
    c=[100,99,101][i]
    rows.append({'date':d,'open':c,'high':c+1,'low':c-1,'close':c,'volume':1000})
run={'id':'saved-run-ui-1','ticker':'SBER','strategy':'SMA','strategyId':'SMA-20-50','initialCapital':100000,'finalEquity':106000,'startDate':'2025-01-02','endDate':'2025-01-06','equity':[{'date':'2025-01-02','value':100000},{'date':'2025-01-06','value':106000}]}
errors=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page()
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:8766/MOEX_StockForecast.html')
    page.wait_for_function("typeof store!=='undefined' && store!==null && typeof SF4Dividend!=='undefined'",timeout=30000)
    page.evaluate("async x=>{await commitStoreMutation(b=>({...b,importedData:{...b.importedData,SBER:x.rows},backtestRuns:[x.run,...(b.backtestRuns||[])]}))}",{'rows':rows,'run':run})
    page.locator('[data-page="portfolioLab"]').click()
    page.wait_for_selector('#pl-tr-saved')
    page.wait_for_function("document.querySelector('#pl-tr-saved').options.length>1",timeout=10000)
    page.locator('#pl-tr-saved').select_option('saved-run-ui-1')
    page.locator('#pl-tr-load').click()
    page.wait_for_function("document.querySelector('#pl-tr-backtest').value.includes('SMA-20-50')")
    assert page.locator('#pl-tr-prices').input_value().find('2025-01-06')>=0
    assert 'unverified' in page.evaluate("SF4Dividend.prepareSavedBacktest(JSON.parse(document.querySelector('#pl-tr-backtest').value),JSON.parse(document.querySelector('#pl-tr-prices').value).rows).source.verified===false ? 'unverified':'verified'")
    page.locator('#pl-tr-dividends').fill('[{"exDate":"2025-01-03","amount":2,"currency":"RUB","knownDate":"2025-01-02","source":"test-fixture"}]')
    page.locator('#pl-tr-run').click()
    page.wait_for_function("document.querySelector('#pl-tr-status').textContent.includes('рассчитано')")
    assert page.locator('#pl-tr-output table tbody tr').count()>=7
    assert not errors,errors
    print(json.dumps({'status':'PASS','checks':6,'browser':'Chromium','scope':'file:// standalone, synthetic saved run and imported OHLC; no real API/network'},ensure_ascii=False))
    browser.close()
