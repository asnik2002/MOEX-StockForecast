"""Chromium DOM/Canvas on instrumented original embedded HTML; mock network/storage, not full app E2E."""
import argparse,json,pathlib,subprocess,shutil,re
from playwright.sync_api import sync_playwright,expect
R=pathlib.Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--html',type=pathlib.Path,default=(R.parent/'MOEX_StockForecast.html'));p.add_argument('--chromium',default=shutil.which('chromium'));p.add_argument('--out',type=pathlib.Path,default=R/'reports'/'graph-browser');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
f=a.out/'fixture.html';meta=json.loads(subprocess.check_output(['node',str(R/'coverage/prepare_graph.cjs'),str(a.html.resolve()),str(f)],text=True));html=f.read_text(encoding='utf8');results=[];errors=[]
shim=r'''<script>
window.__hits=new Set();window.__moexCov={hit(i){__hits.add(i)},cond(a,b,v){__hits.add(v?a:b);return v}};
window.__requests=[];window.__fail=false;window.__storage=window.__storageSeed||{};
Object.defineProperty(window,'localStorage',{configurable:true,value:{getItem:k=>Object.hasOwn(__storage,k)?__storage[k]:null,setItem:(k,v)=>{__storage[k]=String(v)},removeItem:k=>delete __storage[k]}});
if(!__storage['moex-dashboard-settings-v3'])localStorage.setItem('moex-dashboard-settings-v3',JSON.stringify({anomalyEnabled:false,theme:'dark'}));
window.fetch=async(input,init={})=>{let u=new URL(typeof input==='string'?input:input.url,'https://fixture.invalid');__requests.push(u.href);if(init.signal?.aborted)throw new DOMException('Aborted','AbortError');if(__fail)return new Response('{}',{status:503});let body={};if(u.pathname.includes('candles.json')){let n=120,t=Date.now(),rows=Array.from({length:n},(_,i)=>{let v=100+Math.sin(i/5)*5+i/10;return [new Date(t-(n-i)*3600000).toISOString().slice(0,19).replace('T',' '),v,v+Math.sin(i),v+2,v-2,100+i,10000]});body={candles:{columns:['begin','open','close','high','low','volume','value'],data:Number(u.searchParams.get('start')||0)?[]:rows}}}else if(u.pathname.includes('securities'))body={securities:{columns:['SECID','SHORTNAME','SECTYPE'],data:[['SBER','Сбербанк','1'],['GAZP','Газпром','1'],['QA_TEST','Тестовый инструмент','1']]},description:{columns:['name','value'],data:[]},boards:{columns:[],data:[]}};else body={dividends:{columns:[],data:[]},history:{columns:[],data:[]}};return new Response(JSON.stringify(body),{status:200,headers:{'Content-Type':'application/json'}})};
</script>'''
def case(name,fn):
 try:fn();results.append({'name':name,'status':'PASS'});print('PASS',name,flush=True)
 except Exception as e:results.append({'name':name,'status':'FAIL','detail':str(e)[:1000]});print('FAIL',name,str(e)[:200],flush=True)
