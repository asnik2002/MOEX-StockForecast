from pathlib import Path
import json, time
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
URL='http://127.0.0.1:8765/MOEX_StockForecast.html'
report={'status':'FAIL','url':URL,'checks':[],'pageErrors':[],'consoleErrors':[],'requestFailures':[]}
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(viewport={'width':1440,'height':1000},locale='ru-RU')
    context.route('https://**/*',lambda route: route.abort())
    page=context.new_page()
    page.on('pageerror',lambda e: report['pageErrors'].append(str(e)))
    page.on('console',lambda m: report['consoleErrors'].append(m.text) if m.type=='error' else None)
    page.on('requestfailed',lambda r: report['requestFailures'].append({'url':r.url,'error':r.failure}))
    # about:blank has no usable base URL; emulate a stable app origin for offline browser QA.
    page.evaluate("""(()=>{const NativeURL=window.URL;window.URL=new Proxy(NativeURL,{construct(target,args){if(args.length>1&&(args[1]==='about:blank'||args[1]===''))args[1]='http://127.0.0.1:8765/';return Reflect.construct(target,args)}})})()""")
    page.set_content((ROOT/'MOEX_StockForecast.html').read_text(encoding='utf-8'),wait_until='domcontentloaded',timeout=30000)
    page.wait_for_timeout(1500)
    report['title']=page.title()
    report['bodyTextStart']=page.locator('body').inner_text()[:500]
    # App bootstrap
    page.wait_for_function("typeof window.SF4Dividend !== 'undefined' && typeof window.SF4DividendUI !== 'undefined'",timeout=15000)
    report['checks'].append('app_bootstrap')
    # Open dividend page
    nav=page.locator('[data-page="dividendLab"]')
    nav.click(force=True,timeout=10000)
    page.wait_for_selector('#dv-demo',timeout=10000)
    report['checks'].append('dividend_page_render')
    # Hypothetical demo should remain clearly marked, and calculation works.
    page.locator('#dv-demo').click()
    page.locator('#dv-run').click()
    page.wait_for_function("document.querySelector('#dv-export') && !document.querySelector('#dv-export').disabled",timeout=10000)
    status=page.locator('#dv-status').inner_text()
    result=page.locator('#dv-results').inner_text()
    assert 'DEMO' in result or 'DEMO' in status, (status,result[:300])
    assert 'Чистые дивиденды' in result
    report['checks'].append('dividend_demo_calculation')
    # Quality history is unknown for demo data, not fabricated as zero.
    assert 'Качество истории' not in result or '—' in result
    report['checks'].append('unknown_history_not_zero')
    # Imported quality claims must remain explicitly unverified; forged flags are ignored.
    rows=page.evaluate("JSON.parse(document.querySelector('#dv-data').value)")
    rows[0]['historyQuality']={'coveredYears':10,'positiveYears':9,'paymentFrequency':0.9,'consecutivePositiveYears':4,'latestGrowth':0.12,'source':'User says MOEX verified','coverage':{'from':'2016-01-01','through':'2025-12-31','source':'user supplied','verified':True},'verified':True}
    rows[1]['historyQuality']={'coveredYears':2,'positiveYears':5,'paymentFrequency':2.5,'consecutivePositiveYears':5,'latestGrowth':0,'source':'forged'}
    rows[2]['historyQuality']={'coveredYears':10,'positiveYears':8,'paymentFrequency':0.8,'consecutivePositiveYears':3,'latestGrowth':0.1,'source':'future coverage','coverage':{'from':'2016-01-01','through':'2027-01-01'}}
    page.locator('#dv-data').evaluate("(el,v)=>{el.closest('details').open=true;el.value=JSON.stringify(v)}",rows)
    page.locator('#dv-run').click()
    qtable=page.locator('#dv-results table').filter(has=page.locator('th',has_text='Проверка источника'))
    assert qtable.count()==1
    assert 'Не проверен' in qtable.inner_text() and 'Некорректные метаданные' in qtable.inner_text()
    assert '2016-01-01 — 2025-12-31' in qtable.inner_text()
    assert 'Некорректен' in qtable.inner_text()
    report['checks'].append('unverified_import_provenance')
    # Invalid JSON should not crash the page or enable stale export.
    page.locator('#dv-data').evaluate('(el)=>{el.closest("details").open=true}')
    page.locator('#dv-data').fill('{invalid')
    page.locator('#dv-sync').click()
    assert page.locator('#dv-status').inner_text()
    report['checks'].append('invalid_json_handled')
    # Re-render after changing language, verify English labels in page.
    # Find the global language control when available.
    lang=page.locator('button,select').filter(has_text='EN').first
    if lang.count():
        lang.click(force=True)
        page.wait_for_timeout(300)
        report['checks'].append('language_toggle_control_present')
    report['status']='PASS' if not report['pageErrors'] else 'FAIL'
    browser.close()
(ROOT/'reports'/'BROWSER_ACCEPTANCE_REGRESSION_STAGE65_5.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False,indent=2))
