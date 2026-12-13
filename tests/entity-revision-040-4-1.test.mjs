// Execute the actual embedded revision functions in Node. This is not a browser test.
import test from 'node:test';import assert from 'node:assert/strict';import vm from 'node:vm';import {readFileSync} from 'node:fs';import {webcrypto} from 'node:crypto';
function load(candidate){
 const html=readFileSync(new URL('../dist/MOEX_StockForecast_'+candidate+'.html',import.meta.url),'utf8');
 const script=[...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi)].find(x=>x[2].includes('function sf4StampEntities('))[2];
 function extract(a,b){const start=script.indexOf(a),end=script.indexOf(b,start);assert.ok(start>=0&&end>start,a);return script.slice(start,end)}
 const c=vm.createContext({crypto:webcrypto});
 vm.runInContext(extract('function safeClone(x)','function stashCorruptStore')+extract(' function sf4SnapshotKey(value)','const SF4_STORE_WRITER_LOCK')+extract('const __sf4Conflicts=[];','function sf4ConflictPanel')+extract('function alertStableId(','function alertRunId'),c);
 return code=>vm.runInContext(code,c,{timeout:10000});
}
const legacy=load('040_4'),fixed=load('040_4_1');
const pre=`const initial={watchlists:{QA:['SBER']}};const seen=sf4EntityView(initial,'watchlist','QA');const deleted=sf4StampEntities(initial,{watchlists:{}});const recreated=sf4StampEntities(deleted,{watchlists:{QA:['SBER']}});`;
const absent=`const empty={watchlists:{}};const seen=sf4EntityView(empty,'watchlist','QA');const created=sf4StampEntities(empty,{watchlists:{QA:['SBER']}});const removed=sf4StampEntities(created,{watchlists:{}});`;
test('040.4 reproduces legacy delete/recreate ABA',()=>assert.equal(legacy(`(()=>{${pre}sf4AssertEntity(recreated,seen,'watchlist','QA');return true})()`),true));
test('040.4 reproduces absent/create/delete ABA',()=>assert.equal(legacy(`(()=>{${absent}sf4AssertEntity(removed,seen,'watchlist','QA');return true})()`),true));
test('040.4.1 rejects unversioned legacy observation',()=>assert.throws(()=>fixed(`(()=>{${pre}sf4AssertEntity(recreated,seen,'watchlist','QA')})()`),{code:'STALE_STORE'}));
test('migrated entity delete/recreate cannot reuse observed token',()=>{
 assert.throws(()=>fixed(`(()=>{const a=sf4StampEntities({},{watchlists:{QA:['SBER']}},true),seen=sf4EntityView(a,'watchlist','QA'),b=sf4StampEntities(a,{watchlists:{}}),c=sf4StampEntities(b,{watchlists:{QA:['SBER']}});sf4AssertEntity(c,seen,'watchlist','QA')})()`),{code:'STALE_STORE'});
});
test('migrated absence/create/delete leaves a tombstone',()=>{
 assert.throws(()=>fixed(`(()=>{const a=sf4StampEntities({},{watchlists:{}},true),seen=sf4EntityView(a,'watchlist','QA'),b=sf4StampEntities(a,{watchlists:{QA:['SBER']}}),c=sf4StampEntities(b,{watchlists:{}});sf4AssertEntity(c,seen,'watchlist','QA')})()`),{code:'STALE_STORE'});
});
test('unrelated mutation preserves token and fresh absence can be created',()=>assert.equal(fixed(`(()=>{const a=sf4StampEntities({},{watchlists:{QA:['SBER']}},true),seen=sf4EntityView(a,'watchlist','QA'),abs=sf4EntityView(a,'watchlist','NEW'),b=sf4StampEntities(a,{watchlists:{QA:['SBER']},settings:{theme:'ocean'}});sf4AssertEntity(b,seen,'watchlist','QA');sf4AssertEntity(b,abs,'watchlist','NEW');return sf4RevisionStateValid(b)})()`),true));
test('restore rotates epoch even with byte-identical entity content',()=>assert.throws(()=>fixed(`(()=>{const a=sf4StampEntities({},{watchlists:{QA:['SBER']}},true),seen=sf4EntityView(a,'watchlist','QA'),b=sf4StampEntities({},safeClone(a),true);sf4AssertEntity(b,seen,'watchlist','QA')})()`),{code:'STALE_STORE'}));
test('malformed and duplicate revision metadata forces safe migration',()=>assert.equal(fixed(`(()=>{const a=sf4StampEntities({},{watchlists:{QA:['SBER']}},true);a.__sf4EntityRevisions.push({...a.__sf4EntityRevisions[0]});if(sf4RevisionStateValid(a))return false;const b=sf4StampEntities(a,safeClone(a));return sf4RevisionStateValid(b)&&b.__sf4EntityEpoch!==a.__sf4EntityEpoch})()`),true));
test('bounded tombstones compact by rotating epoch, never silently reusing tokens',()=>assert.equal(fixed(`(()=>{const a=sf4StampEntities({},{watchlists:{QA:['SBER']}},true),seen=sf4EntityView(a,'watchlist','QA');for(let i=1;i<20000;i++)a.__sf4EntityRevisions.push({key:JSON.stringify(['watchlist','dead'+i]),revision:2,token:crypto.randomUUID(),deleted:true});if(!sf4RevisionStateValid(a))return false;const b=sf4StampEntities(a,{watchlists:{QA:['SBER'],NEW:[]}});try{sf4AssertEntity(b,seen,'watchlist','QA');return false}catch(e){return e.code==='STALE_STORE'&&sf4RevisionStateValid(b)&&b.__sf4EntityRevisions.length===2&&b.__sf4EntityEpoch!==a.__sf4EntityEpoch}})()`),true));
test('500 sequential delete/recreate cycles retain monotonic revisions and reject stale observations',()=>assert.equal(fixed(`(()=>{let a=sf4StampEntities({},{watchlists:{QA:['SBER']}},true);const initial=sf4EntityView(a,'watchlist','QA');for(let i=0;i<500;i++){a=sf4StampEntities(a,{watchlists:{}});a=sf4StampEntities(a,{watchlists:{QA:['SBER']}})}const current=sf4EntityView(a,'watchlist','QA');try{sf4AssertEntity(a,initial,'watchlist','QA');return false}catch(e){return e.code==='STALE_STORE'&&current.revision===1001&&sf4RevisionStateValid(a)&&a.__sf4EntityRevisions.length===1}})()`),true));
