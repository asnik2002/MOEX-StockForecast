const fs=require('fs'),vm=require('vm'),assert=require('assert');
const s=fs.readFileSync('dist/MOEX_StockForecast_040_4_78.html','utf8');
const fn=s.slice(s.indexOf('async function historyCacheGet('),s.indexOf('const HISTORY_CACHE_MAX_RECORDS'));
let reads=0;const memory=new Map([['a',{savedAt:Date.now(),items:[{close:5}],quality:'q'}]]);
const c={HISTORY_MEMORY:memory,historyCacheChannel:{},historyCacheGeneration:0,openHistoryDB:async()=>{reads++;return null},SF46Archive:{withHistoryQuality:(x,q)=>Object.assign(x,{quality:q})}};vm.createContext(c);vm.runInContext(fn,c);
(async()=>{const a=await c.historyCacheGet('a',10000);assert.equal(reads,0);assert.equal(a.quality,'q');a[0].close=99;assert.equal(memory.get('a').items[0].close,5);assert.equal(await c.historyCacheGet('missing',10000),null);assert.equal(reads,1);memory.set('old',{savedAt:0,items:[{close:1}]});assert.equal(await c.historyCacheGet('old',10000),null);assert(!memory.has('old'));console.log('PASS 7 L1 assertions')})().catch(e=>{console.error(e);process.exitCode=1});
