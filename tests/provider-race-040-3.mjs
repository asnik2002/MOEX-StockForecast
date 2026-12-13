// Actual getHistory call sites with test-only delayed synthetic File provider responses.
import {chromium} from 'playwright';import {pathToFileURL,fileURLToPath} from 'node:url';import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true}),checks=[];
const url=pathToFileURL(fileURLToPath(new URL('../dist/MOEX_StockForecast_040_3.html',import.meta.url))).href;
try{
 const ctx=await browser.newContext({serviceWorkers:'block'});await ctx.route(/^https?:\/\//,r=>r.abort());
 const open=async()=>{const p=await ctx.newPage();await p.goto(url,{waitUntil:'load',timeout:45000});await p.waitForFunction(()=>typeof __appStoreStorageMode!=='undefined'&&__appStoreStorageMode==='IndexedDB');return p};
 const a=await open(),b=await open();
 await a.evaluate(()=>commitStoreMutation(base=>({...base,settings:{...base.settings,dataSourceProfile:'offline',primaryDataSource:'file',dataSourceFallback:false,dataProviders:{...base.settings.dataProviders,file:{...base.settings.dataProviders.file,enabled:true}}}})));
 await a.evaluate(()=>importProviderFile(new File([JSON.stringify({ticker:'SBER',items:[{date:'2025-01-02',open:100,high:101,low:99,close:100,volume:10}]})],'SBER.json',{type:'application/json'})));
 await b.evaluate(()=>sf4SyncNow());
 assert.deepEqual(await a.evaluate(()=>providerOrder()),['file']);assert.deepEqual(await b.evaluate(()=>providerOrder()),['file']);
 await a.evaluate(()=>{window.qaFetchEntered=false;fetchProviderBars=async()=>{window.qaFetchEntered=true;return new Promise(resolve=>window.qaFetchRelease=()=>resolve([{date:'2025-01-02',open:100,high:101,low:99,close:100,volume:10}]))}});
 await b.evaluate(()=>{fetchProviderBars=async()=>[{date:'2025-01-02',open:120,high:121,low:119,close:120,volume:10}]});
 const older=a.evaluate(async()=>{try{await getHistory('SBER',1);return null}catch(e){return e.code}});
 await a.waitForFunction(()=>window.qaFetchEntered===true);
 const newer=await b.evaluate(()=>getHistory('SBER',1));assert.equal(newer[0].close,120);
 await a.evaluate(()=>window.qaFetchRelease());assert.equal(await older,'STALE_PROVIDER');
 const cached=await b.evaluate(async()=>{const key='history-v2:file:SBER:'+String(store.settings.board||'TQBR')+':MOEX:'+String(store.settings.dataSourceMode||'auto')+':D1:1';return (await historyCacheGet(key))[0].close});
 assert.equal(cached,120);checks.push('actual-history-path-out-of-order');
 const key='history:qa-pre-restore';const ticket=await a.evaluate(key=>sf4ReserveCache(key),key);
 await b.evaluate(async()=>{await sf4SyncNow();const candidate=prepareBackupCandidate({backup_format:'moex-stock-forecast-indexeddb-v4',data:safeClone(store),auxiliary:{}});await commitBackupCandidate(candidate)});
 const rejected=await a.evaluate(async({key,ticket})=>{try{await sf4CommitCache(key,ticket,()=>true);return null}catch(e){return e.code}},{key,ticket});
 assert.equal(rejected,'STALE_PROVIDER');checks.push('restore-invalidates-inflight-cache-ticket');
 // Exercise the visible profile panel, not only the underlying functions.
 await b.evaluate(()=>setPage('settings'));const panel=b.locator('#sf4-profile-panel');await panel.waitFor();
 await panel.locator('input').fill('QA visible profile');
 await panel.getByRole('button',{name:'Сохранить текущие настройки в профиль',exact:true}).click();
 await b.waitForFunction(async()=> (await idbReadAppStore()).settingsProfiles.some(x=>x.name==='QA visible profile'&&x.revision===1));
 const profile=await b.evaluate(async()=> (await idbReadAppStore()).settingsProfiles.find(x=>x.name==='QA visible profile'));assert.ok(profile.id);assert.equal(Object.hasOwn(profile.settings,'dataProviders'),false);
 await b.locator('#sf4-profile-panel select').selectOption(profile.id);
 await b.evaluate(theme=>setTheme(theme==='ocean'?'light':'ocean'),profile.settings.theme);
 await b.locator('#sf4-profile-panel').getByRole('button',{name:'Применить профиль',exact:true}).click();
 await b.waitForFunction(async theme=>(await idbReadAppStore()).settings.theme===theme,profile.settings.theme);
 checks.push('visible-profile-create-and-apply');
 console.log(JSON.stringify({status:'PASS',checks,scope:'actual getHistory with delayed test-only synthetic provider, restore invalidation, visible profile panel'}));
}finally{await browser.close()}
