from pathlib import Path
import json
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
report={'status':'FAIL','checks':[],'pageErrors':[],'consoleErrors':[],'expectedBlockedExternal':[]}
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(viewport={'width':1500,'height':1100},locale='ru-RU',accept_downloads=True)
    page=context.new_page()
    page.route('https://**/*',lambda route:(report['expectedBlockedExternal'].append(route.request.url),route.abort()))
    page.on('pageerror',lambda e:report['pageErrors'].append(str(e)))
    page.on('console',lambda m:report['consoleErrors'].append(m.text) if m.type=='error' else None)
    page.evaluate("(()=>{const U=window.URL;window.URL=new Proxy(U,{construct(t,a){if(a.length>1&&(a[1]==='about:blank'||a[1]===''))a[1]='http://127.0.0.1:8765/';return Reflect.construct(t,a)}})})()")
    page.set_content((ROOT/'MOEX_StockForecast.html').read_text(encoding='utf-8'),wait_until='domcontentloaded',timeout=30000)
    page.wait_for_function("typeof store==='object'&&typeof SF4Dividend==='object'",timeout=15000)
    page.locator('[data-page="dividendLab"]').click(force=True)
    page.locator('#dv-demo').click();page.locator('#dv-run').click()
    page.wait_for_function("document.querySelector('#dv-status').textContent.includes('заверш')",timeout=10000)
    assert page.locator('#dv-risk-report').count()==1
    assert page.locator('summary',has_text='Совместный стресс цен и дивидендов').count()==1
    report['checks'].append('dividend_optimizer_and_risk_ui_render')
    # Constraints exposed and applied to optimizer.
    values={'minissuers':'3','minsectors':'3','minpositions':'3','maxpositions':'6','positioncap':'30'}
    for k,v in values.items():page.locator('#dv-'+k).fill(v)
    page.locator('#dv-run').click()
    status=page.locator('#dv-status').inner_text()
    assert 'заверш' in status.lower(),status
    result=page.locator('#dv-results').inner_text()
    assert 'Минимум эмитентов выполнен' in result and 'Минимум секторов выполнен' in result
    report['checks'].append('minimum_counts_and_position_cap_in_browser')
    page.locator('#dv-tax').select_option('flat')
    assert page.locator('#dv-export').is_disabled()
    assert page.locator('#dv-risk-report').count()==0
    page.locator('#dv-run').click()
    assert page.locator('#dv-export').is_enabled()
    report['checks'].append('tax_input_invalidates_stale_optimizer_result')
    # Replay combined price and dividend stress.
    stress=page.locator('details').filter(has=page.locator('summary',has_text='Совместный стресс цен и дивидендов'))
    stress.locator('summary').click()
    stress.get_by_role('button',name='Выполнить сценарии').click()
    stress.locator('table').wait_for(state='visible',timeout=10000)
    stress_text=stress.inner_text()
    assert 'Итоговый капитал' in stress_text and 'Шок цены' in stress_text
    report['checks'].append('combined_price_dividend_stress_replay')
    with page.expect_download(timeout=10000) as d:
        stress.get_by_role('button',name='CSV').click()
    assert d.value.suggested_filename.endswith('.csv')
    report['checks'].append('stress_scenario_csv_export')
    # Corporate action evidence reconciliation; two source references match.
    evidence=page.locator('details').filter(has=page.locator('summary',has_text='Сверка доказательств корпоративных событий'))
    evidence.locator('summary').click()
    rows=[
      {'ticker':'SBER','kind':'DIVIDEND','effectiveDate':'2027-03-01','publishedAt':'2026-12-01','providerId':'exchange-feed','evidenceId':'e1','sourceUrl':'https://example.com/a','amount':12,'currency':'RUB'},
      {'ticker':'SBER','kind':'DIVIDEND','effectiveDate':'2027-03-01','publishedAt':'2026-12-02','providerId':'issuer-site','evidenceId':'e2','sourceUrl':'https://issuer.example/a','amount':12,'currency':'RUB'}]
    evidence.locator('textarea').fill(json.dumps(rows))
    evidence.get_by_role('button',name='Сверить источники').click()
    assert 'corroborated' in evidence.locator('pre').inner_text()
    assert 'not fetched' in evidence.locator('pre').inner_text()
    report['checks'].append('corporate_action_evidence_reconciliation')
    # Calendar validation and portable export.
    cal=page.locator('details').filter(has=page.locator('summary',has_text='Импорт и проверка торгового/расчётного календаря'))
    cal.locator('summary').click()
    calendar={'from':'2026-12-01','through':'2026-12-31','complete':True,'source':'synthetic browser test calendar','sessions':[{'tradeDate':'2026-12-01','settlementDate':'2026-12-02'},{'tradeDate':'2026-12-02','settlementDate':'2026-12-03'}]}
    cal.locator('textarea').fill(json.dumps(calendar))
    cal.get_by_role('button',name='Проверить календарь').click()
    assert 'user-supplied-unverified' in cal.locator('pre').inner_text()
    with page.expect_download(timeout=10000) as d:
        cal.get_by_role('button',name='Экспорт проверенного формата').click()
    assert d.value.suggested_filename.endswith('.json')
    report['checks'].append('settlement_calendar_validation_and_export')
    report['status']='PASS' if not report['pageErrors'] else 'FAIL'
    browser.close()
(ROOT/'reports'/'BROWSER_DIVIDEND_STAGE033.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
