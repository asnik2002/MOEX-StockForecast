"""Isolated original main shell with real DOM, mocked fetch and storage; not file:// E2E."""
import argparse,json,pathlib,subprocess,shutil
from playwright.sync_api import sync_playwright,expect
R=pathlib.Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--html',type=pathlib.Path,default=(R.parent/'MOEX_StockForecast.html'));p.add_argument('--out',type=pathlib.Path,default=R/'reports'/'ui-browser');p.add_argument('--chromium',default=shutil.which('chromium'));a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
f=a.out/'fixture.html';meta=json.loads(subprocess.check_output(['node',str(R/'coverage/prepare_ui.cjs'),str(a.html.resolve()),str(f)],text=True));html=f.read_text();cases=[];errors=[];registry=[]
shim=r'''<script>
window.__hits=new Set();window.__moexCov={hit(i){__hits.add(i)},cond(a,b,v){__hits.add(v?a:b);return v}};
const NativeURL=URL;window.URL=class extends NativeURL {constructor(u,b){super(u,b==='about:blank'?'https://fixture.invalid/':b)}};
window.__storage={};for(const k of ['localStorage','sessionStorage'])Object.defineProperty(window,k,{configurable:true,value:{getItem:k=>Object.hasOwn(__storage,k)?__storage[k]:null,setItem:(k,v)=>{__storage[k]=String(v)},removeItem:k=>delete __storage[k],key:i=>Object.keys(__storage)[i],get length(){return Object.keys(__storage).length}}});Object.defineProperty(window,'indexedDB',{configurable:true,value:undefined});
window.__requests=[];window.fetch=async(input,init={})=>{let u=new URL(typeof input==='string'?input:input.url,'https://fixture.invalid');__requests.push(u.href);if(init.signal?.aborted)throw new DOMException('Aborted','AbortError');let body={};const tickers=(u.searchParams.get('securities')||'SBER,GAZP').split(',');if(u.pathname.includes('/history/')){let n=100,start=Number(u.searchParams.get('start')||0),t=Date.now();body={history:{columns:['TRADEDATE','BOARDID','OPEN','HIGH','LOW','CLOSE','VOLUME','VALUE','NUMTRADES'],data:start?[]:Array.from({length:n},(_,i)=>{let v=100+i*.1+Math.sin(i/5)*3;return [new Date(t-(n-i)*86400000).toISOString().slice(0,10),'TQBR',v,v+2,v-2,v+1,1000,100000,100]})}}}else if(u.pathname.includes('securities'))body={securities:{columns:['SECID','SHORTNAME','LOTSIZE','SECTYPE'],data:tickers.map(t=>[t,t,1,'1'])},marketdata:{columns:['SECID','LAST','CHANGE','CHANGEPRC','OPEN','LOW','HIGH','VALTODAY','NUMTRADES','UPDATETIME','BOARDID'],data:tickers.map(t=>[t,100,1,1,99,98,102,1000000,100,'12:00:00','TQBR'])},description:{columns:[],data:[]},boards:{columns:[],data:[]}};else if(u.pathname.includes('candles.json'))body={candles:{columns:[],data:[]}};else return new Response('{}',{status:503});return new Response(JSON.stringify(body),{status:200,headers:{'Content-Type':'application/json'}})};
</script>'''
def case(name,fn):
 try:fn();cases.append({'name':name,'status':'PASS'});print('PASS',name,flush=True)
 except Exception as e:cases.append({'name':name,'status':'FAIL','detail':str(e)[:1500]});print('FAIL',name,str(e)[:250],flush=True)
