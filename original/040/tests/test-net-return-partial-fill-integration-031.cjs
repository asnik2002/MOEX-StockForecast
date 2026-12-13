const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const D=require('../src/dividend-engine.js');
const backtest={id:'BT-031',initialCapital:100000,finalEquity:110000,startDate:'2026-01-01',endDate:'2026-06-30'};
const rules=[{id:'BUY-RUB',effectiveFrom:'2026-01-01',effectiveTo:null,eventType:'BUY',currency:'RUB',ratePct:.1,fixed:0,minFee:30}];
const fills=[
 {fillId:'F1',orderId:'O1',date:'2026-02-01',side:'BUY',ticker:'SBER',quantity:10,price:1000,currency:'RUB'},
 {fillId:'F2',orderId:'O1',date:'2026-02-02',side:'BUY',ticker:'SBER',quantity:20,price:1000,currency:'RUB'}
];
const opts={baseCurrency:'RUB',accounting:{feesIncluded:false,dividendsIncluded:false,taxesIncluded:false},partialFills:fills};
test('unified net result consumes partial-fill allocation and deducts order fee once',()=>{
 const r=D.calculateNetInvestmentResult(backtest,[],[],rules,opts);
 assert.equal(r.fees,30);assert.equal(r.partialFillOrders,1);assert.equal(r.partialFillRows.length,2);
 assert.equal(r.partialFillRows.reduce((s,x)=>s+x.allocatedFee,0),30);
 assert.equal(r.netFinalEquity,109970);assert.ok(Math.abs(r.netReturnPct-9.97)<1e-10);
});
test('partial fills are mutually exclusive with ordinary fee events',()=>{
 assert.throws(()=>D.calculateNetInvestmentResult(backtest,[],[{id:'E1',date:'2026-02-01',type:'BUY',amount:1000,currency:'RUB'}],rules,opts),/either fee events or partial fills/);
});
test('partial fills are rejected when backtest already includes fees',()=>{
 assert.throws(()=>D.calculateNetInvestmentResult(backtest,[],[],rules,{...opts,accounting:{...opts.accounting,feesIncluded:true}}),/already includes fees/);
});
test('partial fills outside the backtest period are rejected',()=>{
 assert.throws(()=>D.calculateNetInvestmentResult(backtest,[],[],rules,{...opts,partialFills:[{...fills[0],date:'2026-07-01'}]}),/outside period/);
});
test('partial fills with a different currency are rejected',()=>{
 assert.throws(()=>D.calculateNetInvestmentResult(backtest,[],[],rules,{...opts,partialFills:[{...fills[0],currency:'USD'}]}),/outside period or currency mismatch/);
});
test('partial-fill fees preserve source backtest object',()=>{
 const before=JSON.stringify(backtest);D.calculateNetInvestmentResult(backtest,[],[],rules,opts);assert.equal(JSON.stringify(backtest),before);
});
test('cancel and amend fee events are supported as standalone charges',()=>{
 const r=D.calculateFeeScenario([
  {id:'C1',date:'2026-02-01',type:'CANCEL',amount:1000,currency:'RUB'},
  {id:'A1',date:'2026-02-02',type:'AMEND',amount:2000,currency:'RUB'}
 ],[
  {id:'CANCEL-RUB',effectiveFrom:'2026-01-01',effectiveTo:null,eventType:'CANCEL',currency:'RUB',ratePct:0,fixed:15},
  {id:'AMEND-RUB',effectiveFrom:'2026-01-01',effectiveTo:null,eventType:'AMEND',currency:'RUB',ratePct:0,fixed:5}
 ]);
 assert.equal(r.totalsByCurrency.RUB,20);assert.equal(r.rows[0].netAmount,-15);assert.equal(r.rows[1].netAmount,-5);
});
test('broker tariff export/import accepts cancel and amend event types',()=>{
 const rules=[{id:'C',effectiveFrom:'2026-01-01',effectiveTo:null,eventType:'CANCEL',ratePct:0,fixed:10},{id:'A',effectiveFrom:'2026-01-01',effectiveTo:null,eventType:'AMEND',ratePct:0,fixed:5}];
 assert.deepEqual(D.importFeeRules(D.exportFeeRules(rules)).rules,rules);
});
test('unified UI exposes partial fills as an optional net-result input',()=>{
 const ui=fs.readFileSync(path.join(__dirname,'../src/dividend-ui.js'),'utf8');
 assert.match(ui,/partialFills:x\.partialFills\|\|\[\]/);assert.match(ui,/partialFills:\[\]/);
});
