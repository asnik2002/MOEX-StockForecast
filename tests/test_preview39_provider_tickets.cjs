const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync(require('node:path').join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html'),'utf8');
function fixture(){
 const tickets=new Map();let sequence=0,chain=Promise.resolve(),writes=0;
 const ctx=vm.createContext({
  sf4WithStoreWriterLock:op=>{const next=chain.then(op);chain=next.catch(()=>{});return next},
  sf4CacheTickets:async(key,reset=false,create=false)=>{
   if(reset){tickets.clear();return}
   if(create){const t='ticket-'+(++sequence);tickets.set(key,t);return t}
   return tickets.get(key)??null;
  }
 });
 const start=html.indexOf('function sf4ReserveCache('),end=html.indexOf('function sf4WriteAux(',start);
 assert.ok(start>=0&&end>start);
 vm.runInContext(html.slice(start,end),ctx);
 return {reserve:ctx.sf4ReserveCache,commit:ctx.sf4CommitCache,reset:()=>tickets.clear(),write:()=>++writes,count:()=>writes};
}
test('current provider ticket permits write',async()=>{const f=fixture(),t=await f.reserve('A');assert.equal(await f.commit('A',t,f.write),1)});
test('delayed response cannot overwrite newer request',async()=>{const f=fixture(),a=await f.reserve('A'),b=await f.reserve('A');await f.commit('A',b,f.write);await assert.rejects(f.commit('A',a,f.write),{code:'STALE_PROVIDER',name:'AbortError'});assert.equal(f.count(),1)});
test('independent series do not invalidate one another',async()=>{const f=fixture(),a=await f.reserve('A'),b=await f.reserve('B');await f.commit('A',a,f.write);await f.commit('B',b,f.write);assert.equal(f.count(),2)});
test('restore invalidation rejects outstanding response',async()=>{const f=fixture(),a=await f.reserve('A');f.reset();await assert.rejects(f.commit('A',a,f.write),{code:'STALE_PROVIDER'});assert.equal(f.count(),0)});
test('failed write does not poison subsequent lock queue',async()=>{const f=fixture(),a=await f.reserve('A');await assert.rejects(f.commit('A',a,()=>{throw Error('write failure')}),/write failure/);const b=await f.reserve('A');await f.commit('A',b,f.write);assert.equal(f.count(),1)});
