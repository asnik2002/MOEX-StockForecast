const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const D=require('../src/dividend-engine.js');
const asOf='2026-12-10';
const row=(ticker,issuer,sector,dps,extra={})=>({ticker,issuer,sector,price:100,lot:1,dps,priceDate:asOf,dataDate:asOf,status:'estimate',source:'synthetic test',...extra});
const base=()=>D.optimize([
 row('AAA','Issuer A','Technology',12),
 row('BBB','Issuer B','Finance',10),
 row('CCC','Issuer C','Finance',8)
 ],{asOf,budget:1000,reserve:10,issuerCap:40,sectorCap:60,fee:0,cut:20,objective:'income',tax:{mode:'flat',rate:10}});
test('risk report exposes issuer/sector concentration and HHI',()=>{
 const r=base(),x=D.analyzePortfolioRisk(r);
 assert.equal(x.positionCount,r.positions.length);assert.ok(x.issuerHHI>0&&x.issuerHHI<=10000);assert.ok(x.sectorHHI>0&&x.sectorHHI<=10000);
 assert.ok(x.maxIssuerWeightPct<=40+1e-8);assert.ok(x.maxSectorWeightPct<=60+1e-8);assert.equal(x.issuerCapBreached,false);assert.equal(x.sectorCapBreached,false);
});
test('risk report is deterministic and does not mutate optimizer result',()=>{const r=base(),before=JSON.stringify(r),a=D.analyzePortfolioRisk(r),b=D.analyzePortfolioRisk(r);assert.deepEqual(a,b);assert.equal(JSON.stringify(r),before)});
test('risk report rejects malformed portfolio',()=>{assert.throws(()=>D.analyzePortfolioRisk(null));assert.throws(()=>D.analyzePortfolioRisk({positions:[],options:{budget:0}}))});
test('mild dividend cut reduces net cashflow but keeps fee constant',()=>{const r=base(),x=D.stressDividendPortfolio(r,[{id:'MILD',defaultCutPct:20}],{tax:r.options.tax}).scenarios[0];assert.ok(x.grossDividends<r.gross);assert.equal(x.fees,r.commission);assert.ok(x.netAfterFees<r.netAfterFee)});
test('100 percent cut removes all dividend income',()=>{const r=base(),x=D.stressDividendPortfolio(r,[{id:'ZERO',defaultCutPct:100}],{tax:r.options.tax}).scenarios[0];assert.equal(x.grossDividends,0);assert.equal(x.tax,0);assert.ok(Math.abs(x.netAfterFees+r.commission)<1e-9)});
test('issuer cancellation only affects selected issuer',()=>{const r=base(),issuer=r.positions[0].issuer,x=D.stressDividendPortfolio(r,[{id:'ISSUER',cancelledIssuers:[issuer]}],{tax:r.options.tax}).scenarios[0];const expected=r.positions.filter(p=>p.issuer!==issuer).reduce((s,p)=>s+p.gross,0);assert.ok(Math.abs(x.grossDividends-expected)<1e-8);assert.ok(x.affected.filter(p=>p.cancelled).every(p=>p.cutPct===100))});
test('ticker override takes precedence over default cut',()=>{const r=base(),ticker=r.positions[0].ticker,p=r.positions.find(p=>p.ticker===ticker),x=D.stressDividendPortfolio(r,[{id:'OVERRIDE',defaultCutPct:50,tickerCuts:{[ticker]:0}}],{tax:r.options.tax}).scenarios[0];const expected=r.positions.reduce((s,z)=>s+z.gross*(z.ticker===ticker?1:.5),0);assert.ok(Math.abs(x.grossDividends-expected)<1e-8);assert.equal(x.affected.find(z=>z.ticker===ticker).cutPct,0)});
test('sector cancellation is supported',()=>{const r=base(),sector=r.positions[0].sector,x=D.stressDividendPortfolio(r,[{id:'SECTOR',cancelledSectors:[sector]}],{tax:r.options.tax}).scenarios[0],expected=r.positions.filter(p=>p.sector!==sector).reduce((s,p)=>s+p.gross,0);assert.ok(Math.abs(x.grossDividends-expected)<1e-8)});
test('invalid and duplicate stress scenarios are rejected',()=>{const r=base();assert.throws(()=>D.stressDividendPortfolio(r,[]));assert.throws(()=>D.stressDividendPortfolio(r,[{id:'X'},{id:'X'}]));assert.throws(()=>D.stressDividendPortfolio(r,[{id:'BAD',defaultCutPct:101}]));assert.throws(()=>D.stressDividendPortfolio(r,[{id:'BAD',cancelledTickers:['AAA','AAA']}]));assert.throws(()=>D.stressDividendPortfolio(r,[{id:'BAD',tickerCuts:{'bad ticker':20}}]))});
test('stress engine limits scenario count and rejects malformed tax options',()=>{const r=base();assert.throws(()=>D.stressDividendPortfolio(r,Array.from({length:21},(_,i)=>({id:'S'+i}))));assert.throws(()=>D.stressDividendPortfolio(r,[{id:'TAX'}],{tax:{mode:'bad'}}))});
test('stress result reports baseline delta and RUB scope explicitly',()=>{const r=base(),x=D.stressDividendPortfolio(r,[{id:'BASE',defaultCutPct:0}],{tax:r.options.tax});assert.equal(x.currency,'RUB');assert.equal(x.scenarioCount,1);assert.ok(Math.abs(x.scenarios[0].deltaVsBaseline)<1e-8);assert.match(x.scope,/Share-price losses/)});
test('dividend UI exposes risk report and stress scenario export',()=>{const ui=fs.readFileSync(require('node:path').join(__dirname,'../src/dividend-ui.js'),'utf8');assert.match(ui,/analyzePortfolioRisk/);assert.match(ui,/stressDividendPortfolio/);assert.match(ui,/riskReport,stressReport/)});
