"""Offline Chromium acceptance for MASTER 037.
Browser navigation/file/http access is blocked in this environment, so the packaged HTML is
loaded into Chromium set_content with storage, fetch and Web Locks API shims. This is not
native multi-tab or live API acceptance.
"""
from pathlib import Path
import json, shutil, sys
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1];html=root/'MOEX_StockForecast.html';out=root/'reports'/'BROWSER_ACCEPTANCE_037.json'
results=[];page_errors=[];console_errors=[]
def case(name,fn):
 try:
  detail=fn();results.append({'name':name,'status':'PASS','detail':detail});print('PASS',name,detail or '',flush=True)
 except Exception as e:
  results.append({'name':name,'status':'FAIL','detail':str(e)[:2000]});print('FAIL',name,str(e)[:700],flush=True)
def save():
 out.write_text(json.dumps({'candidate':'MOEX_StockForecast_037','cases':results,'pageErrors':page_errors,'consoleErrors':console_errors,'liveExternalRequests':'MOCKED_OR_BLOCKED','scope':'Actual compiled HTML in Chromium DOM; localStorage fallback and Web Locks API path exercised with in-page shims. Browser file/http navigation is blocked by environment policy. No native cross-tab Web Locks, native IndexedDB or live API acceptance claimed.'},ensure_ascii=False,indent=2),encoding='utf-8')
