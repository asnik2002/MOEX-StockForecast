const assert=require('node:assert/strict');
const D=require('../src/dividend-engine.js');
const rows=[{date:'2025-01-02',close:100},{date:'2025-01-03',close:102},{date:'2025-01-06',close:51},{date:'2025-01-07',close:52}];
const splits=[{date:'2025-01-06',ratio:2,knownDate:'2025-01-05',source:'fixture'}];
const dividends=[{exDate:'2025-01-03',amount:2,currency:'RUB',knownDate:'2025-01-03',source:'fixture'}];
const r=D.totalReturn(rows,dividends,{asOf:'2025-01-07',splits});
assert.equal(r.observations.length,4);
assert.equal(r.observations[0].totalReturnIndex,100);
assert.ok(Math.abs(r.observations[1].periodReturn-0.04)<1e-12); // (102 + 2)/100 - 1
assert.ok(Math.abs(r.observations[2].periodReturn)<1e-12); // 51 / (102 / 2) - 1
assert.ok(r.totalReturnIndex>100);
assert.equal(r.provenance.status,'unverified');
assert.throws(()=>D.totalReturn(rows,[{...dividends[0],knownDate:'2025-01-08'}],{asOf:'2025-01-07',splits}),/future|known|Invalid/i);
assert.throws(()=>D.totalReturn(rows,[{...dividends[0],exDate:'2025-01-04'}],{asOf:'2025-01-07',splits}),/price|session|date/i);
assert.throws(()=>D.totalReturn(rows,dividends,{asOf:'2025-01-07',splits:[{...splits[0],ratio:0}]}),/split|ratio|Invalid/i);
assert.throws(()=>D.totalReturn([...rows,{date:'2025-01-07',close:53}],[],{asOf:'2025-01-07'}),/duplicate|date/i);
console.log('total-return: 9 assertions passed');