def check(x,msg='assertion failed'):
 if not x:raise AssertionError(msg)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox','--disable-dev-shm-usage']);ctx=b.new_context(viewport={'width':1440,'height':1000},accept_downloads=True);page=ctx.new_page();page.set_default_timeout(2500);page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda r:r.abort());page.set_content(html.replace('<head>','<head>'+shim,1),wait_until='domcontentloaded');s=lambda x:page.locator(x);card=lambda:s('.card[data-ticker="SBER"]');cv=lambda:card().locator('canvas.chart')
 def initial():expect(s('#grid .card')).to_have_count(47);check(not errors,str(errors));expect(s('#count')).to_have_text('47')
 case('initialization and 47 cards',initial)
 def filtering():
  s('#cardSearch').fill('SBER');expect(s('#grid .card')).to_have_count(1);s('#cardSearch').fill('not-found-qa');expect(s('#grid .card')).to_have_count(0);s('#cardSearch').fill('Сбербанк');expect(s('#grid .card')).to_have_count(1)
 case('ticker/name filtering and empty result',filtering)
 def loaded():
  s('#cardSearch').fill('SBER');expect(card()).to_be_visible();page.wait_for_function('document.querySelector(".card[data-ticker=SBER] canvas.chart")?.dataset.rawPoints > 0',timeout=8000);check(cv().evaluate('(c)=>c.width>0 && c.getContext("2d").getImageData(0,0,c.width,c.height).data.some((v,i)=>i%4===3&&v>0)'),'empty Canvas')
 case('mock MOEX auto-load and Canvas pixels',loaded)
 def types():
  sel=card().locator('.type-select');opts=sel.locator('option').evaluate_all('(a)=>a.map(x=>x.value)');check(len(opts)>=5,str(opts))
  for v in opts:
   sel.select_option(v);page.wait_for_timeout(80);check(cv().evaluate('(c)=>c.getContext("2d").getImageData(0,0,c.width,c.height).data.some((v,i)=>i%4===3&&v>0)'),v);check(page.evaluate('JSON.parse(localStorage.getItem("moex-dashboard-settings-v3")).chartTypes.SBER')==v,v)
 case('all chart types and persisted selection',types)
 def mouse():
  cv().hover(position={'x':100,'y':70});expect(card().locator('.tooltip')).to_be_visible();check(len(card().locator('.tooltip').inner_text())>10);s('#cardSearch').hover();expect(card().locator('.tooltip')).to_be_hidden()
 case('mouse tooltip and mouseleave',mouse)
 def indicators():
  for k in ['SMA','EMA','BB','RSI','MACD','Stoch','ATR']:s('#show'+k).check(force=True)
  page.wait_for_timeout(200);check(page.evaluate('Object.entries(JSON.parse(localStorage.getItem("moex-dashboard-settings-v3"))).filter(([k,v])=>k.startsWith("show")&&v).length')>=7);check(not errors,str(errors))
  for k in ['rsi','macd','stoch','atr']:
   c=card().locator('.'+k+'-chart');expect(c).to_be_visible();check(c.evaluate('(c)=>c.getContext(\"2d\").getImageData(0,0,c.width,c.height).data.some((v,i)=>i%4===3&&v>0)'),k)
 case('seven indicator toggles',indicators)
 def fullscreen():
  card().locator('.fullscreen-chart').click();expect(card()).to_have_class(re.compile('chart-fullscreen'));page.wait_for_timeout(700);expect(card()).to_have_class(re.compile('chart-fullscreen'));base=int(cv().get_attribute('data-raw-points'));card().locator('.zoom-in').click();page.wait_for_timeout(200);check(float(card().get_attribute('data-zoom'))>1);check(int(cv().get_attribute('data-raw-points'))<base);card().locator('.zoom-out').click();page.wait_for_timeout(200);check(int(cv().get_attribute('data-raw-points'))==base);card().locator('.fullscreen-chart').click();expect(card()).not_to_have_class(re.compile('chart-fullscreen'))
 case('fullscreen zoom and return',fullscreen)
 def period():
  card().locator('.tf-select').select_option('1');check(card().locator('.period-select option:disabled').count()>0);card().locator('.tf-select').select_option('24');check(page.evaluate('JSON.parse(localStorage.getItem("moex-dashboard-settings-v3")).chartPrefs.SBER.interval')=='24')
 case('timeframe and period constraints',period)
 def theme():
  for t in ['light','midnight','dark']:s('#theme').select_option(t);expect(s('body')).to_have_attribute('data-theme',t)
 case('three themes',theme)
 def comparison():s('#compareRefresh').click();expect(s('#comparisonWrap table')).to_be_visible();check('SBER' in s('#comparisonWrap').inner_text())
 case('comparison table',comparison)
 def persistence():
  global page
  seed=page.evaluate('JSON.stringify(__storage)');before=page.evaluate('JSON.parse(localStorage.getItem("moex-dashboard-settings-v3"))');oldhits=page.evaluate('[...__hits]');page.close();page=ctx.new_page();page.set_default_timeout(2500);page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda r:r.abort());page.set_content(html.replace('<head>','<head><script>window.__storageSeed='+seed+';</script>'+shim,1),wait_until='domcontentloaded');page.evaluate('(ids)=>ids.forEach(i=>__hits.add(i))',oldhits);expect(s('#theme')).to_have_value(before['theme']);s('#cardSearch').fill('SBER');expect(card()).to_be_visible();expect(card().locator('.type-select')).to_have_value(before['chartTypes']['SBER']);expect(card().locator('.tf-select')).to_have_value(before['chartPrefs']['SBER']['interval'])
 case('restore preferences in new DOM',persistence)
 def reorder():
  s('#cardSearch').fill('');expect(s('#grid .card')).to_have_count(47);first=s('#grid .card').nth(0);second=s('#grid .card').nth(1);a1=first.get_attribute('data-ticker');a2=second.get_attribute('data-ticker');dt=page.evaluate_handle('new DataTransfer()');first.locator('.drag').dispatch_event('dragstart',{'dataTransfer':dt});second.dispatch_event('dragover',{'dataTransfer':dt});second.dispatch_event('drop',{'dataTransfer':dt});check(page.evaluate('JSON.parse(localStorage.getItem("moex-dashboard-settings-v3")).order.slice(0,2)')==[a2,a1]);s('#resetOrder').click();check(page.evaluate('JSON.parse(localStorage.getItem("moex-dashboard-settings-v3")).order[0]')=='SBER')
 case('drag reorder and reset order',reorder)
 def picker():
  s('#add').click();expect(s('#tickerPickerOverlay')).to_be_visible();s('#tickerPickerSearch').fill('SBER');expect(s('#tickerPickerList [data-ticker="SBER"]')).to_be_visible();s('#tickerPickerSearch').fill('NOT_FOUND_QA');expect(s('#tickerPickerList .empty')).to_be_visible();s('#tickerPickerClose').click();expect(s('#tickerPickerOverlay')).to_be_hidden()
 case('ticker picker search and close',picker)
 def failure():
  s('#cardSearch').fill('SBER');expect(card()).to_be_visible();page.evaluate('__fail=true');card().locator('.load-chart-data').click();expect(card().locator('.chart-source-status')).to_contain_text('HTTP 503',timeout=5000);expect(card().locator('.load-chart-data')).to_be_enabled();page.evaluate('__fail=false')
 case('HTTP 503, error status and enabled retry',failure)
 def remove():
  s('#cardSearch').fill('SBER');expect(card()).to_be_visible();card().locator('.remove').click();expect(s('#grid .card')).to_have_count(0);check('SBER' not in page.evaluate('JSON.parse(localStorage.getItem("moex-dashboard-settings-v3")).order'));s('#cardSearch').fill('');expect(s('#grid .card')).to_have_count(46)
 case('remove card and persist order',remove)
 def removed_reload():
  global page
  seed=page.evaluate('JSON.stringify(__storage)');oldhits=page.evaluate('[...__hits]');page.close();page=ctx.new_page();page.set_default_timeout(2500);page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda r:r.abort());page.set_content(html.replace('<head>','<head><script>window.__storageSeed='+seed+';</script>'+shim,1),wait_until='domcontentloaded');page.evaluate('(ids)=>ids.forEach(i=>__hits.add(i))',oldhits);expect(s('#grid .card[data-ticker="SBER"]')).to_have_count(0,timeout=1000)
 case('removed ticker stays removed after restart',removed_reload)
 def export_csv():
  s('#cardSearch').fill('GAZP');page.wait_for_function('document.querySelector(".card[data-ticker=GAZP] canvas.chart")?.dataset.rawPoints > 0',timeout=8000)
  with page.expect_download() as d:s('#downloadCsv').click()
  content=pathlib.Path(d.value.path()).read_text(encoding='utf-8-sig');check('"Ticker","Date"' in content and '"GAZP"' in content)
 case('downloadCsv',export_csv)
 def snapshot_save():
  page.once('dialog',lambda d:d.accept('__proto__'));s('#saveSnapshot').click();expect(s('#snapshotSelect')).to_have_value('__proto__');check(page.evaluate('Object.hasOwn(JSON.parse(localStorage.getItem("moex-dashboard-snapshots-v1")),"__proto__")'))
 case('saveSnapshot',snapshot_save)
 def snapshot_load():
  s('#cardSearch').fill('GAZP');s('.card[data-ticker=GAZP] .remove').click();expect(s('#grid .card')).to_have_count(0);s('#loadSnapshot').click();expect(s('.card[data-ticker=GAZP]')).to_be_visible()
 case('loadSnapshot',snapshot_load)
 def snapshot_delete():
  s('#deleteSnapshot').click();expect(s('#snapshotSelect')).to_have_value('');check(not page.evaluate('Object.hasOwn(JSON.parse(localStorage.getItem("moex-dashboard-snapshots-v1")),"__proto__")'))
 case('deleteSnapshot',snapshot_delete)
 def png():
  s('#cardSearch').fill('GAZP');page.wait_for_function('document.querySelector(".card[data-ticker=GAZP] canvas.chart")?.dataset.rawPoints > 0',timeout=8000)
  with page.expect_download() as d:s('#screenshotVisible').click()
  check(pathlib.Path(d.value.path()).read_bytes().startswith(bytes.fromhex('89504e470d0a1a0a')))
 case('screenshotVisible',png)
 results.append({'name':'OHLCV import','status':'NOT RUN','detail':'Main app import is outside isolated graph fixture'});page.screenshot(path=str(a.out/'graph.png'));hits=page.evaluate('[...__hits]');b.close()
(a.out/'cases.json').write_text(json.dumps({'cases':results,'pageErrors':errors},ensure_ascii=False,indent=2),encoding='utf8');(a.out/'browser-probes.json').write_text(json.dumps({'hash':meta['hash'],'hits':hits,'matched':hits,'errors':[],'unmatched':0,'kind':'browser-fixture'}),encoding='utf8');print('TOTAL',len(results),'PASS',sum(x['status']=='PASS' for x in results),'HITS',len(hits),'ERRORS',errors,flush=True)
