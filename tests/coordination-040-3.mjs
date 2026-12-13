// Native multi-tab integration, synthetic data only.
import {chromium} from 'playwright';import {pathToFileURL,fileURLToPath} from 'node:url';import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true}),checks=[];
const url=pathToFileURL(fileURLToPath(new URL('../dist/MOEX_StockForecast_040_3.html',import.meta.url))).href;
try{
 const ctx=await browser.newContext({serviceWorkers:'block'});await ctx.route(/^https?:\/\//,r=>r.abort());
 async function open(noLocks=false){const p=await ctx.newPage();if(noLocks)await p.addInitScript(()=>Object.defineProperty(navigator,'locks',{value:undefined,configurable:true}));await p.goto(url,{waitUntil:'load',timeout:45000});await p.waitForFunction(()=>typeof __appStoreStorageMode!=='undefined'&&['IndexedDB','Read-only'].includes(__appStoreStorageMode),{}, {timeout:20000});return p}
 const a=await open(),b=await open();
 const state=()=>a.evaluate(()=>idbReadAppStore());
 const initial=await a.evaluate(()=>sf4SaveProfile('qa-profile',null,{name:'QA profile',settings:{theme:'ocean'}}));
 await b.waitForFunction(()=>window.__SF4_REMOTE_CHANGES>0);assert.equal(await b.evaluate(()=>sf4ProfileGet('qa-profile')),null);
 await b.evaluate(()=>sf4SyncNow());assert.equal((await b.evaluate(()=>sf4ProfileGet('qa-profile'))).revision,1);
 const update=(p,name)=>p.evaluate(({initial,name})=>sf4SaveProfile('qa-profile',sf4ProfileToken(initial),{name,settings:{theme:'light'}}),{initial,name});
 const results=await Promise.allSettled([update(a,'A'),update(b,'B')]);assert.equal(results.filter(x=>x.status==='fulfilled').length,1);assert.equal(results.filter(x=>x.status==='rejected').length,1);
 assert.equal((await state()).settingsProfiles.find(x=>x.id==='qa-profile').revision,2);checks.push('profile-revision-conflict-and-notification');
 await Promise.all([a.evaluate(()=>sf4UpdateNews('qa-news-a','read',true)),b.evaluate(()=>sf4UpdateNews('qa-news-b','read',true))]);
 const news=await a.evaluate(()=>newsReadState());assert.ok(news.read.includes('qa-news-a')&&news.read.includes('qa-news-b'));checks.push('aux-news-concurrent-deltas');
 const key='history:qa-provider-race',old=await a.evaluate(k=>sf4ReserveCache(k),key),fresh=await b.evaluate(k=>sf4ReserveCache(k),key);
 const write=(p,ticket,close)=>p.evaluate(({key,ticket,close})=>sf4CommitCache(key,ticket,()=>historyCachePutLocked('qa-provider-race',[{date:'2025-01-02',open:close,high:close+1,low:close-1,close,volume:10}])),{key,ticket,close});
 assert.equal(await write(b,fresh,120),true);await assert.rejects(write(a,old,100),/Stale provider response/);
 assert.equal(await a.evaluate(async()=> (await historyCacheGet('qa-provider-race'))[0].close),120);checks.push('out-of-order-cache-response-refused');
 // Stress actual locked forecast save API. Two, five and ten concurrent tabs.
 const pages=[a,b];for(const count of [2,5,10]){
  while(pages.length<count)pages.push(await open());
  const before=(await state()).forecastRegistry.length;
  await Promise.all(pages.map((p,i)=>p.evaluate(({count,i})=>api('/api/forecast/save',{method:'POST',body:{record:{ticker:'SBER',asOf:'2025-01-02',lastPrice:100,observations:100,forecasts:[{horizon:1,price:100+count+i,models:[{id:'naive',price:100+count+i}]}]}}}),{count,i})));
  const after=(await state()).forecastRegistry;assert.equal(after.length,before+count);assert.equal(new Set(after.map(x=>x.id)).size,after.length);checks.push('concurrent-tabs-'+count);
 }
 // Simulate a pending recovery snapshot using actual helper, then start a no-lock reader.
 await a.evaluate(()=>sf4WithStoreWriterLock(async()=>{const latest=await idbReadAppStore();latest.settings.theme='ocean';writePendingLocalStore(latest)}));
 const ro=await open(true);assert.equal(await ro.evaluate(()=>__appStoreStorageMode),'Read-only');assert.equal(await ro.evaluate(()=>store.settings.theme),'ocean');
 assert.equal(await ro.evaluate(()=>!!readPendingLocalStore()),true);
 const refused=await ro.evaluate(async()=>{try{await commitStoreMutation(base=>({...base,settings:{...base.settings,theme:'light'}}));return null}catch(e){return e.code}});
 assert.equal(refused,'NO_WEB_LOCKS');assert.equal(await ro.evaluate(()=>!!readPendingLocalStore()),true);await ro.close();
 const recovered=await open();assert.equal(await recovered.evaluate(()=>!!readPendingLocalStore()),false);assert.equal((await state()).settings.theme,'ocean');checks.push('no-lock-read-only-pending-recovery');
 console.log(JSON.stringify({status:'PASS',checks,scope:'native Chromium synthetic concurrent tabs; controlled missing-lock test; not corporate endpoint acceptance'}));
}finally{await browser.close()}
