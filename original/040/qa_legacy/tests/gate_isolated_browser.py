"""Targeted isolated Chromium: original main and graph sources instrumented, storage/network fixtures, CSP stripped for instrumentation."""
import pathlib,json,re,subprocess,shutil,sys,datetime
from playwright.sync_api import sync_playwright,expect
root=pathlib.Path(__file__).resolve().parents[1];app=(root.parent/'MOEX_StockForecast.html');out=root/'reports/stage29_6_6_7_1/isolated';out.mkdir(parents=True,exist_ok=True);cases=[];errors=[]
def save(): (out/'cases.json').write_text(json.dumps({'cases':cases,'pageErrors':errors,'scope':'isolated instrumented Chromium; synthetic data'},ensure_ascii=False,indent=2))
def case(name,fn):
 try:fn();cases.append({'name':name,'status':'PASS'})
 except Exception as e:cases.append({'name':name,'status':'FAIL','detail':str(e)[:1200]})
 save();print(cases[-1],flush=True)
def shim(name):return re.search(r"shim=r'''([\s\S]*?)'''",(root/'tests'/name).read_text())[1]
def prepare(name):
 f=out/(name+'.html');meta=json.loads(subprocess.check_output(['node',str(root/'coverage'/('prepare_'+name+'.cjs')),str(app),str(f)],text=True));return f.read_text(),meta
def pixel(c):return c.evaluate('c=>{const p=c.getContext("2d").getImageData(0,0,c.width,c.height).data;for(let i=0;i<p.length;i+=4)if(p[i]===230&&p[i+1]===162&&p[i+2]===60&&p[i+3]===255)return true;return false}')
def probes(p,meta,name):
 hits=p.evaluate('[...__hits]');(out/(name+'-probes.json')).write_text(json.dumps({'hash':meta['hash'],'hits':hits,'matched':hits,'errors':[],'unmatched':0,'kind':'browser-fixture'}))
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage']);ctx=b.new_context(viewport={'width':1400,'height':1000});p=ctx.new_page();p.set_default_timeout(3500);p.on('pageerror',lambda e:errors.append(str(e)));p.route('**/*',lambda r:r.abort());html,meta=prepare('ui');p.set_content(html.replace('<head>','<head>'+shim('ui_browser.py'),1),wait_until='domcontentloaded',timeout=8000)
 def imports():
  p.wait_for_function('typeof store!=="undefined"&&store&&document.querySelector("#view h1")',timeout=6000);p.locator('#nav [data-page=settings]').click();f=p.locator('#providerImportFile');csv='date;open;high;low;close;volume;ticker\n2026-11-27;100;103;99;101;12;AAPL\n2026-11-30;101;104;100;103;13;AAPL\n2026-12-01;103;106;102;105;15;AAPL';f.set_input_files({'name':'AAPL.csv','mimeType':'text/csv','buffer':csv.encode()});expect(p.locator('#importedDataInfo')).to_contain_text('AAPL: 3');assert p.evaluate('store.importedData.AAPL[2].close')==105;f.set_input_files({'name':'AAPL.json','mimeType':'application/json','buffer':json.dumps([{'ticker':'MSFT','date':'2026-11-27','open':10,'high':12,'low':9,'close':11,'volume':1}]).encode()});expect(p.locator('#toast')).to_contain_text('Импорт не выполнен');assert p.evaluate('store.importedData.AAPL.length')==3
 case('UI CSV import and JSON ticker rejection',imports)
 def world():
  p.evaluate("""()=>{const t='AAPL';newsCachePut('https://fixture.example/news',[{id:'https://fixture.example/a',url:'https://fixture.example/a',title:'AAPL рост прибыли',summary:'fixture',source:'QA fixture',feed:'QA fixture',publishedAt:'2026-11-27T12:00:00Z',kind:'official'}],'fixture');if(!newsChartArticles().length)throw Error('cache empty')}""")
  p.locator('#nav [data-page=worldgraphs]').click();p.locator('#worldResults [data-symbol=AAPL]').click();expect(p.locator('#worldMeta')).to_contain_text('Локальный импорт OHLCV',timeout=10000);c=p.locator('#worldChart canvas');expect(c).to_have_attribute('data-news-markers','1');assert pixel(c)
 case('WORLD imported chart and rendered marker pixels',world)
 def calendar():
  p.locator('#nav [data-page=news]').click();date=p.locator('#newsCalendarDate');market=p.locator('#newsCalendarMarket');date.fill('2026-12-05');expect(p.locator('#newsCalendarResult')).to_contain_text('2026-12-07');market.select_option('currency');expect(p.locator('#newsCalendarResult')).to_have_text('Нет торгов');date.fill('2027-01-08');expect(p.locator('#newsCalendarResult')).to_contain_text('TODAY');expect(p.locator('#newsCalendarSource')).to_have_attribute('href','https://www.moex.com/n106462')
 case('Market calendar UI, date and market changes',calendar)
 probes(p,meta,'ui');p.close();p=ctx.new_page();p.set_default_timeout(3500);p.on('pageerror',lambda e:errors.append(str(e)));p.route('**/*',lambda r:r.abort());html,meta=prepare('graph');main=app.read_text();core=main[main.index('const NEWS_FEEDS='):main.index('async function newsPage(')];inject=shim('graph_browser.py')+'<script>'+core+'''\nwindow.newsChartArticles=()=>[{title:'Сбербанк рост прибыли',summary:'fixture',publishedAt:new Date(Date.now()-2*86400000).toISOString()}];</script>''';p.set_content(html.replace('<head>','<head>'+inject,1),wait_until='domcontentloaded',timeout=8000)
 def moex():
  p.locator('#cardSearch').fill('SBER');c=p.locator('.card[data-ticker=SBER] canvas.chart');p.wait_for_function('document.querySelector(".card[data-ticker=SBER] canvas.chart")?.dataset.rawPoints>0',timeout=8000);expect(c).to_have_attribute('data-news-markers','1');assert pixel(c)
 case('MOEX chart original marker logic and gold pixels',moex)
 probes(p,meta,'graph');save();b.close()
sys.exit(any(c['status']!='PASS' for c in cases) or bool(errors))
