const a=require('node:assert/strict'),D=require('../src/dividend-engine.js');
const rows=Array.from({length:160},(_,i)=>({date:new Date(Date.UTC(2025,0,i+1)).toISOString().slice(0,10),close:100+i*.1}));
const asOf=rows[149].date, settings={trainBars:120,horizon:5,maxOrigins:3};
const opts={asOf,settings};const r=D.forecastTotalReturn(rows,[],opts);
a.equal(r.models.length,30);a.equal(r.lastDate,asOf);a.equal(r.provenance.verified,false);a.equal(r.evaluation.records.length,3);
a.deepEqual(r,D.forecastTotalReturn(rows.slice(0,150),[],opts));
a.deepEqual(r,D.forecastTotalReturn(rows,[{exDate:rows[155].date,knownDate:asOf,amount:10,currency:'RUB',source:'fixture'}],opts));
a.throws(()=>D.forecastTotalReturn(rows,[],{...opts,ids:['bad']}));
a.throws(()=>D.forecastTotalReturn(rows.slice(0,10),[],opts));
a.ok(r.models.every(m=>Number.isFinite(m.index)&&m.index>0));
console.log('forecast total return: 9 assertions passed');
// Look-ahead regression: an event announced after the forecast origin must
// not alter that origin's training index, but must be reflected in realized
// target return once the event becomes effective and known.
const wfSettings={trainBars:120,horizon:5,step:5,maxOrigins:6};
const baseline=D.forecastTotalReturn(rows,[],{asOf,settings:wfSettings});
const announcedLater=[{exDate:rows[140].date,knownDate:rows[140].date,amount:10,currency:'RUB',source:'synthetic-fixture'}];
const withLaterEvent=D.forecastTotalReturn(rows,announcedLater,{asOf,settings:wfSettings});
const originRecord=withLaterEvent.evaluation.records.find(x=>x.asOf===rows[139].date);
const baselineRecord=baseline.evaluation.records.find(x=>x.asOf===rows[139].date);
a.ok(originRecord,'origin record exists');
a.equal(originRecord.knownDividendEventsAtOrigin,0,'future ex-date is not present in origin features');
a.deepEqual(originRecord.predictions,baselineRecord.predictions,'later-announced event cannot alter origin predictions');
a.ok(originRecord.actual>baselineRecord.actual,'realized target includes the later effective dividend');
a.equal(originRecord.target,rows[144].date,'target date is aligned');
const outsideWindow=[{exDate:rows[155].date,knownDate:rows[154].date,amount:10,currency:'RUB',source:'synthetic-fixture'}];
const withoutFutureEvent=D.forecastTotalReturn(rows,outsideWindow,{asOf,settings:wfSettings});
a.deepEqual(withoutFutureEvent,baseline,'event after as-of is excluded');
console.log('look-ahead controls: 6 assertions passed');
