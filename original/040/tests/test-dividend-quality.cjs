const assert=require('node:assert/strict'), D=require('../src/dividend-engine');
const rows=[['2023-06-01',10],['2024-06-01',15],['2026-06-01',99]].map(([registryclosedate,value])=>({registryclosedate,value,currencyid:'RUB'}));
const coverage={from:'2023-01-01',through:'2025-12-31',source:'test fixture'};
let q=D.dividendQuality(rows,'2026-12-05',[],coverage);
assert.equal(q.coveredYears,3);assert.equal(q.positiveYears,2);assert.equal(q.paymentFrequency,2/3);assert.equal(q.latestGrowth,-1);assert.equal(q.consecutivePositiveYears,0);assert.equal(q.growth[0].rate,.5);assert.deepEqual(q.coverage,{from:'2023-01-01',through:'2025-12-31',source:'test fixture',verified:false});assert.equal(q.provenance.status,'unverified');assert.equal(q.provenance.verified,false);
q=D.dividendQuality(rows,'2026-12-05');assert.equal(q.paymentFrequency,null);assert.equal(q.latestGrowth,null);assert.equal(q.coverage,null);assert.equal(q.provenance.verified,false);assert.equal(q.consecutivePositiveYears,null);
assert.throws(()=>D.dividendQuality(rows,'2026-12-05',[],{...coverage,through:'2027-01-01'}));
// Deterministic property sweep: full declared coverage counts positive calendar years only.
let seed=0x51f4a9;const rand=n=>((seed=(seed*1664525+1013904223)>>>0)%n);for(let k=0;k<1000;k++){let generated=[];for(let y=2016;y<=2025;y++)if(rand(3)!==0)generated.push({registryclosedate:String(y)+'-06-15',value:1+rand(100),currencyid:'RUB'});let qx=D.dividendQuality(generated,'2026-12-05',[],{from:'2016-01-01',through:'2025-12-31',source:'property fixture'});let expected=generated.length;assert.equal(qx.coveredYears,10);assert.equal(qx.positiveYears,expected);assert.ok(Math.abs(qx.paymentFrequency-expected/10)<1e-12);assert.equal(qx.provenance.verified,false);assert.equal(qx.coverage.verified,false)}
console.log('1010 dividend quality assertions/property cases passed');
