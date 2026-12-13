// Reproducible standalone 040.1 candidate; original 040 is immutable.
import { readFileSync,writeFileSync,mkdirSync } from 'node:fs';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
const sha=(s,encoding='hex')=>createHash('sha256').update(s).digest(encoding);
const src=readFileSync(new URL('../app/MOEX_StockForecast_040.html',import.meta.url));
const parent='f19e328b899d3c0d73e3ab81c6aff18ccc65a1c2256d01f7c1e0c5ba08927bda';
assert.equal(sha(src),parent);
let html=src.toString('utf8');
const once=(s,a,b)=>{assert.equal(s.split(a).length,2,'Anchor must be unique: '+a.slice(0,100));return s.replace(a,()=>b)};
const before=html;
html=once(html,'<title>MOEX StockForecast 4.0 Professional · MASTER 040 · Lot Entitlement Ledger, Broker Reconciliation and Revision Audit</title>','<title>MOEX StockForecast 4.0 Professional · Candidate 040.1 · NON-RELEASE</title>');
const scripts=/<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi;
let changed=0, hashes=[];
html=html.replace(scripts,(whole,attrs,body)=>{
 if(!body.includes('function flushAppStore()')||!body.includes('function commitBackupCandidate('))return whole;
 changed++;
 let b=body;
 const cut=(a,z,newText)=>{const start=b.indexOf(a),end=b.indexOf(z,start+a.length);assert.ok(start>=0&&end>start);assert.equal(b.indexOf(a,start+1),-1,'Ambiguous start');b=b.slice(0,start)+newText+b.slice(end)};
 // Startup writes (migration / pending recovery / initialization) share the writer lock.
 b=once(b,'async function loadPersistentStore(){','function loadPersistentStore(){return sf4WithStoreWriterLock(loadPersistentStoreUnderWriterLock)}\nasync function loadPersistentStoreUnderWriterLock(){');
 // A lifecycle flush is a barrier and authoritative read, never an unconditional stale write.
 // Pending local recovery takes precedence over the older DB snapshot.
 cut('function flushAppStore(){','\n\n/* Strict candle normalization:',`function flushAppStore(){
 const operation=()=>sf4WithStoreWriterLock(async()=>{
  await __appStoreWriteChain;
  if(!store)return{ok:true,mode:__appStoreStorageMode};
  if(__SERVER_MODE)return{ok:true,mode:__appStoreStorageMode};
  const pending=readPendingLocalStore();
  const latest=pending||await idbReadAppStore();
  if(!latest)throw Error('Persistent state could not be read; flush did not write');
  const candidate=normalizeLoadedStore(latest),issues=validateLocalStore(candidate);
  if(issues.length)throw Error('Persisted state failed validation: '+issues.slice(0,5).join('; '));
  store=candidate;
  setAppStoreStatus(pending?'LocalStorage fallback':'IndexedDB','Latest durable state read; no lifecycle overwrite',false);
  return{ok:true,mode:__appStoreStorageMode};
 });
 const task=__storeMutationChain.then(operation,operation);
 __storeMutationChain=task.then(()=>undefined,()=>undefined);return task;
}`);
 b=once(b,'let __pendingBackupHistory=null;\nlet __pendingBackupAux={};','const __preparedBackupMetadata=new WeakMap();');
 b=once(b,' __pendingBackupHistory=null;__pendingBackupAux={};\n if(!parsed',' if(!parsed');
 b=once(b,'__pendingBackupHistory=history;__pendingBackupAux=aux;return candidate;','__preparedBackupMetadata.set(candidate,{historyRows:history,aux});return candidate;');
 b=once(b,' const historyRows=__pendingBackupHistory,aux=__pendingBackupAux;__pendingBackupHistory=null;__pendingBackupAux={};\n const operation=async()=>{',' const metadata=__preparedBackupMetadata.get(candidate);\n if(!metadata&&!(__SERVER_MODE&&serverAlreadyCommitted))return Promise.reject(Error("Backup candidate not prepared or already consumed"));\n __preparedBackupMetadata.delete(candidate);\n const {historyRows=null,aux={}}=metadata||{};\n candidate=safeClone(candidate);\n const operation=()=>sf4WithStoreWriterLock(async()=>{');
 b=once(b,' };const task=__storeMutationChain.then(operation,operation);__storeMutationChain=task.then(()=>undefined,()=>undefined);return task\n}\n// Bounded LRU',' });const task=__storeMutationChain.then(operation,operation);__storeMutationChain=task.then(()=>undefined,()=>undefined);return task\n}\n// Bounded LRU');
 // Avoid stale-tab overwrites in these high-frequency direct settings writers.
 for(const [key,value] of [['language','value'],['theme','theme']]){
  const a='const candidate={...store,settings:{...store.settings,'+(key===value?key:key+':'+value)+'}};await writeStoreSnapshot(candidate);store=candidate;';
  const replacement='if(__SERVER_MODE){'+a+'}else await commitStoreMutation(base=>({...base,settings:{...base.settings,'+key+':'+value+'}}));';
  b=once(b,a,replacement);
 }
 // Preserve pending recovery as the authoritative state for subsequent locked edits.
 b=once(b,'let latest=null;try{latest=await idbReadAppStore()}catch(_){}if(!latest){try{latest=readPendingLocalStore()}catch(_){}}','let latest=readPendingLocalStore();if(!latest){try{latest=await idbReadAppStore()}catch(_){}}');
 hashes.push([sha(body,'base64'),sha(b,'base64')]);
 return '<script'+attrs+'>'+b+'</script>';
});
assert.equal(changed,1);
for(const [a,b] of hashes)html=once(html,"'sha256-"+a+"'","'sha256-"+b+"'");
assert.equal([...html.matchAll(scripts)].length,[...before.matchAll(scripts)].length);
assert.equal(sha(src),parent);
const out=new URL('../dist/MOEX_StockForecast_040_1.html',import.meta.url);
mkdirSync(new URL('../dist/',import.meta.url),{recursive:true});
writeFileSync(out,html,'utf8');
console.log(JSON.stringify({candidate:'040.1',release:false,parentSha256:parent,sha256:sha(html),bytes:Buffer.byteLength(html),changedScripts:changed}));
