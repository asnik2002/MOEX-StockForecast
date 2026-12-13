const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../src/multicurrency-engine.js');
const basePortfolio=()=>({asOf:'2026-12-12',baseCurrency:'RUB',dividendHorizon:'annual',positions:[
 {ticker:'AAA',sector:'Technology',currency:'USD',shares:10,price:100,priceDate:'2026-12-12',dividendGross:10,withholdingRatePct:10},
 {ticker:'BBB',sector:'Industrials',currency:'EUR',shares:5,price:50,priceDate:'2026-12-12',dividendGross:5,withholdingRatePct:0}
],cashBalances:{RUB:1000,USD:100},fxRates:[
 {currency:'USD',basePerUnit:90,rateDate:'2026-12-12',knownAt:'2026-12-12',source:'fixture USD/RUB'},
 {currency:'EUR',basePerUnit:100,rateDate:'2026-12-12',knownAt:'2026-12-12',source:'fixture EUR/RUB'}
]});

test('DIV-05.8 multi-currency portfolio stress separates price, asset FX, cash FX and dividend effects',()=>{
 const p=basePortfolio(),sc=[{id:'FX-DOWN',defaultPriceShockPct:-5,defaultFxShockPct:0,defaultDividendCutPct:20,tickerPriceShocks:{AAA:-10},currencyFxShocks:{USD:-5,EUR:2},tickerDividendCuts:{BBB:100}}];
 const r=M.stressPortfolio(p,sc);const x=r.scenarios[0];
 assert.equal(r.baseCurrency,'RUB');assert.equal(r.baseline.marketValue,115000);assert.equal(r.baseline.cashValue,10000);assert.equal(r.baseline.netDividendCash,1310);assert.equal(x.positions.length,2);
 assert.ok(x.pricePnL<0);assert.ok(x.assetFxPnL<0);assert.ok(Number.isFinite(x.cashFxPnL));assert.ok(x.dividendCutEffect<0);assert.ok(Number.isFinite(x.dividendFxEffect));
 assert.ok(Math.abs(x.deltaFromBaseline-(x.pricePnL+x.assetFxPnL+x.cashFxPnL+x.dividendCutEffect+x.dividendFxEffect))<1e-7);
 assert.ok(Math.abs(x.componentReconciliationError)<1e-7);assert.equal(x.positions.find(z=>z.ticker==='BBB').dividendCutPct,100);
});
test('DIV-05.8 FX rates are explicit, as-of known and freshness bounded',()=>{
 const p=basePortfolio();assert.throws(()=>M.stressPortfolio({...p,fxRates:p.fxRates.filter(x=>x.currency!=='USD')},[{id:'X'}]),/Missing explicit FX/);
 assert.throws(()=>M.stressPortfolio({...p,fxRates:p.fxRates.map(x=>({...x,knownAt:'2026-12-13'}))},[{id:'X'}]),/future-known/);
 assert.throws(()=>M.stressPortfolio({...p,fxRates:p.fxRates.map(x=>({...x,rateDate:'2026-11-01'}))},[{id:'X'}]),/stale FX/);
 assert.throws(()=>M.stressPortfolio(p,[{id:'X',currencyFxShocks:{RUB:5}}]),/Base currency/);
});
test('DIV-05.8 rejects invalid shocks, missing currency marks and duplicate positions',()=>{
 const p=basePortfolio();assert.throws(()=>M.stressPortfolio(p,[{id:'X',currencyFxShocks:{GBP:5}}]),/not present/);
 assert.throws(()=>M.stressPortfolio(p,[{id:'X',defaultFxShockPct:-101}]),/Invalid default/);
 assert.throws(()=>M.stressPortfolio({...p,positions:[...p.positions,p.positions[0]]},[{id:'X'}]),/Invalid or stale position/);
 assert.throws(()=>M.stressPortfolio(p,[{id:'X'},{id:'X'}]),/duplicate/);
});
test('DIV-05.9 path risk adjusts end-of-period external flows and identifies peak/trough/recovery',()=>{
 const v=[
  {date:'2026-01-01',value:100},
  {date:'2026-01-02',value:210,externalFlow:100},
  {date:'2026-01-03',value:168},
  {date:'2026-01-04',value:159.6},
  {date:'2026-01-05',value:210}
 ];
 const r=M.riskPath(v,{confidence:.8,minObservations:4});
 assert.equal(r.observations,4);assert.ok(Math.abs(r.returns[0].return-.1)<1e-12);
 assert.ok(Math.abs(r.maxDrawdownPct-24)<1e-9);assert.equal(r.maxDrawdownPeakDate,'2026-01-02');assert.equal(r.maxDrawdownTroughDate,'2026-01-04');assert.equal(r.maxDrawdownRecoveryDate,'2026-01-05');
 assert.ok(r.historicalVaR>0);assert.ok(r.historicalES>=r.historicalVaR);assert.equal(r.quality.sampleAdequate,true);
});
test('DIV-05.9 warns on short tails and rejects unsorted, invalid and zero pre-flow values',()=>{
 const v=[{date:'2026-01-01',value:100},{date:'2026-01-02',value:90},{date:'2026-01-03',value:95}];
 const r=M.riskPath(v,{confidence:.95,minObservations:60});assert.equal(r.quality.sampleAdequate,false);assert.equal(r.quality.tailAdequate,false);assert.ok(r.quality.warnings.length>=2);
 assert.throws(()=>M.riskPath([v[1],v[0],v[2]]),/unsorted/);
 assert.throws(()=>M.riskPath([v[0],{...v[1],value:90,externalFlow:100},v[2]]),/non-positive/);
 assert.throws(()=>M.riskPath([v[0],{...v[1],externalFlow:Infinity},v[2]]),/Invalid or unsorted/);
});

test('DIV-05.9 accepts valuation flow field emitted by the multi-currency ledger',()=>{
 const r=M.riskPath([{date:'2026-01-01',value:100,flow:0},{date:'2026-01-02',value:210,flow:100},{date:'2026-01-03',value:189,flow:0}],{minObservations:2});
 assert.ok(Math.abs(r.returns[0].return-.1)<1e-12);assert.ok(Math.abs(r.returns[1].return+.1)<1e-12);
});
