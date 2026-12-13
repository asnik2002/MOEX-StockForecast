from pathlib import Path
import json,time
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
report={'status':'FAIL','checks':[],'pageErrors':[],'consoleErrors':[],'attemptRows':[]}
def wait_text(locator,needle,timeout=10):
    end=time.time()+timeout
    last=''
    while time.time()<end:
        try:last=locator.inner_text(timeout=1000)
        except Exception:pass
        if needle in last:return last
        time.sleep(.05)
    raise AssertionError(f'Expected {needle!r}; got {last!r}')
def open_page(browser):
    context=browser.new_context(viewport={'width':1440,'height':1000},locale='ru-RU')
    page=context.new_page()
    page.on('pageerror',lambda e: report['pageErrors'].append(str(e)))
    page.on('console',lambda m: report['consoleErrors'].append(m.text) if m.type=='error' else None)
    page.evaluate("""(()=>{const NativeURL=window.URL;window.URL=new Proxy(NativeURL,{construct(target,args){if(args.length>1&&(args[1]==='about:blank'||args[1]===''))args[1]='http://127.0.0.1:8765/';return Reflect.construct(target,args)}})})()""")
    page.set_content((ROOT/'MOEX_StockForecast.html').read_text(encoding='utf-8'),wait_until='domcontentloaded',timeout=30000)
    page.locator('[data-page="datapolicy"]').wait_for(state='visible',timeout=15000)
    page.locator('[data-page="datapolicy"]').click(force=True)
    page.locator('#d-probe').wait_for(state='visible',timeout=10000)
    return context,page
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    # Isolated context 1: deterministic HTTP 429.
    context,page=open_page(browser)
    assert 'Диагностика MOEX ISS' in page.locator('#view').inner_text()
    report['checks'].append('diagnostics_ui_render')
    page.route('https://iss.moex.com/**',lambda route: route.fulfill(status=429,headers={'Content-Type':'application/json','Retry-After':'30'},body='{}'))
    page.locator('#d-probe').click()
    wait_text(page.locator('#d-probe-status'),'HTTP 429')
    row=page.locator('#d-attempts tr').first.inner_text()
    assert 'index.json' in row and '429' in row and 'HTTP_429' in row,row
    report['attemptRows'].append(row)
    report['checks'].append('http_429_diagnostic_and_journal')
    context.close()
    # Isolated context 2: network failure, with no inherited cooldown.
    context,page=open_page(browser)
    page.route('https://iss.moex.com/**',lambda route: route.abort('failed'))
    page.locator('#d-probe').click()
    wait_text(page.locator('#d-probe-status'),'DNS, TLS-сертификат, CORS')
    row=page.locator('#d-attempts tr').first.inner_text()
    assert 'NETWORK_CORS_TLS_DNS' in row,row
    report['attemptRows'].append(row)
    report['checks'].append('network_failure_classification')
    context.close()
    report['status']='PASS' if not report['pageErrors'] else 'FAIL'
    browser.close()
(ROOT/'reports'/'BROWSER_PROVIDER_STAGE65_5.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