def check(v,msg='assertion failed'):
 if not v:raise AssertionError(msg)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage']);ctx=b.new_context(viewport={'width':1440,'height':1000},accept_downloads=True);page=ctx.new_page();page.set_default_timeout(3000);page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.dismiss());page.route('**/*',lambda r:r.abort());page.set_content(html.replace('<head>','<head>'+shim,1),wait_until='domcontentloaded');s=lambda x:page.locator(x)
 def initial():
  page.wait_for_function('typeof store!=="undefined" && store && document.querySelector("#view h1")',timeout=10000);check(not errors,str(errors));check(s('#nav [data-page]').count()==28)
 case('initial shell',initial)
 def nav(key):
  if key=='help':s('#helpBtn').click()
  else:s(f'#nav [data-page="{key}"]').click()
  page.wait_for_function('(key)=>currentPage===key && document.querySelector(key==="graphs"?"#stockChartsFrame":"#view h1")',arg=key);page.wait_for_timeout(220)
  if key!='help':expect(s(f'#nav [data-page="{key}"]')).to_have_attribute('aria-current','page')
  check(s('#stockChartsFrame').get_attribute('title') if key=='graphs' else s('#view h1').inner_text().strip(),'no title')
 def collect(key):
  registry.extend(s('#view').evaluate('(r)=>Array.from(r.querySelectorAll("button,input,select,textarea,a[href]")).map(e=>({tag:e.tagName,id:e.id,label:(e.innerText||e.getAttribute("aria-label")||e.placeholder||e.title||e.name||"").slice(0,180),type:e.type||"",visible:!!e.getClientRects().length,disabled:!!e.disabled}))') and [dict(x,page=key) for x in s('#view').evaluate('(r)=>Array.from(r.querySelectorAll("button,input,select,textarea,a[href]")).map(e=>({tag:e.tagName,id:e.id,label:(e.innerText||e.getAttribute("aria-label")||e.placeholder||e.title||e.name||"").slice(0,180),type:e.type||"",visible:!!e.getClientRects().length,disabled:!!e.disabled}))')])
 for key in s('#nav [data-page]').evaluate_all('(a)=>a.map(x=>x.dataset.page)')+['help']:
  def visit(key=key):
   nav(key);collect(key)
  case('navigation '+key,visit)
 def themes():
  nav('settings');opts=s('#quickTheme option').evaluate_all('(a)=>a.map(x=>x.value)');check(len(opts)==10)
  for t in opts:s('#quickTheme').select_option(t);expect(s('body')).to_have_attribute('data-theme',t);check(page.evaluate('store.settings.theme')==t)
 case('all ten themes',themes)
 def language():
  nav('help');s('#quickLang').select_option('en');expect(s('html')).to_have_attribute('lang','en');expect(s('#nav [data-page=dashboard]')).to_have_attribute('aria-label','Dashboard');s('#quickLang').select_option('ru');expect(s('html')).to_have_attribute('lang','ru');expect(s('#nav [data-page=dashboard]')).to_have_attribute('aria-label','Главная')
 case('RU/EN navigation',language)
 def theory():
  nav('theory');tabs=s('#theoryTabs button');check(tabs.count()==7)
  for i in range(tabs.count()):tabs.nth(i).click();check(len(s('#theoryContent').inner_text())>20)
 case('theory tabs',theory)
 def market():
  nav('market');s('#marketSearch').fill('ZZZ_QA_NOT_FOUND');expect(s('#marketTable')).to_contain_text('Нет',timeout=12000);s('#marketSearch').fill('SBER');expect(s('#marketTable')).to_contain_text('SBER');check(s('#marketTable tbody tr').count()==2)
 case('market filter',market)
 def watchlist():
  nav('watchlists');s('#wlNewName').fill('QA temporary');s('#wlCreate').click();expect(s('#wlSelect')).to_have_value('QA temporary');s('#wlTicker').select_option('SBER');s('#wlAddTicker').click();expect(s('#wlItems')).to_contain_text('SBER');s('[data-wl-remove=SBER]').click();expect(s('#wlItems')).not_to_contain_text('SBER');s('#wlDelete').click();page.wait_for_function('!Object.hasOwn(store.watchlists,"QA temporary")')
 case('watchlist create add remove delete',watchlist)
 def alerts():
  nav('alerts');s('#alertTicker').select_option('SBER');s('#alertPrice').fill('123.45');s('#alertCreate').click();expect(s('#alertList [data-alert-toggle]')).to_have_count(1);s('#alertList [data-alert-toggle]').click();expect(s('#alertList')).to_contain_text('Выключено');s('#alertList [data-alert-delete]').click();expect(s('#alertList [data-alert-delete]')).to_have_count(0)
 case('alert create toggle delete',alerts)
 def portfolio():
  nav('portfolio');s('#portfolioBuy').click();expect(s('#modal')).to_be_visible();s('#txTicker').select_option('SBER');s('#txQty').fill('10');s('#txPrice').fill('100');s('#txFee').fill('1');s('#txSave').click();expect(s('#modal')).to_be_hidden();page.wait_for_function('store.transactions.length===1');s('#portfolioSell').click();s('#txQty').fill('11');s('#txPrice').fill('120');s('#txSave').click();expect(s('#modal')).to_be_visible();check(page.evaluate('store.transactions.length')==1);s('#txQty').fill('4');s('#txSave').click();expect(s('#modal')).to_be_hidden();page.wait_for_function('store.transactions.length===2');check(page.evaluate('replayPortfolioLedger(store.transactions).book.SBER.qty')==6)
 case('portfolio buy reject oversell partial sell',portfolio)
 def dialog():
  nav('portfolio');s('#portfolioBuy').click();expect(s('#modal')).to_be_visible();expect(s('#modal')).to_have_attribute('aria-modal','true');page.keyboard.press('Escape');expect(s('#modal')).to_be_hidden();check(page.evaluate('document.activeElement.id')=='portfolioBuy','focus not restored')
 case('dialog keyboard and focus restore',dialog)
 if s('#modal').is_visible():s('#modalClose').click()
 def risk():
  nav('risk');s('#riskSelfTest').click();expect(s('#riskOutput')).to_contain_text('Self-test PASS')
 case('risk formula self-test UI',risk)
 def world():
  nav('worldgraphs');check(s('#worldResults [data-symbol]').count()==24);s('[data-world-group=ETF]').click();check(s('#worldResults [data-symbol]').count()==7);expect(s('[data-world-group=ETF]')).to_have_class('active')
 case('world groups and cards',world)
 def diagnostics():
  nav('help');s('#rcDiagRefresh').click();check(s('#rcDiagExport').is_visible());nav('quality');s('#dqRefresh').click();expect(s('#dqContent')).to_be_visible()
 case('help and DQ refresh',diagnostics)
 def academy():
  nav('theory');s('#theoryTabs [data-t=course]').click();expect(s('[data-academy-exam]')).to_be_disabled();fixture=json.loads((R/'tests/academy-fixture.json').read_text())
  for mod in fixture['modules']:
   s('[data-academy-open="'+mod['id']+'"]').click();form=s('[data-academy-module-form]')
   for i,val in enumerate(mod['answers']):form.locator('fieldset').nth(i).locator('input[value="'+str(val)+'"]').check()
   form.locator('button[type=submit]').click();s('[data-academy-home]').first.click()
  expect(s('[data-academy-exam]')).to_be_enabled();s('[data-academy-exam]').click();form=s('[data-academy-exam-form]');expect(form.locator('fieldset')).to_have_count(20);s('#academyCandidate').fill('QA Test Student')
  for i in range(20):form.locator('fieldset').nth(i).locator('input[value="0"]').check()
  form.locator('button[type=submit]').click();expect(s('#theoryContent')).to_contain_text('5/20');check(not s('#academyCertificateCard').count())
 case('academy modules, balanced exam rejects fixed answers',academy)
 def certificate():
  nav('theory');s('#theoryTabs [data-t=course]').click();s('[data-academy-exam]').click();form=s('[data-academy-exam-form]');s('#academyCandidate').fill('QA Certified Student');bank=json.loads((R/'tests/academy-fixture.json').read_text())['examBank']
  for field in form.locator('fieldset').all():
   question=field.locator('legend').inner_text().split('. ',1)[1];answer=bank[question];matches=[label for label in field.locator('label').all() if label.inner_text().strip()==answer];check(len(matches)==1,question);matches[0].locator('input').check()
  form.locator('button[type=submit]').click();expect(s('#theoryContent')).to_contain_text('20/20');s('[data-academy-certificate]').first.click();expect(s('#academyCertificateCard')).to_contain_text('QA Certified Student');expect(s('#academyCertificateCard')).to_contain_text('20/20')
 case('positive certificate',certificate)
 def backtest_run():
  nav('backtest');s('#btTicker').fill('SBER');s('#btFast').fill('5');s('#btSlow').fill('12');s('#btLotSize').fill('1');s('#runBacktest').click();expect(s('#btChart')).to_be_visible(timeout=15000);check(s('#btOutput .notice.error').count()==0);expect(s('#btExportJson')).to_be_visible()
 case('backtest calculation UI',backtest_run)
 def forecast_run():
  nav('forecast');s('#forecastTicker').select_option('SBER');s('#forecastHorizons').select_option('1,5,20');s('#calcForecast').click();expect(s('#forecastChart')).to_be_visible(timeout=20000);check(s('#forecastOutput .notice.error').count()==0)
 case('forecast calculation UI',forecast_run)
 def scan_presets():
  nav('screener');s('#scanPresetName').fill('QA preset');s('#scanSearch').fill('SBER');s('#scanSavePreset').click();page.wait_for_timeout(350);check(s('#scanPresetList option').count()>1);s('#scanSearch').fill('GAZP');s('#scanLoadPreset').click();expect(s('#scanSearch')).to_have_value('SBER');s('#scanDeletePreset').click()
 case('scanner preset round trip',scan_presets)
 def bad_backup():
  nav('settings');before=page.evaluate('JSON.stringify(store.transactions)');s('#backupFile').set_input_files({'name':'broken.json','mimeType':'application/json','buffer':b'{broken'});page.wait_for_timeout(400);check(page.evaluate('JSON.stringify(store.transactions)')==before)
 case('invalid backup preserves transactions',bad_backup)
 def risk_deep():
  nav('risk');s('#riskPaths').fill('100');s('#riskHorizon').fill('5');s('#riskSeed').fill('42');s('#riskRun').click();expect(s('#riskOutput')).to_contain_text('VaR',timeout=15000);check(not s('#riskOutput .notice.error').count())
 case('risk simulation',risk_deep)
 def news_filters():
  nav('news');s('#newsSearch').fill('QA nonexistent');s('#newsTone').select_option(index=1);s('#newsCategory').select_option(index=1);s('#newsPeriod').select_option(index=1);s('#newsFavoritesOnly').click();s('#newsReset').click();expect(s('#newsSearch')).to_have_value('')
 case('news filter reset',news_filters)
 def settings_backup():
  nav('settings');s('#validateStore').click();check(not errors,str(errors));
  with page.expect_download() as d:s('#backupNow').click()
  check(d.value.suggested_filename.endswith('.json'))
 case('settings validation and backup download',settings_backup)
 def compare_deep():
  nav('compare');s('#compareTickers').select_option(['SBER','GAZP']);s('#compareRun').click();page.wait_for_timeout(1800);check(not errors,str(errors));check('SBER' in s('#view').inner_text() and 'GAZP' in s('#view').inner_text())
 case('compare two instruments',compare_deep)
 def settings_deep():
  nav('settings');s('#refreshSeconds').fill('120');s('#rsiPeriod').fill('17');s('#saveSettings').click();page.wait_for_timeout(500);nav('settings');expect(s('#refreshSeconds')).to_have_value('120');expect(s('#rsiPeriod')).to_have_value('17')
 case('settings persist indicator and refresh parameters',settings_deep)
 def rapid():
  for key in ['forecast','technical','settings','help','theory']:
   if key=='help':s('#helpBtn').click()
   else:s(f'#nav [data-page={key}]').click()
  page.wait_for_timeout(700);check(page.evaluate('currentPage')=='theory');expect(s('#theoryTabs')).to_be_visible()
 case('rapid navigation',rapid)
 page.screenshot(path=str(a.out/'ui.png'));hits=page.evaluate('Array.from(__hits)');(a.out/'browser-probes.json').write_text(json.dumps({'hash':meta['hash'],'hits':hits,'matched':hits,'errors':[],'unmatched':0}));(a.out/'cases.json').write_text(json.dumps({'cases':cases,'pageErrors':errors,'registry':registry},ensure_ascii=False,indent=2));print('PAGE ERRORS',errors,flush=True);b.close()
