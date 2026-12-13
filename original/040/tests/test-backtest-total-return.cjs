const assert=require('node:assert/strict');
const D=require('../src/dividend-engine.js');
const rows=[
 {date:'2025-01-02',close:100},
 {date:'2025-01-03',close:90},
 {date:'2025-01-06',close:95},
 {date:'2025-01-07',close:100}
];
const dividends=[{exDate:'2025-01-03',amount:5,currency:'RUB',knownDate:'2025-01-02',source:'fixture'}];
const backtest={initialCapital:100000,finalEquity:106000,startDate:'2025-01-02',endDate:'2025-01-07',strategyId:'STR-001'};
const r=D.compareBacktestBenchmark(backtest,rows,dividends,{asOf:'2025-01-07'});
assert.equal(r.period.from,'2025-01-02');
assert.equal(r.period.through,'2025-01-07');
assert.ok(Math.abs(r.benchmark.totalReturnPct-(100/18))<1e-10);
assert.ok(Math.abs(r.strategy.returnPct-6)<1e-10);
assert.ok(Math.abs(r.excessReturnPct-(6-100/18))<1e-10);
assert.equal(r.beatsTotalReturnBenchmark,true);
assert.equal(r.assumptions.provenance.verified,false);
assert.throws(()=>D.compareBacktestBenchmark(backtest,rows.slice(1),dividends,{asOf:'2025-01-07'}),/complete backtest period/);
assert.throws(()=>D.compareBacktestBenchmark({...backtest,finalEquity:-1},rows,dividends),/Invalid backtest/);
assert.throws(()=>D.compareBacktestBenchmark(backtest,rows,[{...dividends[0],knownDate:'2025-01-08'}],{asOf:'2025-01-07'}),/future-known|Invalid dividend/i);
console.log('backtest-total-return: 9 assertions passed');
