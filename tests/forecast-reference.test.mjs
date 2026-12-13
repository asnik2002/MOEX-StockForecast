// Independent deterministic forecasting reference fixtures. Embedded production code, not reconstructed QA.
import test from 'node:test';import assert from 'node:assert/strict';import vm from 'node:vm';import {readFileSync} from 'node:fs';
const html=readFileSync(new URL('../app/MOEX_StockForecast_040.html',import.meta.url),'utf8');
const c=vm.createContext({});
for(const id of ['sf4-engine-source','sf4-formula-source','sf4-evidence-source']){
 const m=html.match(new RegExp('<script id="'+id+'">([\\s\\S]*?)</script>'));assert.ok(m,id);vm.runInContext(m[1],c,{filename:id,timeout:5000});
}
const E=c.SF4Evidence,I=c.SF4IndicatorEngine;
const near=(a,b,t=1e-8)=>assert.ok(Number.isFinite(a)&&Math.abs(a-b)<=t*Math.max(1,Math.abs(b)),a+' != '+b);
const rows=(n,fn)=>Array.from({length:n},(_,i)=>{const close=fn(i);return {date:new Date(Date.UTC(2024,0,i+1)).toISOString().slice(0,10),open:close,high:close+1,low:close-1,close,volume:100+i}});
const o={trainBars:40,horizon:5,step:5,maxOrigins:100};
test('naive, logtrend and drift reproduce independently known exponential trend',()=>{
 const r=rows(80,i=>100*1.01**i);near(E.predict('naive',r,o),r.at(-1).close);
 for(const id of ['drift','weightedDrift','medianDrift','logtrend','ar1return'])near(E.predict(id,r,o),100*1.01**84);
});
test('constant series models stay at the constant',()=>{const r=rows(80,()=>100);for(const id of ['naive','drift','logtrend','meanrev','ses','holt','damped','holtLevel'])near(E.predict(id,r,o),100)});
test('mean log price is geometric mean and SES at alpha=1 equals last',()=>{const r=rows(40,i=>100+i);near(E.predict('meanLogPrice',r,o),Math.exp(r.reduce((s,x)=>s+Math.log(x.close),0)/40));near(E.predict('ses',r,{...o,alpha:1}),139)});
test('rolling benchmark records use only matured targets and exact naive errors',()=>{
 const r=rows(120,i=>100+i),b=E.benchmark(r,o,['naive']);
 assert.equal(b.records.length,16);for(const x of b.records){near(x.predictions.naive,x.base);near(x.actual-x.base,5);assert.ok(x.target>x.asOf)}
 near(b.metrics[0].mae,5);near(b.metrics[0].rmse,5);near(b.metrics[0].relativeMAE,1);
});
test('changing future tail cannot affect earlier predictions',()=>{
 const r=rows(150,i=>100*1.005**i),alt=r.map((x,i)=>i<100?x:{...x,close:x.close*2,open:x.open*2,high:x.high*2,low:x.low*2});
 const a=E.benchmark(r,o,['drift','naive']),b=E.benchmark(alt,o,['drift','naive']);
 for(let i=0;i<a.records.length;i++){if(a.records[i].asOf>=r[100].date)break;near(a.records[i].predictions.drift,b.records[i].predictions.drift)}
});
test('holdout selection ends before cutoff and is invariant to future tail',()=>{
 const r=rows(200,i=>100*1.005**i),a=E.holdout(r,o,['naive','drift'],{fraction:.7});
 const alt=r.map((x,i)=>i<140?x:{...x,open:x.open*2,high:x.high*2,low:x.low*2,close:x.close*2});
 const b=E.holdout(alt,o,['naive','drift'],{fraction:.7});
 assert.equal(a.chosen,'drift');assert.equal(b.chosen,a.chosen);assert.ok(a.selectionLastTarget<a.cutoff);assert.ok(a.holdoutFirstOrigin>=a.cutoff);near(a.metrics.mae,0);
});
test('invalid training length and horizon fail closed',()=>{assert.throws(()=>E.predict('naive',rows(19,i=>100+i),o));assert.throws(()=>E.predict('naive',rows(80,i=>100+i),{...o,horizon:0}));assert.throws(()=>E.benchmark(rows(40,i=>100+i),o,['naive']))});
test('SMA and WMA scaling invariance on nonuniform series',()=>{
 const r=rows(12,i=>100+(i%3)*7+i),s=r.map(x=>({...x,open:x.open*3,high:x.high*3,low:x.low*3,close:x.close*3}));
 for(const id of ['SMA','WMA']){const a=I.calculate(id,r,{period:4}).series.value,b=I.calculate(id,s,{period:4}).series.value;for(let i=0;i<a.length;i++){if(a[i]===null)assert.equal(b[i],null);else near(b[i],3*a[i])}}
});
