from pathlib import Path
import json
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
report={'status':'FAIL','checks':[],'pages':[],'pageErrors':[],'consoleErrors':[],'expectedBlockedExternal':[]}
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport={'width':1440,'height':1000},locale='ru-RU')
    cdp=page.context.new_cdp_session(page)
    cdp.send('Profiler.enable')
    cdp.send('Profiler.startPreciseCoverage',{'callCount':True,'detailed':True})
    page.route('https://**/*',lambda route: (report['expectedBlockedExternal'].append(route.request.url),route.abort()))
    page.on('pageerror',lambda e: report['pageErrors'].append(str(e)))
    page.on('console',lambda m: report['consoleErrors'].append(m.text) if m.type=='error' else None)
    page.evaluate("""(()=>{const NativeURL=window.URL;window.URL=new Proxy(NativeURL,{construct(target,args){if(args.length>1&&(args[1]==='about:blank'||args[1]===''))args[1]='http://127.0.0.1:8765/';return Reflect.construct(target,args)}})})()""")
    page.set_content((ROOT/'MOEX_StockForecast.html').read_text(encoding='utf-8'),wait_until='domcontentloaded',timeout=30000)
    page.wait_for_function("typeof store==='object' && store!==null",timeout=15000)
    buttons=page.locator('[data-page]')
    names=page.locator('[data-page]').evaluate_all("els=>els.map(e=>e.getAttribute('data-page'))")
    report['navCount']=len(names)
    for name in names:
        try:
            page.locator(f'[data-page="{name}"]').click(force=True,timeout=4000)
            page.wait_for_function("p=>currentPage===p",arg=name,timeout=5000)
            page.wait_for_timeout(80)
            txt=page.locator('#view').inner_text(timeout=3000)
            if name=='graphs':
                frame=page.locator('#stockChartsFrame')
                if frame.count()!=1: raise AssertionError('charts iframe missing')
                chart_text=page.frame_locator('#stockChartsFrame').locator('body').inner_text(timeout=3000)
                if 'Российские акции' not in chart_text: raise AssertionError('chart iframe did not initialize')
                txt=chart_text
            if not txt.strip(): raise AssertionError('empty page')
            report['pages'].append({'id':name,'status':'PASS','textChars':len(txt)})
        except Exception as e:
            report['pages'].append({'id':name,'status':'FAIL','error':str(e)[:500]})
    coverage=cdp.send('Profiler.takePreciseCoverage').get('result',[])
    total_functions=executed_functions=0
    for script in coverage:
        for fn in script.get('functions',[]):
            total_functions+=1
            ranges=fn.get('ranges',[])
            if ranges and ranges[0].get('count',0)>0: executed_functions+=1
    report['runtimeCoverage']={'functions':total_functions,'executedFunctions':executed_functions,'functionPct':round(100*executed_functions/total_functions,2) if total_functions else None,'branchCoverage':'NOT_MEASURED','note':'Chromium precise function coverage after navigation through all 29 pages; not a branch-coverage claim.'}
    report['status']='PASS' if len(report['pages'])==report['navCount'] and all(x['status']=='PASS' for x in report['pages']) and not report['pageErrors'] else 'FAIL'
    browser.close()
(ROOT/'reports'/'BROWSER_ALL_PAGES_STAGE65_5.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False,indent=2))
