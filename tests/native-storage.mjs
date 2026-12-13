// New native storage/backup integration; fresh browser profile, synthetic data only.
import { chromium } from 'playwright';
import { pathToFileURL,fileURLToPath } from 'node:url';
import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true});
const done=[];
try{
 const context=await browser.newContext({acceptDownloads:true,serviceWorkers:'block'});
 await context.route(/^https?:\/\//,r=>r.abort());
 const url=pathToFileURL(fileURLToPath(new URL('../app/MOEX_StockForecast_040.html',import.meta.url))).href;
 const open=async()=>{const page=await context.newPage();await page.goto(url,{waitUntil:'load',timeout:45000});
   await page.waitForFunction(()=>typeof idbReadAppStore==='function'&&typeof __appStoreStorageMode!=='undefined'&&__appStoreStorageMode==='IndexedDB',{}, {timeout:20000});
   return page;};
 const a=await open(),b=await open();
 const capability=await a.evaluate(async()=>{const db=await openHistoryDB();return {native:db instanceof IDBDatabase,version:db.version,stores:[...db.objectStoreNames],locks:!!navigator.locks?.request};});
 assert.equal(capability.native,true);assert.equal(capability.version,2);
 assert.ok(capability.stores.includes('history')&&capability.stores.includes('appState'));assert.equal(capability.locks,true);done.push('native-idb-and-locks');
 const importOne=(page,day,close)=>page.evaluate(async({day,close})=>{
   const rows=[{date:day,open:close,high:close+1,low:close-1,close,volume:10}];
   const r=await importProviderFile(new File([JSON.stringify({ticker:'QATEST',items:rows})],'QATEST.json',{type:'application/json'}));
   return {count:r.count,lock:window.__SF4_STORE_WRITER_LOCK_STATUS,mode:__appStoreStorageMode};
 },{day,close});
 const results=await Promise.all([importOne(a,'2025-01-02',101),importOne(b,'2025-01-03',102)]);
 for(const r of results){assert.equal(r.lock,'web-locks-exclusive');assert.equal(r.mode,'IndexedDB');}
 const dates=await a.evaluate(async()=>((await idbReadAppStore()).importedData.QATEST||[]).map(r=>r.date));
 assert.deepEqual(dates,['2025-01-02','2025-01-03']);done.push('concurrent-import-no-lost-update');
 // Synchronize the exporting tab from authoritative state before exporting.
 await a.evaluate(()=>sf4WithStoreWriterLock(()=>sf4RefreshStoreUnderWriterLock()));
 await importOne(a,'2025-01-02',105);
 const saved=await a.evaluate(async()=> (await idbReadAppStore()).importedData.QATEST.map(r=>[r.date,r.close]));
 assert.deepEqual(saved,[['2025-01-02',105],['2025-01-03',102]]);done.push('merge-replaces-duplicate-date');
 const invalid=await a.evaluate(async()=>{
   try{await importProviderFile(new File(['date;open;high;low;close;ticker\n2025-01-04;10;11;9;10;OTHER'],'QATEST.csv'));return false}catch{return true}
 });
 assert.equal(invalid,true);done.push('reject-mixed-ticker');
 await a.evaluate(()=>sessionStorage.setItem('qa.private.token','QA_SESSION_ONLY_123'));
 const dl=a.waitForEvent('download',{timeout:30000});
 await a.evaluate(()=>exportBackup());
 const download=await dl;
 const raw=await readFile(await download.path(),'utf8'),backup=JSON.parse(raw);
 assert.equal(backup.backup_format,'moex-stock-forecast-indexeddb-v4');
 assert.equal(backup.data.importedData.QATEST.length,2);
 assert.ok(!raw.includes('QA_SESSION_ONLY_123'));done.push('actual-backup-download-no-session-secret');
 const restored=await a.evaluate(async payload=>{
   let reject=false;
   try{prepareBackupCandidate(JSON.parse('{"__proto__":{"polluted":true},"securities":[]}'))}catch{reject=true}
   const candidate=prepareBackupCandidate(payload);
   await commitBackupCandidate(candidate);
   return {reject,polluted:({}).polluted===true,rows:(await idbReadAppStore()).importedData.QATEST.map(r=>[r.date,r.close])};
 },backup);
 assert.equal(restored.reject,true);assert.equal(restored.polluted,false);assert.deepEqual(restored.rows,saved);done.push('backup-restore-and-prototype-rejection');
 await a.reload({waitUntil:'load',timeout:45000});
 await a.waitForFunction(()=>typeof __appStoreStorageMode!=='undefined'&&__appStoreStorageMode==='IndexedDB');
 assert.deepEqual(await a.evaluate(async()=> (await idbReadAppStore()).importedData.QATEST.map(r=>[r.date,r.close])),saved);
 done.push('idb-reload');
 console.log(JSON.stringify({status:'PASS',checks:done,scope:'native Chromium on CI runner, not corporate Windows 11 or full concurrent lifecycle'}));
}finally{await browser.close();}
