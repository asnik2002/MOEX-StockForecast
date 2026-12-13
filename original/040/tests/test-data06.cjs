const assert=require('node:assert/strict'),D=require('../src/data-policy');
const row=(close=100,date='2026-11-20')=>({date,open:close,high:close+1,low:close-1,close});
const series=(provider,close=100,extra={})=>({provider,ticker:'SBER',board:'TQBR',currency:'RUB',interval:'D1',adjustment:'raw',rows:[row(close)],...extra});
let n=0;function test(fn){fn();n++}
test(()=>assert.equal(D.compareSeries([series('moex'),series('alor')]).comparisons[0].status,'agree'));
test(()=>assert.equal(D.compareSeries([series('moex'),series('alor',120)]).comparisons[0].status,'unresolved'));
test(()=>assert.equal(D.compareSeries([series('moex'),series('alor',120)]).quarantine.length,0));
test(()=>assert.equal(D.compareSeries([series('moex'),series('alor',120),series('finam',100.1)]).quarantine[0].provider,'alor'));
test(()=>assert.equal(D.compareSeries([series('moex'),series('alor',120),series('finam',140)]).quarantine.length,0));
for(const [k,v] of Object.entries({board:'TQTF',currency:'USD',adjustment:'adjusted',ticker:'GAZP',interval:'W1'}))test(()=>assert.equal(D.compareSeries([series('moex'),series('alor',120,{[k]:v})]).comparisons.length,0));
test(()=>assert.equal(D.compareSeries([series('moex'),series('alor',120,{rows:[row(120),row(120)]}),series('finam')]).quarantine.length,0));
test(()=>assert.equal(D.compareSeries([series('moex'),series('alor',120,{rows:[row(120,'2026-02-30')]})]).rejected[0].reason,'invalid-candle'));
test(()=>assert.throws(()=>D.compareSeries([],{thresholdPct:0})));
test(()=>assert.equal(D.compareSeries([series('moex'),series('alor',120,{currency:''})]).rejected.length,1));
console.log('DATA-06:',n,'assertions passed');
