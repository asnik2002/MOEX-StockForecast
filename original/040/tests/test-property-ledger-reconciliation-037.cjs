const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../src/multicurrency-engine.js');
const coverage={feesIncluded:true,taxesIncluded:true,dividendsIncluded:true};
function rng(seed){let x=seed>>>0;return()=>((x=(Math.imul(x,1664525)+1013904223)>>>0)/4294967296)}
test('QA-037 deterministic 100-scenario ledger/backtest property reconciliation',()=>{
 for(let seed=1;seed<=100;seed++){
  const random=rng(seed),rows=[{id:'D0',date:'2026-08-01',type:'DEPOSIT',currency:'RUB',amount:10000}],marks=[],cash=()=>{let balance=10000;for(const r of rows){if(r.currency!=='RUB')continue;if(r.type==='DEPOSIT')balance+=r.amount;if(r.type==='WITHDRAW')balance-=r.amount;if(r.type==='FEE'||r.type==='TAX')balance-=r.amount;if(r.type==='DIVIDEND'||r.type==='COUPON')balance+=r.amount;}return balance};
  let bal=10000;for(let day=1;day<=12;day++){
   const date='2026-08-'+String(day+1).padStart(2,'0');
   if(random()<.65){const amount=Number((50+random()*500).toFixed(2));rows.push({id:`D${seed}-${day}`,date,type:'DEPOSIT',currency:'RUB',amount});bal+=amount;}
   if(random()<.35){const amount=Number((Math.min(bal*.05,10+random()*80)).toFixed(2));if(amount>0){rows.push({id:`W${seed}-${day}`,date,type:'WITHDRAW',currency:'RUB',amount});bal-=amount;}}
   if(random()<.45){const amount=Number((random()*3).toFixed(2));if(amount>0){rows.push({id:`F${seed}-${day}`,date,type:'FEE',currency:'RUB',amount});bal-=amount;}}
   if(random()<.4){const amount=Number((random()*6).toFixed(2));if(amount>0){rows.push({id:`T${seed}-${day}`,date,type:'TAX',currency:'RUB',amount});bal-=amount;}}
   if(random()<.5){const amount=Number((random()*8).toFixed(2));if(amount>0){rows.push({id:`V${seed}-${day}`,date,type:'DIVIDEND',currency:'RUB',ticker:'AAA',amount});bal+=amount;}}
   assert.ok(bal>0,`seed ${seed} day ${day} balance positive`);marks.push({date,prices:{},fx:{}});
  }
  const firstMarks=[{date:'2026-08-01',prices:{},fx:{}},...marks],valuation=M.value(rows,firstMarks,'RUB');
  const backtest={id:`PROP-${seed}`,strategyId:'CASH-FLOW-FIXTURE',baseCurrency:'RUB',flowConvention:'END_OF_PERIOD',accounting:coverage,equity:valuation.valuations.map(x=>({date:x.date,value:x.value,externalFlow:x.flow}))};
  const result=M.reconcileBacktestLedger(backtest,rows,firstMarks,{ledgerCoverage:coverage});
  assert.equal(result.status,'reconciled',`seed ${seed}`);assert.equal(result.comparison.failed,0,`seed ${seed}`);assert.ok(result.comparison.maxAbsoluteDifference<1e-8,`seed ${seed}`);
  const corrupt={...backtest,equity:backtest.equity.map((x,i)=>i===6?{...x,value:x.value+.05}:x)};
  const failed=M.reconcileBacktestLedger(corrupt,rows,firstMarks,{ledgerCoverage:coverage});assert.equal(failed.status,'mismatch',`corrupt seed ${seed}`);
 }
});
