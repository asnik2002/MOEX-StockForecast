const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../src/multicurrency-engine.js');
const history=[
 {currency:'USD',rateDate:'2026-01-01',basePerUnit:90,knownAt:'2026-01-01T10:00:00Z',source:'FX feed A'},
 {currency:'USD',rateDate:'2026-01-01',basePerUnit:89,knownAt:'2026-01-02T09:00:00Z',source:'FX feed A correction'},
 {currency:'USD',rateDate:'2026-01-02',basePerUnit:91,knownAt:'2026-01-03T09:00:00Z',source:'FX feed A'},
 {currency:'EUR',rateDate:'2026-01-01',basePerUnit:100,knownAt:'2026-01-01T11:00:00Z',source:'FX feed B'},
 {currency:'EUR',rateDate:'2026-01-02',basePerUnit:101,knownAt:'2026-01-02T12:00:00Z',source:'FX feed B'}
];
test('DIV-05.11 point-in-time FX ignores observations not yet known on valuation date',()=>{
 const r=M.buildHistoricalFxMarks(history,['2026-01-01','2026-01-02','2026-01-03'],['USD','EUR'],'RUB',{cutoffs:['2026-01-01T23:59:59Z','2026-01-02T23:59:59Z','2026-01-03T23:59:59Z']});
 assert.deepEqual(r.marks.map(x=>x.fx.USD),[90,89,91]);assert.deepEqual(r.marks.map(x=>x.fx.EUR),[100,101,101]);
 assert.equal(r.audit[1].rates.find(x=>x.currency==='USD').knownAt,'2026-01-02T09:00:00Z');
 assert.equal(r.audit[2].rates.find(x=>x.currency==='USD').rateDate,'2026-01-02');
 assert.match(r.provenance,/not independently authenticated/);
});
test('DIV-05.11 rejects stale, future-only, duplicate and malformed FX observations',()=>{
 assert.throws(()=>M.buildHistoricalFxMarks(history,['2026-01-20'],['USD','EUR'],'RUB',{maxAgeDays:3}),/Stale/);
 assert.throws(()=>M.buildHistoricalFxMarks([],['2026-01-01'],['USD'],'RUB'),/No point-in-time/);
 assert.throws(()=>M.buildHistoricalFxMarks([...history,{...history[0]}],['2026-01-01'],['USD','EUR'],'RUB'),/Duplicate/);
 assert.throws(()=>M.buildHistoricalFxMarks([{...history[0],knownAt:'2026-01-02'}],['2026-01-01'],['USD'],'RUB'),/Invalid historical FX row/);
 assert.throws(()=>M.buildHistoricalFxMarks(history,['2026-01-02','2026-01-01'],['USD','EUR'],'RUB'),/unsorted/);
});
test('DIV-05.12 risk bridge maps Backtesting Pro equity and end-of-period flows',()=>{
 const backtest={id:'BT-1',baseCurrency:'RUB',equity:[{date:'2026-01-01',value:100},{date:'2026-01-02',value:210,externalFlow:100},{date:'2026-01-03',value:189}]};
 const r=M.riskFromBacktest(backtest,{confidence:.8,minObservations:2});
 assert.equal(r.source,'Backtesting Pro equity curve');assert.equal(r.backtestId,'BT-1');assert.equal(r.observations,2);
 assert.ok(Math.abs(r.returns[0].return-.1)<1e-12);assert.ok(Math.abs(r.returns[1].return-.1*-1)<1e-12);
 assert.equal(r.baseCurrency,'RUB');
});
test('DIV-05.12 rejects invalid, unsorted, contradictory and short Backtesting curves without mutation',()=>{
 const b={equity:[{date:'2026-01-01',value:100},{date:'2026-01-02',value:90,flow:0,externalFlow:1},{date:'2026-01-03',value:95}]};const before=JSON.stringify(b);
 assert.throws(()=>M.riskFromBacktest(b),/Conflicting/);assert.equal(JSON.stringify(b),before);
 assert.throws(()=>M.riskFromBacktest({equity:[{date:'2026-01-01',value:100},{date:'2026-01-03',value:90},{date:'2026-01-02',value:95}]}),/unsorted/);
 assert.throws(()=>M.riskFromBacktest({equity:[{date:'2026-01-01',value:100},{date:'2026-01-02',value:0},{date:'2026-01-03',value:95}]}),/Invalid Backtesting/);
 assert.throws(()=>M.riskFromBacktest({equity:[{date:'2026-01-01',value:100},{date:'2026-01-02',value:90}]}),/at least three/);
});

test('DIV-05.11 date-only FX cutoffs are conservative and same-day corrections require an explicit timestamp',()=>{
 const h=[{currency:'USD',rateDate:'2025-12-31',basePerUnit:90,knownAt:'2025-12-31T10:00:00Z',source:'feed'},{currency:'USD',rateDate:'2026-01-01',basePerUnit:91,knownAt:'2026-01-01T10:00:00Z',source:'feed'},{currency:'USD',rateDate:'2026-01-01',basePerUnit:89,knownAt:'2026-01-02T09:00:00Z',source:'feed'}];
 const conservative=M.buildHistoricalFxMarks(h,['2026-01-01','2026-01-02'],['USD'],'RUB');assert.deepEqual(conservative.marks.map(x=>x.fx.USD),[90,91]);
 const precise=M.buildHistoricalFxMarks(h,['2026-01-02'],['USD'],'RUB',{cutoffs:['2026-01-02T10:00:00Z']});assert.equal(precise.marks[0].fx.USD,89);
 assert.throws(()=>M.buildHistoricalFxMarks(h,['2026-01-02'],['USD'],'RUB',{cutoffs:['2026-01-03T00:00:00Z']}),/within each valuation UTC date/);
});
