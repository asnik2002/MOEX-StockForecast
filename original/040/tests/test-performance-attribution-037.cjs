const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../src/multicurrency-engine.js');

test('DIV-05.16 additive event attribution reconciles security price, dividends, fees and taxes',()=>{
 const rows=[
  {id:'1',date:'2026-01-01',type:'DEPOSIT',currency:'RUB',amount:1000},
  {id:'2',date:'2026-01-01',type:'BUY',currency:'RUB',ticker:'AAA',quantity:5,price:100,fee:0},
  {id:'3',date:'2026-01-02',type:'SELL',currency:'RUB',ticker:'AAA',quantity:2,price:110,fee:1},
  {id:'4',date:'2026-01-02',type:'DIVIDEND',currency:'RUB',ticker:'AAA',amount:10},
  {id:'5',date:'2026-01-02',type:'TAX',currency:'RUB',amount:2}
 ];
 const marks=[{date:'2026-01-01',prices:{'RUB:AAA':100},fx:{}},{date:'2026-01-02',prices:{'RUB:AAA':110},fx:{}}];
 const r=M.value(rows,marks,'RUB'),p=r.economicAttribution.periods[0];
 assert.equal(r.economicAttribution.reconciled,true);
 assert.equal(p.securityPricePnl,50);assert.equal(p.realizedGrossPnl,20);assert.equal(p.unrealizedPricePnl,30);
 assert.equal(p.dividendPnl,10);assert.equal(p.feePnl,-1);assert.equal(p.taxPnl,-2);
 assert.equal(p.localCurrencyPnl,57);assert.equal(p.fxPnl,0);assert.equal(p.totalInvestmentPnl,57);
 assert.equal(p.securityPricePnl+p.dividendPnl+p.couponPnl+p.feePnl+p.taxPnl,p.localCurrencyPnl);
 assert.match(r.economicAttribution.scope,/subset of security-price P&L/);
});

test('DIV-05.16 handles coupons, per-share dividends and generic fee events',()=>{
 const rows=[
  {id:'1',date:'2026-02-01',type:'DEPOSIT',currency:'RUB',amount:500},
  {id:'2',date:'2026-02-02',type:'DIVIDEND_PER_SHARE',currency:'RUB',ticker:'AAA',perShare:2,entitledQuantity:3},
  {id:'3',date:'2026-02-02',type:'COUPON',currency:'RUB',ticker:'BOND',amount:4},
  {id:'4',date:'2026-02-02',type:'FEE',currency:'RUB',amount:1}
 ];
 const marks=[{date:'2026-02-01',prices:{},fx:{}},{date:'2026-02-02',prices:{},fx:{}}];
 const p=M.value(rows,marks,'RUB').economicAttribution.periods[0];
 assert.equal(p.dividendPnl,6);assert.equal(p.couponPnl,4);assert.equal(p.feePnl,-1);assert.equal(p.localCurrencyPnl,9);
});

test('DIV-05.16 rejects missing FX attribution for an event currency',()=>{
 const rows=[{id:'1',date:'2026-03-01',type:'DEPOSIT',currency:'USD',amount:100},{id:'2',date:'2026-03-02',type:'DIVIDEND',currency:'USD',ticker:'AAA',amount:2}];
 const marks=[{date:'2026-03-01',prices:{},fx:{USD:90}},{date:'2026-03-02',prices:{},fx:{}}];
 assert.throws(()=>M.value(rows,marks,'RUB'),/Missing FX/);
});
