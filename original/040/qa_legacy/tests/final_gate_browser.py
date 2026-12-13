"""Actual unmodified packaged file:// HTML/CSP. OHLCV and news fixtures, no live claims."""
import pathlib,json,datetime,sys,shutil
from playwright.sync_api import sync_playwright,expect
root=pathlib.Path(__file__).resolve().parents[1];app=(root.parent/'MOEX_StockForecast.html');fixture='--fixture' in sys.argv;out=root/('reports/stage29_6_6_29/browser-fixture.json' if fixture else 'reports/stage29_6_6_29/browser.json');results=[];errors=[];csp=[]
def save():out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps({'cases':results,'pageErrors':errors,'cspMessages':csp,'data':'synthetic fixtures; exact HTML with original CSP via intercepted HTTPS origin' if fixture else 'synthetic fixtures; original file:// and CSP'},ensure_ascii=False,indent=2))
def case(name,fn):
 try:fn();results.append({'name':name,'status':'PASS'})
 except Exception as e:results.append({'name':name,'status':'FAIL','detail':str(e)[:1000]})
 save();print(results[-1],flush=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage']);ctx=b.new_context(accept_downloads=True,viewport={'width':1400,'height':1000});p=ctx.new_page();p.set_default_timeout(3500);p.on('pageerror',lambda e:errors.append(str(e)));p.on('console',lambda m:csp.append(m.text) if 'Content Security Policy' in m.text else None)
 def route(r):
  u=r.request.url;headers={'Access-Control-Allow-Origin':'*'}
  if fixture and u=='https://fixture.invalid/app.html':return r.fulfill(status=200,content_type='text/html; charset=utf-8',body=app.read_text())
  if 'finance.yahoo.com' in u:return r.fulfill(status=403,headers=headers,body='{}')
  if 'candles.json' in u:
   rows=[[d+' 10:00:00',100+i,101+i,103+i,99+i,100,10000] for i,d in enumerate(['2026-11-27','2026-11-30','2026-12-01','2026-12-02'])];body={'candles':{'columns':['begin','open','close','high','low','volume','value'],'data':[] if 'start=500' in u else rows}}
  elif 'iss.moex.com' in u:body={'securities':{'columns':['SECID','SHORTNAME','LOTSIZE'],'data':[['SBER','Сбербанк',10]]},'marketdata':{'columns':['SECID','LAST'],'data':[['SBER',100]]},'history':{'columns':[],'data':[]},'boards':{'columns':[],'data':[]}}
  else:return r.fulfill(status=503,headers=headers,body='{}')
  r.fulfill(status=200,headers=headers,content_type='application/json',body=json.dumps(body))
 p.route('https://**/*',route)
 def init():
  p.goto('https://fixture.invalid/app.html' if fixture else app.as_uri(),wait_until='domcontentloaded',timeout=7000);p.wait_for_function('typeof store!=="undefined"&&store&&document.querySelector("#view h1")',timeout=7000);assert p.evaluate('location.protocol')==('https:' if fixture else 'file:')
 case('original HTML startup and CSP',init)
 if results[-1]['status']!='PASS':
  b.close();sys.exit(1)
 def imp():
  p.locator('#nav [data-page=settings]').click();f=p.locator('#providerImportFile');csv='date;open;high;low;close;volume;ticker\n2026-11-27;100;103;99;101;12;AAPL\n2026-11-30;101;104;100;103;13;AAPL\n2026-12-01;103;106;102;105;15;AAPL';f.set_input_files({'name':'AAPL.csv','mimeType':'text/csv','buffer':csv.encode()});expect(p.locator('#importedDataInfo')).to_contain_text('AAPL: 3');assert p.evaluate('store.importedData.AAPL[2].close')==105
  f.set_input_files({'name':'AAPL.json','mimeType':'application/json','buffer':json.dumps([{'ticker':'MSFT','date':'2026-11-27','open':10,'high':12,'low':9,'close':11,'volume':1}]).encode()});expect(p.locator('#toast')).to_contain_text('Импорт не выполнен');assert p.evaluate('store.importedData.AAPL.length')==3
 case('OHLCV CSV import and conflicting JSON rejection',imp)
 def seed():
  p.evaluate("""()=>{const articles=['AAPL','SBER'].map(t=>({id:'https://fixture.example/'+t,url:'https://fixture.example/'+t,title:t+' рост прибыли',summary:'fixture',source:'QA fixture',feed:'QA fixture',publishedAt:'2026-11-27T12:00:00Z',kind:'official'}));newsCachePut('https://fixture.example/news',articles,'fixture');if(newsChartArticles().length<2)throw Error('seed failed')}""")
 case('seed news through actual cache API',seed)
 def pixels(locator):return locator.evaluate('c=>{const p=c.getContext("2d").getImageData(0,0,c.width,c.height).data;for(let i=0;i<p.length;i+=4)if(p[i]===230&&p[i+1]===162&&p[i+2]===60&&p[i+3]===255)return true;return false}')
 def world():
  p.locator('#nav [data-page=worldgraphs]').click();p.locator('#worldResults [data-symbol=AAPL]').click();expect(p.locator('#worldMeta')).to_contain_text('Локальный импорт OHLCV',timeout=8000);c=p.locator('#worldChart canvas');expect(c).to_have_attribute('data-news-markers','1');assert pixels(c)
 case('WORLD local imported chart with actual gold marker pixel',world)
 def moex():
  p.locator('#nav [data-page=graphs]').click();fr=p.frame_locator('#stockChartsFrame');fr.locator('#cardSearch').fill('SBER');card=fr.locator('.card[data-ticker=SBER]');card.locator('.load-chart-data').click();c=card.locator('canvas.chart');expect(c).to_have_attribute('data-news-markers','1',timeout=6000);assert pixels(c)
 case('MOEX iframe chart with actual gold marker pixel',moex)
 save();b.close()
sys.exit(any(x['status']!='PASS' for x in results) or bool(errors) or bool(csp))
