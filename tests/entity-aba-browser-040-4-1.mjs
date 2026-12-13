// Native pending regression; no synthetic browser replacements.
import {chromium} from 'playwright';import {pathToFileURL,fileURLToPath} from 'node:url';import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true});
try{
 const ctx=await browser.newContext({serviceWorkers:'block'});await ctx.route(/^https?:\/\//,r=>r.abort());
 const url=pathToFileURL(fileURLToPath(new URL('../dist/MOEX_StockForecast_040_4_1.html',import.meta.url))).href;
 const open=async()=>{const p=await ctx.newPage();await p.goto(url,{waitUntil:'load',timeout:45000});await p.waitForFunction(()=>typeof __appStoreStorageMode!=='undefined'&&__appStoreStorageMode==='IndexedDB'&&typeof store!=='undefined'&&store?.__sf4EntitySchema===2);return p};
 const a=await open(),b=await open();
 const state=()=>a.evaluate(()=>idbReadAppStore());
 const put=(p,value)=>p.evaluate(value=>commitStoreMutation(base=>{const w={...base.watchlists};if(value===null)delete w.QA_ABA;else w.QA_ABA=value;return {...base,watchlists:w}}),value);
 await put(a,['SBER']);await b.evaluate(()=>sf4SyncNow());
 const seen=await b.evaluate(()=>sf4EntityView(store,'watchlist','QA_ABA'));
 await put(a,null);await put(a,['SBER']);
 assert.ok((await state()).__sf4EntityRevisions.some(x=>x.key===seen.key&&x.revision===seen.revision+2));
 const refused=await b.evaluate(async seen=>{try{await commitStoreMutation(base=>{sf4AssertEntity(base,seen,'watchlist','QA_ABA');return {...base,watchlists:{...base.watchlists,QA_ABA:[]}}});return null}catch(e){return e.code}},seen);
 assert.equal(refused,'STALE_STORE');assert.deepEqual((await state()).watchlists.QA_ABA,['SBER']);
 await put(a,null);await b.evaluate(()=>sf4SyncNow());const absent=await b.evaluate(()=>sf4EntityView(store,'watchlist','QA_ABA'));
 await put(a,[]);await put(a,null);
 const second=await b.evaluate(async seen=>{try{await commitStoreMutation(base=>{sf4AssertEntity(base,seen,'watchlist','QA_ABA');return base});return null}catch(e){return e.code}},absent);
 assert.equal(second,'STALE_STORE');
 await b.reload({waitUntil:'load'});await b.waitForFunction(()=>store?.__sf4EntitySchema===2&&__appStoreStorageMode==='IndexedDB');
 assert.equal(await b.evaluate(()=>sf4RevisionStateValid(store)),true);
 console.log(JSON.stringify({status:'PASS',checks:['startup-revision-migration','native-delete-recreate-ABA','native-absence-ABA','persisted-tombstone-after-reload']}));
}finally{await browser.close()}
