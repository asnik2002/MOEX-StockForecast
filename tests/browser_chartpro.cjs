/* Actual Chromium rendering of fixture data, not real financial observations. */
const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 try{
  const context=await browser.newContext({viewport:{width:1500,height:1000}});await context.route('https://**/*',r=>r.abort());
  const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(pathToFileURL(path.join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html')).href+'#charts/world',{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>typeof sf479ChartPanel==='function'&&document.querySelector('#view')&&typeof store!=='undefined'&&!!store);
  await page.evaluate(()=>{const v=document.querySelector('#view'),target=document.createElement('div');target.id='chartproFixture';v.replaceChildren(target);store.importedData=store.importedData||{};store.importedData.MSFT=Array.from({length:75},(_,i)=>{const d=new Date(Date.now()-(75-i)*86400000).toISOString().slice(0,10);return {date:d,open:100+i,high:103+i,low:99+i,close:101+i,volume:1000+i}});sf479ChartPanel(target,'MSFT',true,'1y')});
  await page.waitForFunction(()=>{const e=document.querySelector('#chartproFixture [data-c="plot"]'),c=e&&window.echarts.getInstanceByDom(e);return !!c&&c.getOption().series?.[0]?.data?.length===75},{timeout:15000});
  const result=await page.evaluate(()=>{const e=document.querySelector('#chartproFixture [data-c="plot"]'),o=window.echarts.getInstanceByDom(e).getOption();return {type:o.series[0].type,series:o.series.map(s=>s.name),height:e.getBoundingClientRect().height,zoom:o.dataZoom.length}});
  assert.equal(result.type,'candlestick');assert.equal(result.height,600);assert.ok(result.series.includes('Объём'));assert.equal(result.zoom,2);
  await page.locator('#chartproFixture [data-c="rsi"]').check();
  const rsi=await page.evaluate(()=>window.echarts.getInstanceByDom(document.querySelector('#chartproFixture [data-c="plot"]')).getOption().series.find(x=>x.name==='RSI 14').data);
  assert.equal(rsi.length,75);assert.ok(rsi.slice(14).every(x=>x===100));
  assert.equal(await page.locator('#chartproFixture [data-c="fetch"]').isDisabled(),true);
  console.log(JSON.stringify({result,standaloneFetchDisabled:true,errors},null,2));assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
