const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../src/multicurrency-engine.js');

test('DIV-05.13 currency attribution reconciles local and FX components after end-of-period external flows',()=>{
 const rows=[
  {id:'1',date:'2026-01-01',type:'DEPOSIT',currency:'RUB',amount:100000},
  {id:'2',date:'2026-01-01',type:'FX',currency:'RUB',amount:50000,toCurrency:'USD',toAmount:500},
  {id:'3',date:'2026-01-01',type:'BUY',currency:'USD',ticker:'AAA',quantity:5,price:80,fee:0},
  {id:'4',date:'2026-01-02',type:'DEPOSIT',currency:'RUB',amount:10000}
 ];
 const marks=[
  {date:'2026-01-01',prices:{'USD:AAA':80},fx:{USD:100}},
  {date:'2026-01-02',prices:{'USD:AAA':90},fx:{USD:110}}
 ];
 const r=M.value(rows,marks,'RUB');
 assert.equal(r.performanceAttribution.reconciled,true);
 assert.ok(Math.abs(r.performance.twr-.105)<1e-12);
 const p=r.performanceAttribution.periods[0];
 assert.ok(Math.abs(p.localCurrencyComponent-5000)<1e-8);
 assert.ok(Math.abs(p.fxComponent-5500)<1e-8);
 assert.ok(Math.abs(p.externalFlowBase-10000)<1e-8);
 assert.ok(Math.abs(p.investmentPnl-10500)<1e-8);
 assert.ok(Math.abs(p.reconciliationResidual)<1e-8);
 assert.equal(r.accountingTreatment.dividendsIncludedInValuation,true);
 assert.equal(r.accountingTreatment.feesIncludedInValuation,true);
 assert.equal(r.accountingTreatment.taxesIncludedInValuation,true);
});

test('DIV-05.13 attribution reports zero FX component for base currency and preserves fee/tax ledger effects',()=>{
 const rows=[
  {id:'1',date:'2026-02-01',type:'DEPOSIT',currency:'RUB',amount:1000},
  {id:'2',date:'2026-02-02',type:'FEE',currency:'RUB',amount:10},
  {id:'3',date:'2026-02-02',type:'TAX',currency:'RUB',amount:5}
 ];
 const marks=[{date:'2026-02-01',prices:{},fx:{}},{date:'2026-02-02',prices:{},fx:{}}];
 const r=M.value(rows,marks,'RUB');
 assert.equal(r.performanceAttribution.reconciled,true);
 assert.equal(r.performanceAttribution.periods[0].fxComponent,0);
 assert.equal(r.performanceAttribution.periods[0].localCurrencyComponent,-15);
 assert.equal(r.accountingTreatment.ledgerTotalsByCurrency.RUB.fees,10);
 assert.equal(r.accountingTreatment.ledgerTotalsByCurrency.RUB.taxes,5);
});

test('DIV-05.13 refuses missing current FX marks when a foreign currency was held at period start',()=>{
 const rows=[{id:'1',date:'2026-04-01',type:'DEPOSIT',currency:'USD',amount:100},{id:'2',date:'2026-04-02',type:'FX',currency:'USD',amount:100,toCurrency:'RUB',toAmount:9000}];
 const marks=[{date:'2026-04-01',prices:{},fx:{USD:90}},{date:'2026-04-02',prices:{},fx:{}}];
 assert.throws(()=>M.value(rows,marks,'RUB'),/Missing FX attribution reference USD/);
});
