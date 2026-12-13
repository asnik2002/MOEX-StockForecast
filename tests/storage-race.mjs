// Real Chromium: baseline reproduction plus candidate regression.
import { chromium } from 'playwright';
import { pathToFileURL,fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true});
const done=[];
const lockName='moex-stockforecast-store-writer-v1';
const candle=(date,close)=>({date,open:close,high:close+1,low:close-1,close,volume:10});
const check=async(p)=>p.evaluate(async()=> (await idbReadAppStore()).importedData.QARACE?.map(r=>[r.date,r.close])||[]);
async function scenario(path,patched){
 const ctx=await browser.newContext({serviceWorkers:'block'});
 await ctx.route(/^https?:\/\//,r=>r.abort());
 const url=pathToFileURL(fileURLToPath(new URL(path,import.meta.url))).href;
 const open=async()=>{const p=await ctx.newPage();p.setDefaultTimeout(20000);await p.goto(url,{waitUntil:'load',timeout:45000});await p.waitForFunction(()=>typeof __appStoreStorageMode!=='undefined'&&__appStoreStorageMode==='IndexedDB');return p};
 const imp=(p,date,close)=>p.evaluate(async row=>importProviderFile(new File([JSON.stringify({ticker:'QARACE',items:[row]})],'QARACE.json',{type:'application/json'})),candle(date,close));
 const a=await open(),b=await open();
 try{
  await imp(a,'2025-01-02',101);
  assert.deepEqual(await check(a),[['2025-01-02',101]]);
  // b has a pre-import snapshot: same function invoked by pagehide and visibilitychange.
  assert.equal(await b.evaluate(()=>store.importedData.QARACE?.length||0),0);
  await b.evaluate(()=>flushAppStore());
  assert.deepEqual(await check(a),patched?[['2025-01-02',101]]:[]);
  done.push(patched?'stale-flush-preserves-import':'baseline-stale-flush-reproduced');
  if(!patched)return;
  await imp(a,'2025-01-03',102);
  // Close a stale tab and observe confirmed DB state in another tab.
  await b.evaluate(()=>window.dispatchEvent(new PageTransitionEvent('pagehide')));
  await b.evaluate(()=>__storeMutationChain);
  await b.close();
  assert.deepEqual(await check(a),[['2025-01-02',101],['2025-01-03',102]]);
  done.push('pagehide-and-close');
  const c=await open();
  // A stale theme update must merge against current state, not clobber imported rows.
  await imp(a,'2025-01-04',103);
  await c.evaluate(()=>setTheme('ocean'));
  assert.equal((await check(a)).length,3);
  done.push('stale-theme-update');
  const prepare=async(p,day,price,key,theme)=>p.evaluate(({row,key,theme})=>{
   const data=safeClone(store);data.importedData.QARACE=[row];
   const payload={backup_format:'moex-stock-forecast-indexeddb-v4',data,historyCache:[{key,savedAt:1,items:[row]}],auxiliary:{'moex-theme':theme}};
   window.qaBackup=prepareBackupCandidate(payload);
  },{row:candle(day,price),key,theme});
  await prepare(a,'2025-02-01',201,'qa-first','dark');
  await prepare(c,'2025-02-02',202,'qa-second','light');
  // Hold the real lock and queue two real restore requests in observed order.
  await a.evaluate(name=>{window.qaHeld=false;window.qaHold=navigator.locks.request(name,async()=>{window.qaHeld=true;await new Promise(r=>window.qaRelease=r)});},lockName);
  await a.waitForFunction(()=>window.qaHeld===true);
  const first=a.evaluate(()=>commitBackupCandidate(window.qaBackup));
  await a.waitForFunction(async name=>(await navigator.locks.query()).pending.filter(x=>x.name===name).length===1,lockName);
  const second=c.evaluate(()=>commitBackupCandidate(window.qaBackup));
  await a.waitForFunction(async name=>(await navigator.locks.query()).pending.filter(x=>x.name===name).length===2,lockName);
  assert.equal((await check(a)).length,3);
  await a.evaluate(()=>window.qaRelease());
  await Promise.all([first,second]);
  assert.deepEqual(await check(a),[['2025-02-02',202]]);
  assert.equal(await a.evaluate(()=>localStorage.getItem('moex-theme')),'light');
  done.push('two-restores-serialized');
  // Two prepared backups in a single tab must retain their own cache/aux metadata.
  await prepare(a,'2025-03-01',301,'qa-A','dark');
  await a.evaluate(()=>window.qaFirst=window.qaBackup);
  await prepare(a,'2025-03-02',302,'qa-B','light');
  await a.evaluate(()=>commitBackupCandidate(window.qaFirst));
  const cache=()=>a.evaluate(async()=>{const db=await openHistoryDB();return new Promise((resolve,reject)=>{const req=db.transaction('history','readonly').objectStore('history').getAllKeys();req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error)})});
  assert.deepEqual(await cache(),['qa-A']);
  assert.equal(await a.evaluate(()=>localStorage.getItem('moex-theme')),'dark');
  assert.deepEqual(await check(a),[['2025-03-01',301]]);
  done.push('prepared-backup-metadata-isolation');
  // Inject failure in native history.put after appState.put and history.clear are queued.
  await prepare(a,'2025-04-01',401,'qa-fail','light');
  const failed=await a.evaluate(async()=>{
   const orig=IDBObjectStore.prototype.put;
   IDBObjectStore.prototype.put=function(...args){if(this.name==='history')throw Error('QA injected native transaction failure');return orig.apply(this,args)};
   try{await commitBackupCandidate(window.qaBackup);return false}catch{return true}finally{IDBObjectStore.prototype.put=orig}
  });
  assert.equal(failed,true);
  assert.deepEqual(await check(a),[['2025-03-01',301]]);
  assert.deepEqual(await cache(),['qa-A']);
  assert.equal(await a.evaluate(()=>localStorage.getItem('moex-theme')),'dark');
  done.push('idb-transaction-and-aux-rollback');
  await a.reload({waitUntil:'load'});await a.waitForFunction(()=>__appStoreStorageMode==='IndexedDB');
  assert.deepEqual(await check(a),[['2025-03-01',301]]);
  done.push('reload-after-abort');
 }finally{await ctx.close()}
}
try{await scenario('../app/MOEX_StockForecast_040.html',false);await scenario('../dist/MOEX_StockForecast_040_1.html',true);
console.log(JSON.stringify({status:'PASS',checks:done,scope:'native Chromium synthetic isolated contexts; explicit lifecycle event, tab close, queued restore and native IDB rollback'}));
}finally{await browser.close()}
