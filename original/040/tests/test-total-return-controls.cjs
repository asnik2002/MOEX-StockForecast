const a=require('node:assert/strict'),D=require('../src/dividend-engine.js');
const rows=Array.from({length:60},(_,i)=>({date:new Date(Date.UTC(2025,0,i+1)).toISOString().slice(0,10),close:100+i}));
const asOf=rows.at(-1).date;
const run=settings=>D.forecastTotalReturn(rows,[],{asOf,settings});
let r=run({horizon:3,trainBars:30,step:2,maxOrigins:4});
a.equal(r.horizon,3);a.equal(r.settings.trainBars,30);a.equal(r.evaluation.records.length,4);a.equal(r.settings.step,2);a.equal(run({horizon:20,trainBars:50}).evaluation,null);
for(const settings of [{horizon:0},{horizon:251},{trainBars:19},{step:0},{maxOrigins:501},{horizon:1.5}])a.throws(()=>run(settings));
console.log('11 assertions passed');
