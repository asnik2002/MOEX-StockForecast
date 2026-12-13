"""Actual packaged file:// HTML + CSP, Chromium; network is deterministic mock, no live API."""
import pathlib,json,datetime,sys
from playwright.sync_api import sync_playwright,expect
root=pathlib.Path(__file__).resolve().parents[1]; app=(root.parent/'MOEX_StockForecast.html'); out=root/'reports/stage29_6_6_1/file-browser.json'; results=[]; errors=[]; csp=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage']); ctx=b.new_context(accept_downloads=True); p=ctx.new_page(); p.set_default_timeout(8000);p.on('pageerror',lambda e:errors.append(str(e)));p.on('console',lambda m:csp.append(m.text) if 'Content Security Policy' in m.text else None)
 def route(r):
  u=r.request.url; body={}; headers={'Access-Control-Allow-Origin':'*'}
  if 'sitenews.json' in u:
   today=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S');body={'sitenews':{'columns':['id','title','published_at'],'data':[[101,'Сбербанк: рост прибыли',today],[102,'Газпром: снижение прибыли',today]]}}
  elif 'newsdata.io/api/1/latest' in u:
   today=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S');body={'status':'success','results':[{'title':'Сбербанк: рост прибыли','link':'https://example.org/fixture','pubDate':today,'source_id':'fixture'}]}
  elif 'iss.moex.com' in u: body={'securities':{'columns':['SECID','SHORTNAME','LOTSIZE'],'data':[['SBER','Сбербанк',10],['GAZP','Газпром',10]]},'marketdata':{'columns':['SECID','LAST'],'data':[['SBER',100],['GAZP',120]]}}
  else: return r.fulfill(status=503,headers=headers,body='{}')
  r.fulfill(status=200,headers=headers,content_type='application/json',body=json.dumps(body))
 p.route('https://**/*',route)
 def check(name,fn):
  try:fn();results.append({'name':name,'status':'PASS'})
  except Exception as e:results.append({'name':name,'status':'FAIL','detail':str(e)[:500]})
 def load():
  p.goto(app.as_uri(),wait_until='domcontentloaded');p.wait_for_function('document.querySelector("#nav [data-page=news]") && document.querySelector("#view h1")');assert p.evaluate('location.protocol')=='file:'
 check('file:// startup with original CSP',load)
 def news():
  p.locator('#nav [data-page=news]').click();expect(p.locator('#newsList')).to_contain_text('Сбербанк',timeout=20000);expect(p.locator('#newsList')).to_contain_text('Газпром');assert p.locator('#newsDataKey').input_value()==''
 check('news all instruments and no embedded key',news)
 def filtering():
  p.locator('#newsTone').select_option('Положительная');expect(p.locator('#newsList')).to_contain_text('Сбербанк');expect(p.locator('#newsList')).not_to_contain_text('Газпром');
  with p.expect_download() as info:p.locator('#newsExport').click()
  csv=info.value.path().read_text(encoding='utf-8-sig');assert 'Сбербанк' in csv and 'Газпром' not in csv
 check('tone filter matches CSV download',filtering)
 def key():
  p.locator('#newsDataKey').fill('fixture');p.locator('#newsDataApply').click();expect(p.locator('#newsSourceStates')).to_contain_text('NewsData.io: получено',timeout=20000)
 check('key entry and same-origin budget with mocked API',key)
 def graph():
  p.locator('#nav [data-page=graphs]').click();expect(p.frame_locator('#stockChartsFrame').locator('canvas').first).to_be_visible(timeout=20000)
 check('embedded chart loads under original CSP',graph)
 b.close()
out.write_text(json.dumps({'cases':results,'pageErrors':errors,'cspMessages':csp},ensure_ascii=False,indent=2));print(out.read_text());sys.exit(any(x['status']!='PASS' for x in results) or bool(errors))
