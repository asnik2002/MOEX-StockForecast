const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../src/multicurrency-engine.js');
const metadata={baseCurrency:'RUB',flowConvention:'END_OF_PERIOD',accounting:{feesIncluded:true,taxesIncluded:false,dividendsIncluded:false}};
test('QA-037 imports nested saved Backtesting API result with explicit accounting metadata',()=>{
 const run={id:'RUN-037',ticker:'SBER',strategy:'SMA-20-50',generatedAt:'2026-12-12T10:00:00Z',result:{initialCapital:100000,finalEquity:103000,equity:[{date:'2026-01-01',value:100000,positionQuantity:0},{date:'2026-01-02',value:101000,positionQuantity:100},{date:'2026-01-03',value:103000,positionQuantity:100}]}};
 const r=M.importSavedBacktestRun(run,metadata);assert.equal(r.backtestId,'RUN-037');assert.equal(r.strategyId,'SMA-20-50');assert.equal(r.sourceRun.ticker,'SBER');assert.equal(r.normalizedBacktest.baseCurrency,'RUB');assert.equal(r.normalizedBacktest.accounting.taxesIncluded,false);assert.equal(r.normalizedBacktest.equity[1].positionQuantity,100);
});
test('QA-037 import does not infer base currency, flow convention or accounting flags',()=>{
 const run={id:'RUN-037',strategyId:'SMA',equity:[{date:'2026-01-01',value:100},{date:'2026-01-02',value:101},{date:'2026-01-03',value:102}]};
 assert.throws(()=>M.importSavedBacktestRun(run,{}),/requires ID/);
 assert.throws(()=>M.importSavedBacktestRun(run,{...metadata,flowConvention:''}),/requires ID/);
 assert.throws(()=>M.importSavedBacktestRun(run,{...metadata,accounting:{feesIncluded:true}}),/Explicit feesIncluded/);
});
test('QA-037 import rejects malformed equity rows and duplicate dates',()=>{
 const run={id:'RUN-037',strategyId:'SMA',equity:[{date:'2026-01-01',value:100},{date:'2026-01-02',value:101},{date:'2026-01-03',value:102}]};
 assert.throws(()=>M.importSavedBacktestRun({...run,equity:[...run.equity,{date:'2026-01-03',value:103}]},metadata),/unique and ascending/);
 assert.throws(()=>M.importSavedBacktestRun({...run,equity:run.equity.map((x,i)=>i?x:{...x,foo:'unexpected'})},metadata),/Invalid saved Backtesting equity row/);
});
