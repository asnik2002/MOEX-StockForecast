// Candidate 040.2: deterministic patch of verified 040.1. Original HTML is never changed.
import { readFileSync,writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
const sha=(x,enc='hex')=>createHash('sha256').update(x).digest(enc);
execFileSync(process.execPath,[fileURLToPath(new URL('./build-040-1.mjs',import.meta.url))],{stdio:'inherit'});
const parent=readFileSync(new URL('../dist/MOEX_StockForecast_040_1.html',import.meta.url),'utf8');
const expected='eda270ca145ac156cc2f033bf2680e7f036846ab1b5b815e3a647c08c9ee9580';
assert.equal(sha(parent),expected);
const once=(s,a,b)=>{assert.equal(s.split(a).length,2,'Anchor must be unique: '+a.slice(0,150));return s.replace(a,()=>b)};
let html=once(parent,'<title>MOEX StockForecast 4.0 Professional · Candidate 040.1 · NON-RELEASE</title>','<title>MOEX StockForecast 4.0 Professional · Candidate 040.2 · NON-RELEASE</title>');
let changed=0,oldHash,newHash;
html=html.replace(/<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi,(whole,attrs,body)=>{
 if(!body.includes('function sf4RefreshStoreUnderWriterLock()')||!body.includes('function commitBackupCandidate('))return whole;
 changed++;let b=body;
 const r=(a,z)=>{b=once(b,a,z)};
 // Keep an observed durable snapshot for optimistic conflict detection in legacy full-store saves.
 r('let __storeMutationChain=Promise.resolve();',`let __storeMutationChain=Promise.resolve();
 let __sf4ObservedState=null;
 function sf4SnapshotKey(value){
  const ordered=v=>Array.isArray(v)?v.map(ordered):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,ordered(v[k])])):v;
  return JSON.stringify(ordered(safeClone(value)));
 }
 function sf4Observe(value){if(!__SERVER_MODE)__sf4ObservedState=sf4SnapshotKey(value);return value}
 function sf4Conflict(){const error=Error('Конфликт сохранения: данные изменены в другой вкладке. Обновите данные и повторите изменение.');error.code='STALE_STORE';return error}
 function sf4AssertUnchanged(expected,actual){if(expected===null||expected!==sf4SnapshotKey(actual))throw sf4Conflict()}
`);
 r('function loadPersistentStore(){return sf4WithStoreWriterLock(loadPersistentStoreUnderWriterLock)}','function loadPersistentStore(){return sf4WithStoreWriterLock(async()=>sf4Observe(await loadPersistentStoreUnderWriterLock()))}');
 r('store=normalized}}\nfunction commitStoreMutation','store=sf4Observe(normalized)}else throw Error("Persistent state unavailable; write refused")}\nfunction commitStoreMutation');
 r("if(__SERVER_MODE)await api('/api/store',{method:'POST',body:candidate});else await writeStoreSnapshot(candidate);store=candidate;marketCache=null;","const issues=validateLocalStore(candidate);if(issues.length)throw Error(issues.slice(0,10).join('; '));if(__SERVER_MODE)await api('/api/store',{method:'POST',body:candidate});else await writeStoreSnapshot(candidate);store=sf4Observe(candidate);marketCache=null;");
 r('store=candidate;market=[];marketCache=null;','store=sf4Observe(candidate);market=[];marketCache=null;');
 r("store=candidate;\n  setAppStoreStatus(pending?", "store=sf4Observe(candidate);\n  setAppStoreStatus(pending?");
 r('function saveLocalStore(){const operation=()=>sf4WithStoreWriterLock(async()=>{await sf4RefreshStoreUnderWriterLock();return writeStoreSnapshot(store)});const task=__storeMutationChain.then(operation,operation);__storeMutationChain=task.then(()=>undefined,()=>undefined);return task}','function saveLocalStore(){return flushAppStore()}');
 // Legacy full-store API refuses stale replacement. Capture expected and draft before queuing.
 r("if(p==='/api/store'&&method==='POST'){const candidate={...store};","if(p==='/api/store'&&method==='POST'){const expected=__sf4ObservedState,draft=safeClone(body);await commitStoreMutation(base=>{sf4AssertUnchanged(expected,base);const candidate={...base};");
 r("if(body?.[k]!==undefined)candidate[k]=body[k];candidate.settings=", "if(draft?.[k]!==undefined)candidate[k]=draft[k];candidate.settings=");
 r("await writeStoreSnapshot(candidate);store=candidate;return{ok:true}}\n if(p==='/api/market'", "return candidate});return{ok:true}}\n if(p==='/api/market'");
 // All remaining standalone snapshot call sites become explicit locked mutations.
 r('store.backtestRuns=[result,...(store.backtestRuns||[]).filter(x=>x.id!==result.id)].slice(0,50);await writeStoreSnapshot(store);','await commitStoreMutation(base=>({...base,backtestRuns:[result,...(base.backtestRuns||[]).filter(x=>x.id!==result.id)].slice(0,50)}));');
 r(",candidate={...store,securities:[...store.securities,sec]},issues=validateLocalStore(candidate);if(issues.length)throw Error(issues.join('; '));await writeStoreSnapshot(candidate);store=candidate;return{ok:true,security:sec}",";await commitStoreMutation(base=>{if(base.securities.some(x=>x.ticker===t))throw Error('Тикер уже существует');return {...base,securities:[...base.securities,sec]}});return{ok:true,security:sec}");
 r("const rows=[...(Array.isArray(store.fundamentals?.[t])?store.fundamentals[t]:[]),r].slice(-100),candidate={...store,fundamentals:{...(store.fundamentals||{}),[t]:rows}},issues=validateLocalStore(candidate);if(issues.length)throw Error(issues.join('; '));await writeStoreSnapshot(candidate);store=candidate;return{ok:true,count:rows.length,record:r}","let count=0;await commitStoreMutation(base=>{if(!base.securities.some(x=>x.ticker===t))throw Error('Тикер удалён');const rows=[...(base.fundamentals?.[t]||[]),r].slice(-100);count=rows.length;return {...base,fundamentals:{...base.fundamentals,[t]:rows}}});return{ok:true,count,record:r}");
 r("let ids=new Set(Array.isArray(body.ids)?body.ids:[]),notifications=(store.notifications||[]).map(n=>ids.has(n.id)?{...n,read:true}:n),candidate={...store,notifications};await writeStoreSnapshot(candidate);store=candidate;return{ok:true}","const ids=new Set(Array.isArray(body.ids)?body.ids:[]);await commitStoreMutation(base=>({...base,notifications:(base.notifications||[]).map(n=>ids.has(n.id)?{...n,read:true}:n)}));return{ok:true}");
 r("store.backtestRuns=(store.backtestRuns||[]).filter(x=>x.id!==id);await writeStoreSnapshot(store);","await commitStoreMutation(base=>({...base,backtestRuns:(base.backtestRuns||[]).filter(x=>x.id!==id)}));");
 r("store.forecastRegistry=[...(store.forecastRegistry||[]),entry].slice(-1000);store.forecasts=[...(store.forecasts||[]),{savedAt:new Date().toISOString(),...rec}].slice(-1000);await writeStoreSnapshot(store);","await commitStoreMutation(base=>({...base,forecastRegistry:[...(base.forecastRegistry||[]),entry].slice(-1000),forecasts:[...(base.forecasts||[]),{savedAt:new Date().toISOString(),...rec}].slice(-1000)}));");
 r("byDate=new Map(rows.map((x,i)=>[x.date,i])),scores=[...(store.forecastAccuracy||[])];let checked=0;for(const rec of (store.forecastRegistry||[]))","byDate=new Map(rows.map((x,i)=>[x.date,i]));let checked=0;await commitStoreMutation(base=>{const scores=[...(base.forecastAccuracy||[])];for(const rec of (base.forecastRegistry||[]))");
 r("store.forecastAccuracy=scores.slice(-10000);store.forecastRegistry=(store.forecastRegistry||[]).map(rec=>({...rec,status:scores.some(s=>s.recordId===rec.id)?'verified':'pending'}));store.forecastVerificationAt=new Date().toISOString();await writeStoreSnapshot(store);","return {...base,forecastAccuracy:scores.slice(-10000),forecastRegistry:(base.forecastRegistry||[]).map(rec=>({...rec,status:scores.some(s=>s.recordId===rec.id)?'verified':'pending'})),forecastVerificationAt:new Date().toISOString()}});");
 r("store.forecastOptimizations=[...(store.forecastOptimizations||[]),result].slice(-100);await writeStoreSnapshot(store);","await commitStoreMutation(base=>({...base,forecastOptimizations:[...(base.forecastOptimizations||[]),result].slice(-100)}));");
 r("const all=(store.screenerPresets||[]).filter(x=>x.id!==id);store.screenerPresets=[...all,item].slice(-100);await writeStoreSnapshot(store);","await commitStoreMutation(base=>({...base,screenerPresets:[...(base.screenerPresets||[]).filter(x=>x.id!==id),item].slice(-100)}));");
 r("store.screenerPresets=(store.screenerPresets||[]).filter(x=>x.id!==id);await writeStoreSnapshot(store);","await commitStoreMutation(base=>({...base,screenerPresets:(base.screenerPresets||[]).filter(x=>x.id!==id)}));");
 r("const previous=store.sectorMappings||{};store.sectorMappings={...mapping};store.sectorAudit=[...(store.sectorAudit||[]),{at:new Date().toISOString(),changed:Object.keys(mapping).filter(t=>previous[t]!==mapping[t]),count:Object.keys(mapping).length}].slice(-1000);await writeStoreSnapshot(store);","const expected=sf4SnapshotKey(store.sectorMappings||{});await commitStoreMutation(base=>{const previous=base.sectorMappings||{};sf4AssertUnchanged(expected,previous);return {...base,sectorMappings:{...mapping},sectorAudit:[...(base.sectorAudit||[]),{at:new Date().toISOString(),changed:Object.keys(mapping).filter(t=>previous[t]!==mapping[t]),count:Object.keys(mapping).length}].slice(-1000)}});");
 r("store.anomalyConfig=standaloneValidateAnomalyConfig(body);await writeStoreSnapshot(store);return store.anomalyConfig","const next=standaloneValidateAnomalyConfig(body),expected=sf4SnapshotKey(store.anomalyConfig??null);await commitStoreMutation(base=>{sf4AssertUnchanged(expected,base.anomalyConfig??null);return {...base,anomalyConfig:next}});return store.anomalyConfig");
 r("store.anomalyAcknowledgements=store.anomalyAcknowledgements||{};const rows=Array.isArray(body.items)?body.items:[{ticker:body.ticker,codes:body.codes}];let changed=0;for(const row of rows)","const rows=Array.isArray(body.items)?body.items:[{ticker:body.ticker,codes:body.codes}];let changed=0;await commitStoreMutation(base=>{const acknowledgements={...base.anomalyAcknowledgements};for(const row of rows)");
 r("store.anomalyAcknowledgements[t]=[...new Set([...(store.anomalyAcknowledgements[t]||[]),...codes.filter(c=>typeof c==='string'&&c.length<=64)])];changed+=codes.length}await writeStoreSnapshot(store);","acknowledgements[t]=[...new Set([...(acknowledgements[t]||[]),...codes.filter(c=>typeof c==='string'&&c.length<=64)])];changed+=codes.length}return {...base,anomalyAcknowledgements:acknowledgements}});");
 // Cache writes join the same writer lock; reads consult disk rather than stale memory when available.
 r("async function historyCachePut(key,items){","async function historyCachePut(key,items){return sf4WithStoreWriterLock(()=>historyCachePutLocked(key,items))}\nasync function historyCachePutLocked(key,items){");
 r("const now=Date.now(),memory=HISTORY_MEMORY.get(key);if(memory&&","const now=Date.now(),db=await openHistoryDB(),memory=HISTORY_MEMORY.get(key);if(!db&&memory&&");
 r("if(memory)HISTORY_MEMORY.delete(key);\n const db=await openHistoryDB();if(!db)return null;","if(memory)HISTORY_MEMORY.delete(key);\n if(!db)return null;");
 r("async function rangeSnapshotDisk(key,value){","async function rangeSnapshotDisk(key,value){return value===undefined?rangeSnapshotDiskLocked(key,value):sf4WithStoreWriterLock(()=>rangeSnapshotDiskLocked(key,value))}\nasync function rangeSnapshotDiskLocked(key,value){");
 // Export under writer lock with durable state and locked history writers. No stale memory fallback.
 r("const warnings=[];try{await flushAppStore()}catch(e){warnings.push('Сохранение в браузере не подтверждено: экспорт текущего состояния из памяти')}","await __storeMutationChain;return sf4WithStoreWriterLock(async()=>{await __appStoreWriteChain;await sf4RefreshStoreUnderWriterLock();const warnings=[];");
 r("data:store||safeClone(DEFAULT_STORE),auxiliary:aux.values,warnings,notes:","data:safeClone(store),auxiliary:aux.values,warnings,notes:");
 r("return {warnings};\n}\n\n// ---------------- End standalone data layer","return {warnings};});\n}\n\n// ---------------- End standalone data layer");
 // Fail closed on an unexpected new direct write path. Only raw writer definition, central mutation, and 3 server-only mirrors remain.
 assert.equal([...b.matchAll(/\bwriteStoreSnapshot\(/g)].length,5,'Unexpected direct writeStoreSnapshot sites');
 oldHash=sha(body,'base64');newHash=sha(b,'base64');return '<script'+attrs+'>'+b+'</script>';
});
assert.equal(changed,1);
html=once(html,"'sha256-"+oldHash+"'","'sha256-"+newHash+"'");
assert.equal(sha(parent),expected);
writeFileSync(new URL('../dist/MOEX_StockForecast_040_2.html',import.meta.url),html,'utf8');
console.log(JSON.stringify({candidate:'040.2',release:false,parentSha256:expected,sha256:sha(html),bytes:Buffer.byteLength(html),directSnapshotSites:5}));
