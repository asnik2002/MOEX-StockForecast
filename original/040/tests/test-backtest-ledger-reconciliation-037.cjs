const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../src/multicurrency-engine.js');
const coverage={feesIncluded:true,taxesIncluded:true,dividendsIncluded:true};
function sample(){
 const rows=[
  {id:'1',date:'2026-04-01',type:'DEPOSIT',currency:'RUB',amount:1000},
  {id:'2',date:'2026-04-01',type:'BUY',currency:'RUB',ticker:'AAA',quantity:5,price:100,fee:1},
  {id:'3',date:'2026-04-02',type:'DIVIDEND',currency:'RUB',ticker:'AAA',amount:10},
  {id:'4',date:'2026-04-02',type:'TAX',currency:'RUB',amount:2},
  {id:'5',date:'2026-04-02',type:'FEE',currency:'RUB',amount:3},
  {id:'6',date:'2026-04-03',type:'DEPOSIT',currency:'RUB',amount:100},
  {id:'7',date:'2026-04-03',type:'WITHDRAW',currency:'RUB',amount:25}
 ];
 const marks=[
  {date:'2026-04-01',prices:{'RUB:AAA':100},fx:{}},
  {date:'2026-04-02',prices:{'RUB:AAA':105},fx:{}},
  {date:'2026-04-03',prices:{'RUB:AAA':106},fx:{}}
 ];
 const v=M.value(rows,marks,'RUB');
 const backtest={id:'BT-037-1',strategyId:'SMA-20-50',baseCurrency:'RUB',flowConvention:'END_OF_PERIOD',accounting:coverage,equity:v.valuations.map(x=>({date:x.date,value:x.value,externalFlow:x.flow}))};
 return{rows,marks,backtest};
}
test('DIV-05.15 exact Backtesting-to-ledger reconciliation passes with fees, dividends, taxes and multiple flows',()=>{
 const {rows,marks,backtest}=sample();const r=M.reconcileBacktestLedger(backtest,rows,marks,{ledgerCoverage:coverage});
 assert.equal(r.status,'reconciled');assert.equal(r.netResultEligible,true);assert.equal(r.accountingBasis,'net');assert.equal(r.comparison.matched,3);assert.equal(r.comparison.failed,0);assert.ok(r.comparison.maxAbsoluteDifference<1e-8);assert.equal(r.fullLedgerFinalEquity,backtest.equity.at(-1).value);
});
test('DIV-05.15 gross Backtesting basis excludes ledger costs/income only for comparison but retains full ledger result',()=>{
 const {rows,marks}=sample();
 const grossRows=rows.filter(x=>!['DIVIDEND','TAX','FEE'].includes(x.type)).map(x=>x.type==='BUY'||x.type==='SELL'?{...x,fee:0}:x);
 const gross=M.value(grossRows,marks,'RUB');
 const backtest={id:'BT-037-GROSS',strategyId:'SMA',baseCurrency:'RUB',flowConvention:'END_OF_PERIOD',accounting:{feesIncluded:false,taxesIncluded:false,dividendsIncluded:false},equity:gross.valuations.map(x=>({date:x.date,value:x.value,externalFlow:x.flow}))};
 const r=M.reconcileBacktestLedger(backtest,rows,marks,{ledgerCoverage:coverage});
 assert.equal(r.status,'reconciled');assert.equal(r.accountingBasis,'gross');assert.equal(r.netResultEligible,false);assert.ok(r.ledgerExcludedToMatchBacktest.fees>0);assert.ok(r.ledgerExcludedToMatchBacktest.taxes>0);assert.ok(r.ledgerExcludedToMatchBacktest.dividends>0);assert.notEqual(r.fullLedgerFinalEquity,r.backtestFinalEquity);
});
test('DIV-05.15 reports mismatches and never silently interpolates missing valuation dates',()=>{
 const {rows,marks,backtest}=sample();
 const wrong={...backtest,equity:backtest.equity.map((x,i)=>i===1?{...x,value:x.value+10}:x)};
 const r=M.reconcileBacktestLedger(wrong,rows,marks,{ledgerCoverage:coverage});assert.equal(r.status,'mismatch');assert.equal(r.comparison.failed,1);
 assert.throws(()=>M.reconcileBacktestLedger(backtest,rows,marks.slice(1),{ledgerCoverage:coverage}),/exact one-to-one date coverage/);
});
test('DIV-05.15 requires explicit complete ledger coverage and can enforce net accounting',()=>{
 const {rows,marks,backtest}=sample();
 assert.throws(()=>M.reconcileBacktestLedger(backtest,rows,marks,{}),/ledgerCoverage/);
 assert.throws(()=>M.reconcileBacktestLedger(backtest,rows,marks,{ledgerCoverage:{feesIncluded:true,taxesIncluded:false,dividendsIncluded:true}}),/coverage must be explicitly complete/);
 const gross={...backtest,accounting:{feesIncluded:false,taxesIncluded:true,dividendsIncluded:true}};
 assert.throws(()=>M.reconcileBacktestLedger(gross,rows,marks,{ledgerCoverage:coverage,requireNetAccounting:true}),/not confirmed net/);
});
test('DIV-05.15 rejects invalid tolerances and flow convention',()=>{
 const {rows,marks,backtest}=sample();
 assert.throws(()=>M.reconcileBacktestLedger({...backtest,flowConvention:'INTRADAY'},rows,marks,{ledgerCoverage:coverage}),/requires ID/);
 assert.throws(()=>M.reconcileBacktestLedger(backtest,rows,marks,{ledgerCoverage:coverage,relativeTolerance:.5}),/tolerances/);
});
test('DIV-05.15 exact reconciliation supports foreign-currency holdings and cash-flow FX conversion',()=>{
 const rows=[
  {id:'1',date:'2026-09-01',type:'DEPOSIT',currency:'RUB',amount:10000},
  {id:'2',date:'2026-09-01',type:'FX',currency:'RUB',amount:5000,toCurrency:'USD',toAmount:50},
  {id:'3',date:'2026-09-01',type:'BUY',currency:'USD',ticker:'AAA',quantity:1,price:50,fee:0},
  {id:'4',date:'2026-09-02',type:'DIVIDEND',currency:'USD',ticker:'AAA',amount:1},
  {id:'5',date:'2026-09-02',type:'FEE',currency:'USD',amount:.1},
  {id:'6',date:'2026-09-02',type:'TAX',currency:'RUB',amount:5}
 ];
 const marks=[{date:'2026-09-01',prices:{'USD:AAA':50},fx:{USD:100}},{date:'2026-09-02',prices:{'USD:AAA':55},fx:{USD:105}},{date:'2026-09-03',prices:{'USD:AAA':55},fx:{USD:105}}];
 const v=M.value(rows,marks,'RUB'),bt={id:'BT-USD-037',strategyId:'MULTI-FX',baseCurrency:'RUB',flowConvention:'END_OF_PERIOD',accounting:coverage,equity:v.valuations.map(x=>({date:x.date,value:x.value,externalFlow:x.flow}))};
 const r=M.reconcileBacktestLedger(bt,rows,marks,{ledgerCoverage:coverage});assert.equal(r.status,'reconciled');assert.equal(r.netResultEligible,true);assert.equal(r.fullLedgerFinalEquity,10864.5);assert.equal(r.fullLedgerAttribution.periods[0].dividendPnl,100);assert.ok(Math.abs(r.fullLedgerAttribution.periods[0].feePnl+10)<1e-9);assert.equal(r.fullLedgerAttribution.periods[0].taxPnl,-5);
});
