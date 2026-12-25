import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import vm from 'node:vm';
const sha=x=>createHash('sha256').update(x).digest('hex');
const manifest=JSON.parse(readFileSync(new URL('../docs/CANDIDATE_040_4_3_MANIFEST.json',import.meta.url),'utf8'));
function load(x){
 const raw=readFileSync(new URL('../dist/'+x.name,import.meta.url));
 assert.equal(sha(raw),x.sha256);
 const h=raw.toString('utf8'),m=h.match(/<script id="sf4-evidence-source">([\s\S]*?)<\/script>/);assert.ok(m);
 const ctx=vm.createContext({});vm.runInContext(m[1],ctx);return {e:ctx.SF4Evidence,h};
}
const a=load(manifest.parent),b=load(manifest.candidate),A=a.e,B=b.e;
const ids=Array.from(B.registry,x=>x.id),p={trainBars:40,horizon:5,step:5,maxOrigins:100};
const rows=(fn,n=160)=>Array.from({length:n},(_,i)=>{const x=fn(i);return {date:new Date(Date.UTC(2024,0,1+i)).toISOString().slice(0,10),open:x,high:x,low:x,close:x,volume:100}});
const geometric=rows(i=>100*Math.exp(.001*i)),varied=rows(i=>100*Math.exp(.0005*i+.06*Math.sin(i/7)+.02*Math.cos(i/3)));
const near=(x,y,eps=1e-9)=>assert.ok(Math.abs(x-y)<=eps*Math.max(1,Math.abs(x),Math.abs(y)),x+' != '+y);
const plain=x=>JSON.parse(JSON.stringify(x));
const withoutDir=x=>JSON.parse(JSON.stringify(x,(k,v)=>k==='directionAccuracy'?undefined:v));
const direction=(x,y)=>Math.abs(x-y)<=1e-12*Math.max(Math.abs(x),Math.abs(y))?0:(x>y?1:-1);
const avg=a=>a.reduce((s,v)=>s+v,0)/a.length;
test('30 model kernels: flat series, positive finite output, scaling, original prediction unchanged',()=>{
 assert.equal(ids.length,30);
 for(const id of ids){
  for(const price of [.01,100,1e6]){const r=rows(()=>price);near(B.predict(id,r,p),price);assert.equal(B.predict(id,r,p),A.predict(id,r,p));}
  const q=B.predict(id,varied,p),z=B.predict(id,varied.map(r=>({...r,open:r.open*7,high:r.high*7,low:r.low*7,close:r.close*7})),p);
  assert.ok(Number.isFinite(q)&&q>0,id);near(z,7*q,1e-8);assert.equal(q,A.predict(id,varied,p));
 }
});
test('geometric series analytical drift, OLS trend, median drift, naive',()=>{
 const x=100*Math.exp(.001*(159+5));
 for(const id of ['drift','logtrend','medianDrift','weightedDrift','holt','theilSen'])near(B.predict(id,geometric,p),x);
 near(B.predict('naive',geometric,p),geometric.at(-1).close);
});
test('flat benchmark: reproduced old defect and corrected all 30 directions at multiple prices',()=>{
 const r=rows(()=>100),old=A.benchmark(r,p);
 assert.equal(old.metrics.filter(x=>x.directionAccuracy===0).length,29);
 for(const price of [.01,100,1e6]){
  const x=rows(()=>price),old=A.benchmark(x,p),next=B.benchmark(x,p);
  for(const m of next.metrics){assert.equal(m.directionAccuracy,100,m.id);near(m.mae,0,1e-7*price);}
  assert.deepEqual(withoutDir(next),withoutDir(old));
 }
});
test('flat holdout and ensemble direction; other outputs identical',()=>{
 const r=rows(()=>100),models=['drift','logtrend','holt'],opts={fraction:.65,minOrigins:5};
 const ha=A.holdout(r,p,models,opts),hb=B.holdout(r,p,models,opts);
 assert.equal(hb.metrics.directionAccuracy,100);assert.deepEqual(withoutDir(hb),withoutDir(ha));
 const ep={trainBars:40,step:5,ids:models},ea=A.ensemble(r,ep,5),eb=B.ensemble(r,ep,5);
 assert.equal(ea.metrics.directionAccuracy,0);assert.equal(eb.metrics.directionAccuracy,100);
 assert.deepEqual(withoutDir(eb),withoutDir(ea));
});
test('real small up/down movements remain distinguishable; no trading threshold introduced',()=>{
 for(const sign of [-1,1]){
  const r=rows(i=>100*(1+sign*1e-9*i)),s=B.benchmark(r,p,['naive','drift']);
  assert.equal(s.metrics[0].directionAccuracy,0);assert.equal(s.metrics[1].directionAccuracy,100);
 }
});
test('independently recompute MAE, RMSE, MAPE and directions; all non-direction outputs unchanged',()=>{
 const old=A.benchmark(varied,p),r=B.benchmark(varied,p);
 assert.deepEqual(withoutDir(old),withoutDir(r));
 for(const m of r.metrics){
  const errs=r.records.map(v=>v.predictions[m.id]-v.actual);
  near(m.mae,avg(errs.map(Math.abs)));near(m.rmse,Math.sqrt(avg(errs.map(v=>v*v))));
  near(m.mape,100*avg(r.records.map(v=>Math.abs(v.predictions[m.id]-v.actual)/v.actual)));
  near(m.directionAccuracy,100*avg(r.records.map(v=>+(direction(v.predictions[m.id],v.base)===direction(v.actual,v.base)))));
 }
});
test('benchmark and ensemble causal predictions, matured weights, holdout cutoff',()=>{
 const opts={trainBars:40,step:5,ids:['naive','drift','logtrend'],minFolds:3},t=95;
 const changed=varied.map((r,i)=>i<=t?r:{...r,open:r.open*3,close:r.close*3,high:r.high*3,low:r.low*3});
 const x=B.ensemble(varied,opts,5),y=B.ensemble(changed,opts,5);
 for(const r of x.records){
  const known=x.records.filter(k=>k.targetIndex<=r.originIndex);
  assert.equal(r.weightTrainingCount,known.length);
  const sum=Object.values(r.weights).reduce((a,b)=>a+b,0);near(sum,1);assert.ok(Object.values(r.weights).every(v=>v>=0));
  if(r.originIndex<=t){const s=y.records.find(k=>k.originIndex===r.originIndex);assert.deepEqual(plain(s.predictions),plain(r.predictions));assert.deepEqual(plain(s.weights),plain(r.weights));}
 }
 const h=B.holdout(varied,p,ids,{fraction:.65,minOrigins:5});
 assert.ok(h.selectionLastTarget<h.cutoff);assert.ok(h.holdoutFirstOrigin>=h.cutoff);
});
test('invalid inputs still fail closed; candidate changes only evidence script, title and CSP',()=>{
 const invalid=varied.map((r,i)=>i===2?{...r,close:-1}:r);
 assert.throws(()=>B.predict('drift',invalid,p),/Invalid OHLCV/);
 assert.throws(()=>B.benchmark(varied,{...p,horizon:0}),/Invalid benchmark settings/);
 assert.throws(()=>B.predict('drift',varied.slice(0,10),p),/Insufficient history/);
 const rx=/<script\b[^>]*>([\s\S]*?)<\/script\s*>/gi;
 const aa=[...a.h.matchAll(rx)],bb=[...b.h.matchAll(rx)];
 assert.equal(aa.length,bb.length);
 const diffs=aa.map((m,i)=>m[0]===bb[i][0]?null:m[0].slice(0,40)).filter(Boolean);
 assert.deepEqual(diffs,['<script id="sf4-evidence-source">/* Stag']);
});
