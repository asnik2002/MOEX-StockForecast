from pathlib import Path
import json
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
report={'status':'FAIL','checks':[],'pageErrors':[],'consoleErrors':[],'expectedBlockedExternalConsoleErrors':[],'mockedExternal':[]}
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(viewport={'width':1500,'height':1100},locale='ru-RU',accept_downloads=True)
    page=context.new_page()
    div_state={'amount':40}
    cal_state={'reason':'N','updated':'2025-12-01 10:00:00'}
    def route_div(route):
        report['mockedExternal'].append(route.request.url)
        route.fulfill(status=200,content_type='application/json',body=json.dumps({'dividends':{'columns':['secid','isin','registryclosedate','value','currencyid'],'data':[['SBER','RU0009029540','2026-06-01',div_state['amount'],'RUB']]}}))
    def route_calendar(route):
        report['mockedExternal'].append(route.request.url)
        route.fulfill(status=200,content_type='application/json',body=json.dumps({'off_days':{'columns':['tradedate','is_traded','trade_session_date','reason','updatetime'],'data':[['2026-01-01',0,None,'H','2025-12-01 10:00:00'],['2026-01-02',1,None,cal_state['reason'],cal_state['updated']],['2026-01-03',1,'2026-01-05','W','2025-12-01 10:00:00']]}}))
    def route_settle(route):
        report['mockedExternal'].append(route.request.url)
        route.fulfill(status=200,content_type='application/json',body=json.dumps({'settlecodes':{'columns':['tradedate','settlecode','title','settledate','settledate2','updatetime'],'data':[['2026-12-12','T1','T+1','2026-12-15',None,'2026-12-11 18:00:00']]}}))
    page.route('https://**/*',lambda route:route.abort())
    page.route('https://iss.moex.com/iss/securities/SBER/dividends.json*',route_div)
    page.route('https://iss.moex.com/iss/calendars/stock.json*',route_calendar)
    page.route('https://iss.moex.com/iss/calendars/stock/session/settlecodes.json*',route_settle)
    page.on('pageerror',lambda e:report['pageErrors'].append(str(e)))
    def on_console(m):
        if m.type=='error':
            if 'net::ERR_FAILED' in m.text: report['expectedBlockedExternalConsoleErrors'].append(m.text)
            else: report['consoleErrors'].append(m.text)
    page.on('console',on_console)
    page.evaluate("(()=>{const U=window.URL;window.URL=new Proxy(U,{construct(t,a){if(a.length>1&&(a[1]==='about:blank'||a[1]===''))a[1]='http://127.0.0.1:8765/';return Reflect.construct(t,a)}})})()")
    page.set_content((ROOT/'MOEX_StockForecast.html').read_text(encoding='utf-8'),wait_until='domcontentloaded',timeout=30000)
    page.wait_for_function("typeof store==='object'&&typeof SF4Dividend==='object'&&typeof SF4Multi==='object'",timeout=15000)
    # Dividend UI: optimizer and official ISS data adapters.
    page.locator('[data-page="dividendLab"]').click(force=True)
    page.locator('#dv-demo').click();page.locator('#dv-run').click()
    page.wait_for_function("document.querySelector('#dv-status').textContent.includes('заверш')",timeout=10000)
    assert page.locator('summary',has_text='Официальные данные MOEX ISS').count()==1
    official=page.locator('details').filter(has=page.locator('summary',has_text='Официальные данные MOEX ISS'))
    official.locator('summary').click()
    official.locator('input[aria-label="MOEX SECID"]').fill('SBER')
    official.get_by_role('button',name='Загрузить историю дивидендов ISS').click()
    page.wait_for_function("el=>el.textContent.includes('registry-date dividend history')",arg=official.locator('pre').element_handle(),timeout=10000)
    official.get_by_role('button',name='Сравнить с предыдущим снимком').click()
    first=json.loads(official.locator('pre').inner_text())
    assert first['summary']['inserted']==1 and first['events'][0]['knownAt'] is None
    report['checks'].append('official_moex_iss_dividend_adapter_and_snapshot_insert')
    official.locator('textarea[aria-label="Предыдущий снимок корпоративных событий JSON"]').fill(json.dumps(first))
    div_state['amount']=45
    official.get_by_role('button',name='Загрузить историю дивидендов ISS').click()
    page.wait_for_timeout(100)
    official.get_by_role('button',name='Сравнить с предыдущим снимком').click()
    second=json.loads(official.locator('pre').inner_text())
    assert second['summary']['updated']==1
    report['checks'].append('corporate_action_snapshot_update_history')
    # Calendar and settlement-code endpoints, both mocked at the fixed official host.
    official.locator('input[type="date"]').nth(0).fill('2026-01-01')
    official.locator('input[type="date"]').nth(1).fill('2026-01-03')
    official.get_by_role('button',name='Загрузить календарь MOEX').click()
    page.wait_for_function("el=>el.textContent.includes('MOEX ISS official stock trading-day calendar')",arg=official.locator('pre').element_handle(),timeout=10000)
    cal=json.loads(official.locator('pre').inner_text())
    assert cal['coverageComplete'] is True and cal['settlementDatesIncluded'] is False
    report['checks'].append('official_moex_stock_calendar_pagination_and_coverage')
    official.locator('textarea[aria-label*="Предыдущий снимок календаря"]').fill('null')
    official.get_by_role('button',name='Сравнить изменения календаря').click()
    cal_snapshot=json.loads(official.locator('pre').inner_text())
    assert cal_snapshot['version']==1 and len(cal_snapshot['changes'])==0
    official.locator('textarea[aria-label*="Предыдущий снимок календаря"]').fill(json.dumps(cal_snapshot))
    cal_state['reason']='T';cal_state['updated']='2026-01-04 10:00:00'
    official.get_by_role('button',name='Загрузить календарь MOEX').click()
    page.wait_for_function("el=>el.textContent.includes('MOEX ISS official stock trading-day calendar')",arg=official.locator('pre').element_handle(),timeout=10000)
    official.get_by_role('button',name='Сравнить изменения календаря').click()
    cal_diff=json.loads(official.locator('pre').inner_text())
    assert cal_diff['summary']['updated']==1
    report['checks'].append('official_calendar_snapshot_change_tracking')
    official.locator('input[type="date"]').nth(2).fill('2026-12-12')
    official.get_by_role('button',name='Загрузить коды расчётов').click()
    page.wait_for_function("el=>el.textContent.includes('Settlement dates are specific')",arg=official.locator('pre').element_handle(),timeout=10000)
    codes=json.loads(official.locator('pre').inner_text())
    assert codes['codes'][0]['settlementDate']=='2026-12-15'
    report['checks'].append('official_moex_settlement_code_adapter')
    # Portfolio lab: FX stress and historical path-risk integration.
    page.locator('[data-page="portfolioLab"]').click(force=True)
    page.locator('#mc-fx-example').click()
    page.locator('#mc-value').click()
    out=page.locator('#mc-result').inner_text()
    assert 'historicalPathRisk' in out and 'portfolioFxStress' in out and 'componentReconciliationError' in out
    report['checks'].append('multicurrency_historical_var_es_drawdown_and_fx_stress_ui')
    report['status']='PASS' if not report['pageErrors'] and not report['consoleErrors'] else 'FAIL'
    browser.close()
(ROOT/'reports'/'BROWSER_STAGE034.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
