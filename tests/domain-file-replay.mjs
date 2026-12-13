// New end-to-end File provider replay. Real API routes, real IndexedDB, no live financial accounts.
import {chromium} from 'playwright';
import {pathToFileURL,fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true}),checks=[];
try{
 const ctx=await browser.newContext({serviceWorkers:'block'});
 await ctx.route(/^https?:\/\//,r=>r.abort());
 const url=pathToFileURL(fileURLToPath(new URL('../dist/MOEX_StockForecast_040_2.html',import.meta.url))).href;
 const open=async()=>{const p=await ctx.newPage();await p.goto(url,{waitUntil:'load',timeout:45000});await p.waitForFunction(()=>typeof __appStoreStorageMode!=='undefined'&&__appStoreStorageMode==='IndexedDB');return p};
 const a=await open(),b=await open();
 const rows=Array.from({length:120},(_,i)=>{
  const date=new Date(Date.UTC(new Date().getUTCFullYear()-1,0,i+1)).toISOString().slice(0,10),close=100+i*.4+Math.sin(i/5)*5;
  return {date,open:close,high:close+1,low:close-1,close,volume:1000+i};
 });
 await a.evaluate(async rows=>{
  await commitStoreMutation(base=>({...base,settings:{...base.settings,dataSourceProfile:'offline',primaryDataSource:'file',dataSourceFallback:false,dataProviders:{...base.settings.dataProviders,file:{...base.settings.dataProviders.file,enabled:true}}}}));
  await importProviderFile(new File([JSON.stringify({ticker:'SBER',items:rows})],'SBER.json',{type:'application/json'}));
 },rows);
 await b.evaluate(()=>flushAppStore());
 assert.deepEqual(await a.evaluate(()=>providerOrder()),['file']);
 assert.deepEqual(await b.evaluate(()=>providerOrder()),['file']);
 const call=(p,path,method='GET',body={})=>p.evaluate(({path,method,body})=>api(path,{method,body}),{path,method,body});
 const bt=(p,strategy)=>call(p,'/api/backtest?ticker=SBER&years=3&lotSize=1&fast=8&slow=20&strategy='+strategy);
 const [one,two]=await Promise.all([bt(a,'sma'),bt(b,'ema')]);
 assert.ok(one.id&&two.id);assert.notEqual(one.id,two.id);
 assert.ok(Number.isFinite(one.finalEquity)&&Number.isFinite(two.finalEquity));
 const state=()=>a.evaluate(()=>idbReadAppStore());
 let st=await state();assert.equal(st.backtestRuns.length,2);assert.deepEqual(new Set(st.backtestRuns.map(x=>x.id)),new Set([one.id,two.id]));checks.push('parallel-real-file-backtest-create');
 const price=rows[0].close*1.01;
 const saved=await call(a,'/api/forecast/save','POST',{record:{ticker:'SBER',asOf:rows[0].date,lastPrice:rows[0].close,observations:rows.length,forecasts:[{horizon:2,price,models:[{id:'naive',price}]}]}});
 assert.ok(saved.id);
 const [v1,v2]=await Promise.all([call(a,'/api/forecast/verify','POST',{ticker:'SBER',years:3}),call(b,'/api/forecast/verify','POST',{ticker:'SBER',years:3})]);
 st=await state();const scores=st.forecastAccuracy.filter(x=>x.recordId===saved.id);
 assert.equal(v1.checked+v2.checked,1);assert.equal(scores.length,1);assert.equal(scores[0].actualPrice,rows[2].close);
 assert.ok(Math.abs(scores[0].mapePct-Math.abs(price-rows[2].close)/rows[2].close*100)<1e-8);
 assert.equal(st.forecastRegistry.find(x=>x.id===saved.id).status,'verified');assert.equal(st.backtestRuns.length,2);
 checks.push('parallel-forecast-verification-idempotent');
 console.log(JSON.stringify({status:'PASS',checks,scope:'synthetic File provider actual backtest and forecast verification API routes'}));
}finally{await browser.close()}