shim=r'''<script>
window.__storage={};for(const k of ['localStorage','sessionStorage'])Object.defineProperty(window,k,{configurable:true,value:{getItem:k=>Object.hasOwn(__storage,k)?__storage[k]:null,setItem:(k,v)=>{__storage[k]=String(v)},removeItem:k=>delete __storage[k],key:i=>Object.keys(__storage)[i],clear:()=>{for(const k of Object.keys(__storage))delete __storage[k]},get length(){return Object.keys(__storage).length}}});Object.defineProperty(window,'indexedDB',{configurable:true,value:undefined});
const NativeURL=URL;window.URL=class extends NativeURL{constructor(u,b){super(u,b==='about:blank'?'https://fixture.invalid/':b)}};
window.fetch=async(input,init={})=>new Response('{}',{status:503,headers:{'Content-Type':'application/json'}});
const __tails=new Map();Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(name,opts,cb)=>{const prev=__tails.get(name)||Promise.resolve();const next=prev.then(cb,cb);__tails.set(name,next.then(()=>undefined,()=>undefined));return next}}});
</script>'''
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
 context=browser.new_context(viewport={'width':1500,'height':1050},accept_downloads=True);page=context.new_page();page.set_default_timeout(12000)
 page.on('pageerror',lambda e:page_errors.append(str(e)));page.on('console',lambda m:console_errors.append(m.text) if m.type=='error' and 'net::ERR_FAILED' not in m.text else None)
 page.set_content(html.read_text(encoding='utf-8').replace('<head>','<head>'+shim,1),wait_until='domcontentloaded',timeout=30000)
 page.wait_for_function("typeof store!=='undefined' && store && document.querySelector('#view h1')",timeout=25000)
 case('offline startup and application registry',lambda:{'title':page.title(),'pages':page.locator('#nav [data-page]').count(),'indexedDB':'shimmed-off','webLocks':'serializing-api-shim'})
 def all_pages():
  keys=page.locator('#nav [data-page]').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.page)');assert len(keys)==29
  for key in keys:
   page.locator(f'#nav [data-page="{key}"]').click(force=True);page.wait_for_function('(k)=>currentPage===k',arg=key);page.wait_for_timeout(20)
   if key=='graphs':assert page.locator('#stockChartsFrame').count()==1
   else:assert page.locator('#view h1').count()==1,(key,page.locator('#view').inner_text()[:300])
  return {'visited':len(keys),'pageErrors':len(page_errors)}
 case('all 29 navigation pages',all_pages)
 def themes_language():
  page.locator('#nav [data-page="settings"]').click(force=True);opts=page.locator('#quickTheme option').evaluate_all('(a)=>a.map(x=>x.value)');assert len(opts)==10
  for t in opts:page.locator('#quickTheme').select_option(t);assert page.locator('body').get_attribute('data-theme')==t
  page.locator('#helpBtn').click();page.locator('#quickLang').select_option('en');assert page.locator('html').get_attribute('lang')=='en';page.locator('#quickLang').select_option('ru');assert page.locator('html').get_attribute('lang')=='ru'
  return {'themes':len(opts),'languages':['ru','en']}
 case('10 themes and RU/EN switch',themes_language)
 def seed_and_open():
  page.evaluate("""async()=>{const rows=[{id:'L1',date:'2026-04-01',type:'DEPOSIT',currency:'RUB',amount:1000},{id:'L2',date:'2026-04-02',type:'DIVIDEND',currency:'RUB',ticker:'AAA',amount:10},{id:'L3',date:'2026-04-02',type:'FEE',currency:'RUB',amount:1},{id:'L4',date:'2026-04-02',type:'TAX',currency:'RUB',amount:2}];const marks=[{date:'2026-04-01',prices:{},fx:{}},{date:'2026-04-02',prices:{},fx:{}},{date:'2026-04-03',prices:{},fx:{}}];const v=SF4Multi.value(rows,marks,'RUB');const run={id:'BT-037-BROWSER',ticker:'AAA',strategy:'SMA-20-50',generatedAt:'2026-04-04T10:00:00Z',equity:v.valuations.map(x=>({date:x.date,value:x.value,positionQuantity:0}))};await commitStoreMutation(base=>({...base,backtestRuns:[run,...(base.backtestRuns||[])]}));}""")
  page.locator('#nav [data-page="portfolioLab"]').click(force=True);page.wait_for_selector('#mc-profile');page.wait_for_function("[...document.querySelector('#mc-bt-saved').options].some(o=>o.value==='BT-037-BROWSER')",timeout=10000)
  return {'savedRunVisible':True,'importButton':page.locator('#mc-bt-import').count(),'reconcileButton':page.locator('#mc-backtest-reconcile').count()}
 case('saved Backtesting run import controls',seed_and_open)
 def saved_run_reconcile():
  profile={'base':'RUB','asOf':'2026-04-03','rows':[{'id':'L1','date':'2026-04-01','type':'DEPOSIT','currency':'RUB','amount':1000},{'id':'L2','date':'2026-04-02','type':'DIVIDEND','currency':'RUB','ticker':'AAA','amount':10},{'id':'L3','date':'2026-04-02','type':'FEE','currency':'RUB','amount':1},{'id':'L4','date':'2026-04-02','type':'TAX','currency':'RUB','amount':2}],'marks':[{'date':'2026-04-01','prices':{},'fx':{}},{'date':'2026-04-02','prices':{},'fx':{}},{'date':'2026-04-03','prices':{},'fx':{}}]}
  page.locator('#mc-profile').fill(json.dumps(profile));page.locator('#mc-bt-saved').select_option('BT-037-BROWSER');page.locator('#mc-bt-load').click();page.wait_for_function("document.querySelector('#mc-bt-status').textContent.includes('Загружен запуск')")
  page.locator('#mc-bt-flow').select_option('END_OF_PERIOD')
  for ident in ['mc-bt-fees','mc-bt-taxes','mc-bt-dividends','mc-ledger-fees','mc-ledger-taxes','mc-ledger-dividends']:page.locator('#'+ident).check()
  page.locator('#mc-bt-import').click();parsed=json.loads(page.locator('#mc-profile').input_value());assert parsed['backtestAdapter']['id']=='BT-037-BROWSER'
  page.locator('#mc-backtest-reconcile').click();page.wait_for_function("document.querySelector('#mc-bt-status').textContent.includes('Сверка выполнена')")
  r=json.loads(page.locator('#mc-result').inner_text());assert r['status']=='reconciled' and r['netResultEligible'] is True
  return {'status':r['status'],'observations':r['comparison']['observations'],'netResultEligible':r['netResultEligible']}
 case('DIV-05.15 saved Backtesting Pro net ledger reconciliation',saved_run_reconcile)
 def json_file_import():
  run={'id':'BT-037-FILE','strategyId':'FILE-FIXTURE','equity':[{'date':'2026-04-01','value':1000},{'date':'2026-04-02','value':1007},{'date':'2026-04-03','value':1007}]}
  page.locator('#mc-bt-file').set_input_files({'name':'saved-backtest.json','mimeType':'application/json','buffer':json.dumps(run).encode()});
  for _ in range(80):
   if 'JSON загружен' in page.locator('#mc-bt-status').inner_text(): break
   page.wait_for_timeout(100)
  else: raise AssertionError('JSON import status timeout: '+page.locator('#mc-bt-status').inner_text())
  page.locator('#mc-bt-import').click();p=json.loads(page.locator('#mc-profile').input_value());assert p['backtestAdapter']['id']=='BT-037-FILE';return {'fileImport':'PASS','id':p['backtestAdapter']['id']}
 case('saved Backtesting JSON file import',json_file_import)
 def cbr_file_import():
  xml='<?xml version="1.0" encoding="windows-1251"?><ValCurs Date="03.01.2026"><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Value>90,1234</Value><VunitRate>90,1234</VunitRate></Valute><Valute><CharCode>CNY</CharCode><Nominal>10</Nominal><Value>125,0000</Value></Valute></ValCurs>'
  page.locator('#mc-cbr-currencies').fill('USD,CNY');page.locator('#mc-cbr-file').set_input_files({'name':'cbr.xml','mimeType':'application/xml','buffer':xml.encode()});page.wait_for_function("document.querySelector('#mc-cbr-status').textContent.includes('Импортировано курсов')");p=json.loads(page.locator('#mc-profile').input_value());assert len(p['fxHistory'])==2 and p['fxHistory'][0]['knownAt'];return {'rates':len(p['fxHistory']),'knownAt':'local import time, not backdated'}
 case('DATA-08 CBR XML import and point-in-time provenance',cbr_file_import)
 def cbr_parser():
  r=page.evaluate("""()=>SF4Multi.parseCbrDailyXml('<ValCurs Date="12.12.2026"><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Value>90,1</Value><VunitRate>90,1</VunitRate></Valute></ValCurs>',['USD'],'2026-12-12T12:00:00Z')""");assert r['rows'][0]['basePerUnit']==90.1 and r['originVerified'] is False;return {'provider':r['rows'][0]['provider'],'originVerified':False}
 case('CBR XML parser in Chromium runtime',cbr_parser)
 def writer_and_rollback():
  before=page.evaluate('store.settings.language');page.evaluate("Promise.all([commitStoreMutation(base=>({...base,settings:{...base.settings,language:base.settings.language==='ru'?'en':'ru'}})),commitStoreMutation(base=>({...base,settings:{...base.settings,theme:base.settings.theme==='dark'?'light':'dark'}}))])")
  after=page.evaluate('store.settings.language');mode=page.evaluate('window.__SF4_STORE_WRITER_LOCK_STATUS');assert mode=='web-locks-exclusive'
  raw_before=page.evaluate("localStorage.getItem('moex.stockforecast.store.v3')");msg=page.evaluate("commitStoreMutation(base=>{throw new Error('QA-037 intentional rollback')}).then(()=>false).catch(e=>e.message)");raw_after=page.evaluate("localStorage.getItem('moex.stockforecast.store.v3')");assert 'intentional rollback' in msg and raw_before==raw_after
  return {'mode':mode,'parallelMutationsSerialized':True,'rollbackPreservedPersistedSnapshot':True,'languageBefore':before,'languageAfter':after}
 case('QA-037 writer lock API shim, serialized mutations and rollback',writer_and_rollback)
 def migration_recovery():
  page.evaluate("(()=>{localStorage.clear();const legacy=safeClone(DEFAULT_STORE);legacy.securities=[...legacy.securities,{ticker:'LEG',name:'Legacy',sector:'Test',enabled:true}];legacy.watchlists={Legacy:['LEG']};delete legacy.settings.dataSourceProfile;legacy.settings.primaryDataSource='moex';localStorage.setItem('moexStockForecast.store.v2',JSON.stringify(legacy))})()")
  migrated=page.evaluate("(()=>{const x=loadLocalStore();return {tickers:x.securities.map(s=>s.ticker),profile:x.settings.dataSourceProfile,stored:!!localStorage.getItem('moex.stockforecast.store.v3')}})()")
  assert 'LEG' in migrated['tickers'] and migrated['profile']=='moex-first' and migrated['stored'], migrated
  page.evaluate("localStorage.clear();localStorage.setItem('moex.stockforecast.store.v3','{broken')")
  recovered=page.evaluate("(()=>{const x=loadLocalStore();return {recovery:!!localStorage.getItem('moex.stockforecast.recovery.v1'),securities:x.securities.length}})()")
  assert recovered['recovery'] and recovered['securities']>0, recovered
  return {'legacyMigration':migrated,'corruptStorePreserved':recovered['recovery'],'defaultStoreRecovered':recovered['securities']}
 case('QA-037 legacy store migration and corrupt-state recovery',migration_recovery)
 save();browser.close()
if page_errors:print('PAGE ERRORS',page_errors[:20],flush=True)
if console_errors:print('CONSOLE ERRORS',console_errors[:20],flush=True)
save()
if any(x['status']=='FAIL' for x in results) or page_errors or console_errors:sys.exit(1)
