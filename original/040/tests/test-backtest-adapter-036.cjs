const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../src/multicurrency-engine.js');
const base={id:'BT-036-1',strategyId:'STR-001',baseCurrency:'RUB',flowConvention:'END_OF_PERIOD',accounting:{feesIncluded:true,taxesIncluded:true,dividendsIncluded:true},equity:[{date:'2026-01-01',value:100000},{date:'2026-01-02',value:110000,externalFlow:20000},{date:'2026-01-03',value:115000,externalFlow:0}],source:'local backtesting export'};
test('DIV-05.14 adapter preserves strategy identity, base currency, flows, TWR/XIRR and path risk',()=>{
 const input=structuredClone(base),before=JSON.stringify(input),r=M.adaptBacktestToMulticurrency(input,{minObservations:2});
 assert.equal(JSON.stringify(input),before);assert.equal(r.backtestId,base.id);assert.equal(r.strategyId,'STR-001');assert.equal(r.baseCurrency,'RUB');assert.equal(r.accountingStatus,'net-accounting-flags-declared');assert.equal(r.performance.returns.length,2);assert.equal(r.risk.observations,2);assert.ok(Number.isFinite(r.performance.twr));assert.ok(Number.isFinite(r.performance.xirr));
});
test('DIV-05.14 adapter refuses inferred identity, currency, flow convention and accounting flags',()=>{
 assert.throws(()=>M.adaptBacktestToMulticurrency({...base,strategyId:''}),/requires ID/);
 assert.throws(()=>M.adaptBacktestToMulticurrency({...base,baseCurrency:'rub'}),/requires ID/);
 assert.throws(()=>M.adaptBacktestToMulticurrency({...base,flowConvention:'UNKNOWN'}),/requires ID/);
 assert.throws(()=>M.adaptBacktestToMulticurrency({...base,accounting:{feesIncluded:true,taxesIncluded:true}}),/Explicit feesIncluded/);
 assert.throws(()=>M.adaptBacktestToMulticurrency({...base,equity:[...base.equity].reverse()}),/ascending/);
 assert.throws(()=>M.adaptBacktestToMulticurrency({...base,equity:base.equity.map((x,i)=>i?x:{...x,flow:1})}),/opening valuation/);
});
test('DIV-05.14 incomplete accounting remains explicitly gross and requireNet fails closed',()=>{
 const r=M.adaptBacktestToMulticurrency({...base,accounting:{feesIncluded:false,taxesIncluded:true,dividendsIncluded:true}});
 assert.equal(r.accountingStatus,'gross-or-incomplete-accounting');assert.equal(r.warnings.length,1);
 assert.throws(()=>M.adaptBacktestToMulticurrency({...base,accounting:{feesIncluded:false,taxesIncluded:true,dividendsIncluded:true}},{requireNetAccounting:true}),/not confirmed net/);
});

test('DIV-05.14 adapter accepts actual Backtesting Pro equity rows with positionQuantity and explicit missing metadata supplied by user',()=>{
 const saved={id:'BT-SAVED-036',strategyId:'STR-002',initialCapital:100000,finalEquity:115000,equity:[{date:'2026-03-01',value:100000,positionQuantity:0},{date:'2026-03-02',value:110000,positionQuantity:100},{date:'2026-03-03',value:115000,positionQuantity:100}],ticker:'SBER',generatedAt:'2026-03-04T10:00:00Z'};
 const r=M.adaptBacktestToMulticurrency(saved,{baseCurrency:'RUB',flowConvention:'END_OF_PERIOD',accounting:{feesIncluded:true,taxesIncluded:true,dividendsIncluded:true},minObservations:2});
 assert.equal(r.backtestId,'BT-SAVED-036');assert.equal(r.strategyId,'STR-002');assert.equal(r.equity[1].positionQuantity,100);
});
