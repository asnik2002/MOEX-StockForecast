from pathlib import Path
import json, shutil, sys
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1];html=root/'MOEX_StockForecast.html';out=root/'reports'/'BROWSER_ACCEPTANCE_036.json';results=[];page_errors=[];console_errors=[]
def case(name,fn):
 try:
  detail=fn();results.append({'name':name,'status':'PASS','detail':detail});print('PASS',name,detail or '',flush=True)
 except Exception as e:
  results.append({'name':name,'status':'FAIL','detail':str(e)[:1800]});print('FAIL',name,str(e)[:500],flush=True)
def save():out.write_text(json.dumps({'candidate':'MOEX_StockForecast_036','cases':results,'pageErrors':page_errors,'consoleErrors':console_errors,'liveExternalRequests':'MOCKED_OR_BLOCKED','scope':'Actual packaged HTML loaded into isolated Chromium DOM using offline storage/network shims. Web Locks API path tested with a serializing API shim; native cross-tab browser locking and live APIs not claimed.'},ensure_ascii=False,indent=2))
shim=r'''<script>
window.__storage={};for(const k of ['localStorage','sessionStorage'])Object.defineProperty(window,k,{configurable:true,value:{getItem:k=>Object.hasOwn(__storage,k)?__storage[k]:null,setItem:(k,v)=>{__storage[k]=String(v)},removeItem:k=>delete __storage[k],key:i=>Object.keys(__storage)[i],get length(){return Object.keys(__storage).length}}});Object.defineProperty(window,'indexedDB',{configurable:true,value:undefined});
const NativeURL=URL;window.URL=class extends NativeURL{constructor(u,b){super(u,b==='about:blank'?'https://fixture.invalid/':b)}};
window.fetch=async(input,init={})=>new Response('{}',{status:503,headers:{'Content-Type':'application/json'}});
const __tails=new Map();Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(name,opts,cb)=>{const prev=__tails.get(name)||Promise.resolve();const next=prev.then(cb,cb);__tails.set(name,next.then(()=>undefined,()=>undefined));return next}}});
</script>'''
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage']);context=browser.new_context(viewport={'width':1440,'height':1000},accept_downloads=True);page=context.new_page();page.set_default_timeout(10000);page.on('pageerror',lambda e:page_errors.append(str(e)));page.on('console',lambda m:console_errors.append(m.text) if m.type=='error' else None)
 page.set_content(html.read_text(encoding='utf-8').replace('<head>','<head>'+shim,1),wait_until='domcontentloaded',timeout=30000);page.wait_for_function("typeof store!=='undefined' && store && document.querySelector('#view h1')",timeout=20000)
 case('offline startup and navigation registry',lambda:{'title':page.title(),'pages':page.locator('#nav [data-page]').count(),'currentPage':page.evaluate('currentPage')})
 def all_navigation_pages():
  keys=page.locator('#nav [data-page]').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.page)');assert len(keys)==29
  for key in keys:
   page.locator(f'#nav [data-page="{key}"]').click();page.wait_for_function('(k)=>currentPage===k',arg=key);page.wait_for_timeout(30)
   if key=='graphs':assert page.locator('#stockChartsFrame').count()==1
   else:assert page.locator('#view h1').count()==1,(key,page.locator('#view').inner_text()[:300])
  assert not page_errors,page_errors
  return {'pagesVisited':len(keys),'pageErrors':len(page_errors)}
 case('all 29 navigation pages',all_navigation_pages)
 def themes_and_languages():
  page.locator('#nav [data-page="settings"]').click();options=page.locator('#quickTheme option').evaluate_all('(a)=>a.map(x=>x.value)');assert len(options)==10
  for t in options:page.locator('#quickTheme').select_option(t);assert page.locator('body').get_attribute('data-theme')==t
  page.locator('#helpBtn').click();page.locator('#quickLang').select_option('en');assert page.locator('html').get_attribute('lang')=='en';page.locator('#quickLang').select_option('ru');assert page.locator('html').get_attribute('lang')=='ru'
  return {'themes':len(options),'languages':['ru','en']}
 case('ten themes and RU/EN switch',themes_and_languages)
 def portfolio_ui():
  page.locator('#nav [data-page="portfolioLab"]').click();page.wait_for_selector('#mc-profile');assert page.locator('#mc-adapt-backtest').count()==1
  profile={'base':'RUB','asOf':'2026-01-02','rows':[{'id':'1','date':'2026-01-01','type':'DEPOSIT','currency':'RUB','amount':100000},{'id':'2','date':'2026-01-01','type':'FX','currency':'RUB','amount':50000,'toCurrency':'USD','toAmount':500},{'id':'3','date':'2026-01-01','type':'BUY','currency':'USD','ticker':'AAA','quantity':5,'price':80}],'marks':[{'date':'2026-01-01','prices':{'USD:AAA':80},'fx':{'USD':100}},{'date':'2026-01-02','prices':{'USD:AAA':90},'fx':{'USD':110}}],'risk':{'confidence':.95,'annualPeriods':252,'annualRiskFree':0},'backtestAdapter':{'id':'BT-036-BROWSER','strategyId':'STR-001','equity':[{'date':'2026-01-01','value':100000,'positionQuantity':0},{'date':'2026-01-02','value':110000,'positionQuantity':100},{'date':'2026-01-03','value':115000,'positionQuantity':100}]},'backtestAdapterOptions':{'baseCurrency':'RUB','flowConvention':'END_OF_PERIOD','accounting':{'feesIncluded':True,'taxesIncluded':True,'dividendsIncluded':True},'minObservations':2}}
  page.locator('#mc-profile').fill(json.dumps(profile));page.locator('#mc-value').click();result=json.loads(page.locator('#mc-result').inner_text());assert result['performanceAttribution']['reconciled'] is True;assert result['backtestAdapterResult']['accountingStatus']=='net-accounting-flags-declared';assert abs(result['performanceAttribution']['periods'][0]['investmentPnl']-10500)<1e-6
  page.locator('#mc-adapt-backtest').click();adapted=json.loads(page.locator('#mc-result').inner_text())['backtestAdapterResult'];assert adapted['strategyId']=='STR-001'
  return {'twr':result['performance']['twr'],'localPnl':result['performanceAttribution']['periods'][0]['localCurrencyComponent'],'fxPnl':result['performanceAttribution']['periods'][0]['fxComponent'],'adapter':adapted['accountingStatus']}
 case('DIV-05.13/05.14 portfolio UI and calculation',portfolio_ui)
 def dividend_tools():
  page.locator('#nav [data-page="dividendLab"]').click();page.wait_for_function("document.querySelector('#view').innerText.includes('Импорт пакета корпоративных событий эмитента')")
  feed=page.locator('#view details').filter(has_text='Импорт пакета корпоративных событий эмитента').last;feed.locator('summary').click();feed.locator('button').filter(has_text='Проверить пакет событий').click();feed_text=feed.locator('pre').inner_text();assert 'authentication' in feed_text and 'not-performed' in feed_text
  split=page.locator('#view details').filter(has_text='Историческое воспроизведение сплитов с knownAt').last;split.locator('summary').click();sample={'rows':[{'date':'2026-01-01','close':100,'volume':1000},{'date':'2026-01-02','close':50,'volume':2000}],'splits':[{'id':'S1','ticker':'AAA','effectiveDate':'2026-01-02','ratio':2,'knownAt':'2026-01-01T09:00:00Z','source':'test issuer'}],'asOfDates':['2026-01-02']};split.locator('textarea').fill(json.dumps(sample));split.locator('button').click();split_text=split.locator('pre').inner_text();assert 'adjustedRows' in split_text and '50' in split_text
  cal=page.locator('#view details').filter(has_text='Проверка полноты и версий инструментального календаря расчётов').last;cal.locator('summary').click();calendar={'schema':'moex-stockforecast.instrument-settlement-calendar','schemaVersion':1,'complete':True,'source':'browser fixture','from':'2026-01-01','through':'2026-01-31','sessions':[{'tradeDate':'2026-01-05','settlementDate':'2026-01-06','ticker':'AAA','securityType':'share','settleCode':'T1','market':'shares','board':'TQBR','currency':'RUB'}]};cal.locator('textarea').nth(0).fill(json.dumps(calendar));cal.locator('button').filter(has_text='Проверить календарь').click();assert 'sessionRows' in cal.locator('pre').inner_text()
  return {'issuerFeed':'validated','splitReplay':'validated','settlementCalendar':'validated'}
 case('DATA-08.5/08.6 and DATA-10.4 dividend laboratory UI',dividend_tools)
 def writer_lock():
  before=page.evaluate('store.settings.language');code="commitStoreMutation(base=>({...base,settings:{...base.settings,language:base.settings.language==='ru'?'en':'ru'}}))";page.evaluate("Promise.all(["+code+","+code+"])");after=page.evaluate('store.settings.language');mode=page.evaluate('window.__SF4_STORE_WRITER_LOCK_STATUS');assert before==after;assert mode=='web-locks-exclusive';return {'before':before,'after':after,'mode':mode,'test':'serializing Web Locks API shim'}
 case('QA-036.3 writer lock integration path',writer_lock)
 def direct_engines():
  return page.evaluate("""()=>({split:typeof SF4Dividend.replaySplitAdjustmentsAsOf,feed:typeof SF4Dividend.importIssuerCorporateActionFeed,settlement:typeof SF4ISS.importInstrumentSettlementCalendar,backtest:typeof SF4Multi.adaptBacktestToMulticurrency})""")
 case('embedded engines and public APIs',direct_engines)
 save();browser.close()
if page_errors:print('PAGE ERRORS',page_errors,flush=True)
if console_errors:print('CONSOLE ERRORS',console_errors[:20],flush=True)
save()
if any(x['status']=='FAIL' for x in results) or page_errors:sys.exit(1)
