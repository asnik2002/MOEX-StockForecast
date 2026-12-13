const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../src/multicurrency-engine.js');
test('DIV-05.17 TWR/XIRR support multiple multi-currency deposits and withdrawals using end-of-day FX',()=>{
 const rows=[
  {id:'1',date:'2026-05-01',type:'DEPOSIT',currency:'RUB',amount:1000},
  {id:'2',date:'2026-05-01',type:'FX',currency:'RUB',amount:100,toCurrency:'USD',toAmount:1},
  {id:'3',date:'2026-05-02',type:'DEPOSIT',currency:'USD',amount:1},
  {id:'4',date:'2026-05-02',type:'DEPOSIT',currency:'RUB',amount:100},
  {id:'5',date:'2026-05-03',type:'DEPOSIT',currency:'EUR',amount:1},
  {id:'6',date:'2026-05-03',type:'DEPOSIT',currency:'USD',amount:.5},
  {id:'7',date:'2026-05-04',type:'WITHDRAW',currency:'RUB',amount:50},
  {id:'8',date:'2026-05-04',type:'WITHDRAW',currency:'USD',amount:.5},
  {id:'9',date:'2026-05-05',type:'WITHDRAW',currency:'EUR',amount:.2},
  {id:'10',date:'2026-05-05',type:'WITHDRAW',currency:'RUB',amount:20}
 ];
 const marks=[
  {date:'2026-05-01',prices:{},fx:{USD:100,EUR:120}},
  {date:'2026-05-02',prices:{},fx:{USD:110,EUR:122}},
  {date:'2026-05-03',prices:{},fx:{USD:120,EUR:125}},
  {date:'2026-05-04',prices:{},fx:{USD:130,EUR:130}},
  {date:'2026-05-05',prices:{},fx:{USD:128,EUR:128}}
 ];
 const r=M.value(rows,marks,'RUB');
 assert.equal(r.performance.returns.length,4);
 assert.ok(Number.isFinite(r.performance.twr));
 assert.ok(Number.isFinite(r.performance.xirr));
 assert.equal(r.valuations[1].flow,210);
 assert.equal(r.valuations[2].flow,185);
 assert.equal(r.valuations[3].flow,-115);
 assert.ok(Math.abs(r.valuations[4].flow+45.6)<1e-9);
 assert.equal(r.performanceAttribution.reconciled,true);
 assert.ok(r.performanceAttribution.periods.every(x=>Math.abs(x.reconciliationResidual)<1e-7));
});
test('DIV-05.17 same-day deposits and withdrawals are aggregated as one end-of-day external flow',()=>{
 const rows=[{id:'1',date:'2026-06-01',type:'DEPOSIT',currency:'RUB',amount:1000},{id:'2',date:'2026-06-02',type:'DEPOSIT',currency:'RUB',amount:100},{id:'3',date:'2026-06-02',type:'WITHDRAW',currency:'RUB',amount:40}];
 const marks=[{date:'2026-06-01',prices:{},fx:{}},{date:'2026-06-02',prices:{},fx:{}}];
 const r=M.value(rows,marks,'RUB');assert.equal(r.valuations[1].flow,60);assert.equal(r.performance.returns[0].return,0);assert.ok(Number.isFinite(r.performance.xirr));
});
test('DIV-05.17 ambiguous multiple sign-change XIRR is explicitly null, not guessed',()=>{
 const F=require('../src/financial-engine.js');
 const r=F.performance([{date:'2026-07-01',value:1000,flow:0},{date:'2026-07-02',value:1100,flow:200},{date:'2026-07-03',value:900,flow:-100},{date:'2026-07-04',value:950,flow:0}]);
 assert.equal(r.xirr,null);assert.ok(Number.isFinite(r.twr));
});
