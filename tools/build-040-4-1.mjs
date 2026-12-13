// 040.4.1 correction; preserve the previously verified 040.4 bytes.
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
const sha=(x,enc='hex')=>createHash('sha256').update(x).digest(enc);
execFileSync(process.execPath,[fileURLToPath(new URL('./build-040-4.mjs',import.meta.url))],{stdio:'inherit'});
const parent=readFileSync(new URL('../dist/MOEX_StockForecast_040_4.html',import.meta.url),'utf8');
const expected='9ca45dd7be0317bf989b4d496f6d27d256064520be989436b39d1797a035e26a';
assert.equal(sha(parent),expected);
const once=(s,a,b)=>{assert.equal(s.split(a).length,2,'Anchor: '+a.slice(0,160));return s.replace(a,()=>b)};
let html=once(parent,'<title>MOEX StockForecast 4.0 Professional · Candidate 040.4 · NON-RELEASE</title>','<title>MOEX StockForecast 4.0 Professional · Candidate 040.4.1 · NON-RELEASE</title>');
let hashes=[];
html=html.replace(/<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi,(whole,attrs,body)=>{
 if(!body.includes('function sf4StampEntities(')||!body.includes('function sf4AssertEntity('))return whole;
 let b=body;const r=(a,z)=>{b=once(b,a,z)};
 const start=b.indexOf('function sf4EntityView('),end=b.indexOf('function sf4ConflictValue(',start);
 assert.ok(start>=0&&end>start);
 b=b.slice(0,start)+`const SF4_REVISION_LIMIT=20000;
const SF4_REVISION_SCHEMA=2;
function sf4ValidRevisionId(value){return typeof value==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value)}
function sf4RevisionStateValid(s,active=sf4Entities(s)){
 if(s.__sf4EntitySchema!==SF4_REVISION_SCHEMA||!sf4ValidRevisionId(s.__sf4EntityEpoch)||!Array.isArray(s.__sf4EntityRevisions)||s.__sf4EntityRevisions.length>SF4_REVISION_LIMIT)return false;
 const keys=new Set();
 for(const x of s.__sf4EntityRevisions){
  if(!x||typeof x.key!=='string'||x.key.length>512||keys.has(x.key)||!Number.isSafeInteger(x.revision)||x.revision<1||!sf4ValidRevisionId(x.token)||typeof x.deleted!=='boolean'||x.deleted===active.has(x.key))return false;
  keys.add(x.key);
 }
 return [...active.keys()].every(k=>keys.has(k));
}
function sf4EntityView(s,kind,id){
 const key=JSON.stringify([kind,String(id)]),value=sf4Entities(s).get(key)??null;
 const epoch=s.__sf4EntitySchema===SF4_REVISION_SCHEMA&&sf4ValidRevisionId(s.__sf4EntityEpoch)?s.__sf4EntityEpoch:null;
 const rev=epoch&&(Array.isArray(s.__sf4EntityRevisions)?s.__sf4EntityRevisions:[]).find(x=>x&&x.key===key);
 return {key,value:safeClone(value),revision:rev?.revision||0,token:rev?.token||null,epoch};
}
function sf4StampEntities(base,candidate,reset=false){
 const old=sf4Entities(base),next=sf4Entities(candidate);
 if(next.size>SF4_REVISION_LIMIT||[...next.keys()].some(k=>k.length>512))throw Error('Entity revision capacity exceeded');
 const valid=sf4RevisionStateValid(base,old),prior=new Map(valid?base.__sf4EntityRevisions.map(x=>[x.key,x]):[]);
 const keys=new Set([...prior.keys(),...next.keys()]);
 // Compaction rotates the entire epoch, so no pre-compaction observer can write.
 const rotate=reset||!valid||keys.size>SF4_REVISION_LIMIT||[...prior.values()].some(x=>x.revision===Number.MAX_SAFE_INTEGER);
 candidate.__sf4EntitySchema=SF4_REVISION_SCHEMA;
 candidate.__sf4EntityEpoch=rotate?crypto.randomUUID():base.__sf4EntityEpoch;
 if(rotate){candidate.__sf4EntityRevisions=[...next.keys()].map(key=>({key,revision:1,token:crypto.randomUUID(),deleted:false}));return candidate}
 candidate.__sf4EntityRevisions=[...keys].map(key=>{
  const prev=prior.get(key),deleted=!next.has(key);
  if(prev&&prev.deleted===deleted&&(deleted||sf4SnapshotKey(old.get(key))===sf4SnapshotKey(next.get(key))))return {...prev};
  return {key,revision:(prev?.revision||0)+1,token:crypto.randomUUID(),deleted};
 });
 return candidate;
}
`+b.slice(end);
 r("// Existing pre-040.4 entities may acquire their first revision on an unrelated write.\n const sameValue=sf4SnapshotKey(actual.value)===sf4SnapshotKey(observed.value);\n if(actual.epoch===observed.epoch&&sameValue&&(actual.token===observed.token||observed.token===null&&actual.revision===1&&observed.value!==null))return;","// Missing or changed epoch requires refresh; tombstones distinguish absence from deletion.\n const sameValue=sf4SnapshotKey(actual.value)===sf4SnapshotKey(observed.value);\n if(actual.epoch!==null&&actual.epoch===observed.epoch&&sameValue&&actual.token===observed.token&&actual.revision===observed.revision)return;");
 r("return sf4WithStoreWriterLock(async()=>sf4Observe(await loadPersistentStoreUnderWriterLock()))}","return sf4WithStoreWriterLock(async()=>{let candidate=await loadPersistentStoreUnderWriterLock();if(!__SERVER_MODE&&!sf4RevisionStateValid(candidate)){candidate=sf4StampEntities({},safeClone(candidate),true);const issues=validateLocalStore(candidate);if(issues.length)throw Error(issues.slice(0,5).join('; '));await writeStoreSnapshot(candidate);store=candidate}return sf4Observe(candidate)})}");
 // Capture Academy data and CAS expectation in the same read, including denied-storage handling.
 r("try{const saved=JSON.parse(localStorage.getItem(academyStorageKey)||'null');","let academyObservedRaw=null;try{academyObservedRaw=localStorage.getItem(academyStorageKey);const saved=JSON.parse(academyObservedRaw||'null');");
 r("let academyObservedRaw=localStorage.getItem(academyStorageKey);async function academySave()","async function academySave()");
 r("async function academyRender(k='home',id=''){const content=$('#theoryContent');","let academyRenderGeneration=0;async function academyRender(k='home',id=''){const generation=++academyRenderGeneration,content=$('#theoryContent');");
 r("if(content.isConnected)content.innerHTML=html;","if(content.isConnected&&generation===academyRenderGeneration)content.innerHTML=html;");
 hashes.push([sha(body,'base64'),sha(b,'base64')]);return '<script'+attrs+'>'+b+'</script>';
});
assert.equal(hashes.length,1);
for(const [a,b] of hashes)html=once(html,"'sha256-"+a+"'","'sha256-"+b+"'");
writeFileSync(new URL('../dist/MOEX_StockForecast_040_4_1.html',import.meta.url),html,'utf8');
console.log(JSON.stringify({candidate:'040.4.1',release:false,parentSha256:expected,sha256:sha(html),bytes:Buffer.byteLength(html),changedScripts:hashes.length}));
