// Native Chromium: concurrent domain mutations and optimistic conflicts in generated 040.2.
import { chromium } from 'playwright';
import { pathToFileURL,fileURLToPath } from 'node:url';
import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true}),checks=[];
try{
 const ctx=await browser.newContext({acceptDownloads:true,serviceWorkers:'block'});
 await ctx.route(/^https?:\/\//,r=>r.abort());
 const url=pathToFileURL(fileURLToPath(new URL('../dist/MOEX_StockForecast_040_2.html',import.meta.url))).href;
 async function open(){const p=await ctx.newPage();await p.goto(url,{waitUntil:'load',timeout:45000});await p.waitForFunction(()=>typeof __appStoreStorageMode!=='undefined'&&__appStoreStorageMode==='IndexedDB');return p}
 const a=await open(),b=await open();
 const state=()=>a.evaluate(()=>idbReadAppStore());
 const call=(p,path,method,body={})=>p.evaluate(({path,method,body})=>api(path,{method,body}),{path,method,body});
 const forecast=(ticker,price)=>({record:{ticker,asOf:'2025-01-02',lastPrice:100,observations:100,forecasts:[{horizon:1,price,models:[{id:'naive',price}]}]}});
 await Promise.all([call(a,'/api/forecast/save','POST',forecast('SBER',101)),call(b,'/api/forecast/save','POST',forecast('SBER',102))]);
 let st=await state();assert.equal(st.forecastRegistry.length,2);assert.equal(st.forecasts.length,2);assert.equal(new Set(st.forecastRegistry.map(x=>x.id)).size,2);checks.push('parallel-forecast-save');
 const tx=(p,id,side,qty)=>p.evaluate(({id,side,qty})=>commitStoreMutation(base=>({...base,transactions:[...base.transactions,{id,ticker:'SBER',side,qty,price:100,commission:0,date:'2025-01-02',createdAt:side==='BUY'?1:2}]})),{id,side,qty});
 await Promise.all([tx(a,'qa-buy-a','BUY',2),tx(b,'qa-buy-b','BUY',2)]);
 let sells=await Promise.allSettled([tx(a,'qa-sell-a','SELL',3),tx(b,'qa-sell-b','SELL',3)]);
 assert.equal(sells.filter(x=>x.status==='fulfilled').length,1);assert.equal(sells.filter(x=>x.status==='rejected').length,1);
 st=await state();assert.equal(st.transactions.filter(x=>x.id.startsWith('qa-buy')).length,2);assert.equal(st.transactions.filter(x=>x.id.startsWith('qa-sell')).length,1);checks.push('portfolio-concurrent-oversell-refused');
 // Exercise actual backtest delete route on independent seeded records, with concurrent forecast save.
 await a.evaluate(()=>commitStoreMutation(base=>({...base,backtestRuns:[{id:'qa-run-a'},{id:'qa-run-b'}]})));
 await Promise.all([call(a,'/api/backtest/runs/qa-run-a','DELETE'),call(b,'/api/backtest/runs/qa-run-b','DELETE'),call(b,'/api/forecast/save','POST',forecast('SBER',103))]);
 st=await state();assert.equal(st.backtestRuns.length,0);assert.equal(st.forecastRegistry.length,3);checks.push('parallel-backtest-delete-and-forecast-save');
 await Promise.all([a.evaluate(()=>setTheme('ocean')),b.evaluate(()=>setLanguage('en'))]);
 st=await state();assert.equal(st.settings.theme,'ocean');assert.equal(st.settings.language,'en');checks.push('parallel-settings-different-keys');
 // Observe a fresh state in b, then submit a legacy stale whole-store draft after a writes.
 await b.evaluate(()=>flushAppStore());await a.evaluate(()=>setTheme('light'));
 const stale=await b.evaluate(async()=>{try{store.settings.theme='dark';await persist();return null}catch(e){return e.code}});
 assert.equal(stale,'STALE_STORE');assert.equal((await state()).settings.theme,'light');checks.push('legacy-stale-full-snapshot-rejected');
 await b.evaluate(()=>flushAppStore());await b.evaluate(async()=>{store.settings.theme='dark';await persist()});
 assert.equal((await state()).settings.theme,'dark');checks.push('fresh-legacy-snapshot-accepted');
 const candle=close=>[{date:'2025-01-02',open:close,high:close+1,low:close-1,close,volume:10}];
 const put=(p,close)=>p.evaluate(rows=>historyCachePut('qa-shared-cache',rows),candle(close));
 const get=p=>p.evaluate(async()=> (await historyCacheGet('qa-shared-cache',3600000))?.[0]?.close);
 assert.equal(await put(a,100),true);assert.equal(await get(b),100);assert.equal(await put(a,120),true);assert.equal(await get(b),120);checks.push('cache-read-observes-other-tab-update');
 const dl=b.waitForEvent('download',{timeout:30000});await b.evaluate(()=>exportBackup());const backup=JSON.parse(await readFile(await (await dl).path(),'utf8'));
 assert.equal(backup.data.forecastRegistry.length,3);assert.equal(backup.data.transactions.length,3);assert.equal(backup.data.settings.theme,'dark');assert.equal(backup.historyCache.find(x=>x.key==='qa-shared-cache').items[0].close,120);checks.push('export-authoritative-state-and-cache');
 console.log(JSON.stringify({status:'PASS',checks,scope:'isolated Chromium, synthetic domain mutations, no live acceptance'}));
}finally{await browser.close()}
