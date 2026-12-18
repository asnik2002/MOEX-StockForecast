import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import vm from 'node:vm';
const manifest=JSON.parse(readFileSync(new URL('../docs/CANDIDATE_040_4_4_MANIFEST.json',import.meta.url),'utf8'));
function load(x){
 const raw=readFileSync(new URL('../dist/'+x.name,import.meta.url));
 assert.equal(createHash('sha256').update(raw).digest('hex'),x.sha256);
 const h=raw.toString('utf8'),c=vm.createContext({});
 for(const id of ['sf4-financial-source','sf4-portfolio-source']){
  const m=h.match(new RegExp('<script id="'+id+'">([\\s\\S]*?)<\\/script>'));assert.ok(m);vm.runInContext(m[1],c);
 }
 return {h,F:c.SF4Financial,M:c.SF4Multi};
}
const a=load(manifest.parent),b=load(manifest.candidate),F=b.F,M=b.M;
const plain=x=>JSON.parse(JSON.stringify(x));
const near=(x,y,t=1e-9)=>assert.ok(Number.isFinite(x)&&Math.abs(x-y)<=t*Math.max(1,Math.abs(x),Math.abs(y)),x+' != '+y);
const asOf='2025-01-01',fx=(currency,basePerUnit)=>({currency,basePerUnit,rateDate:asOf,knownAt:asOf,source:'synthetic fixture'});
const position=(ticker,currency,shares,price,dividendGross,withholdingRatePct=10)=>({ticker,currency,shares,price,dividendGross,withholdingRatePct,priceDate:asOf});
const portfolio=(base='RUB',foreign='USD')=>({asOf,baseCurrency:base,dividendHorizon:'annual',positions:[position('AAA',base,10,100,100),position('BBB',foreign,2,10,5)],cashBalances:{[base]:100,[foreign]:1},fxRates:[fx(foreign,90)]});
const stress=(p,s)=>M.stressPortfolio(p,[{id:'case',...s}]).scenarios[0];

test('reproduce defect, then compare with independently calculated RUB/USD FX stress',()=>{
 const p=portfolio(),sc={id:'FX',defaultFxShockPct:10};
 const old=a.M.stressPortfolio(p,[sc]).scenarios[0],n=M.stressPortfolio(p,[sc]).scenarios[0];
 near(old.endingEquity,3823.5);near(old.positions[0].fxShockPct,10);
 near(n.baselineEquity,3485);near(n.positions[0].marketValueBaseAfterFX,1000);near(n.positions[0].netDividendBase,90);
 near(n.positions[0].fxShockPct,0);near(n.positions[1].marketValueBaseAfterFX,1980);near(n.positions[1].netDividendBase,445.5);
 near(n.assetFxPnL,180);near(n.cashFxPnL,9);near(n.dividendFxEffect,40.5);near(n.endingEquity,3714.5);near(n.deltaFromBaseline,229.5);near(n.componentReconciliationError,0);
 console.log(JSON.stringify({beforeFix:old.endingEquity,afterFix:n.endingEquity,overstatement:old.endingEquity-n.endingEquity}));
});
test('base currency invariant for RUB, USD, EUR, CNY including extreme shocks',()=>{
 for(const base of ['RUB','USD','EUR','CNY'])for(const shock of [-100,-35,0,10,1000]){
  const foreign=base==='USD'?'RUB':'USD',p=portfolio(base,foreign),n=stress(p,{defaultFxShockPct:shock});
  near(n.positions[0].fxShockPct,0);near(n.positions[0].marketValueBaseAfterFX,1000);near(n.positions[0].netDividendBase,90);
  near(n.endingEquity,1190+2295*(1+shock/100));
 }
});
test('base-only stress ignores default FX shock, while price and dividend shocks still apply',()=>{
 const p=portfolio();p.positions.pop();delete p.cashBalances.USD;p.fxRates=[];
 for(const xs of [-100,10,1000]){
  const n=stress(p,{defaultFxShockPct:xs,defaultPriceShockPct:-20,defaultDividendCutPct:50});
  near(n.baselineEquity,1190);near(n.endingEquity,945);near(n.pricePnL,-200);near(n.dividendCutEffect,-45);
  near(n.assetFxPnL,0);near(n.dividendFxEffect,0);near(n.cashFxPnL,0);
 }
});
test('explicit foreign overrides default, price and dividends compound, reconciliation exact',()=>{
 const p=portfolio(),before=JSON.stringify(p),n=stress(p,{defaultFxShockPct:50,currencyFxShocks:{USD:-20},tickerPriceShocks:{AAA:10,BBB:-10},tickerDividendCuts:{BBB:50}});
 near(n.endingEquity,1100+1800*.9*.8+100+90*.8+90+405*.5*.8);
 near(n.assetFxPnL,-324);near(n.cashFxPnL,-18);near(n.dividendCutEffect,-202.5);near(n.dividendFxEffect,-40.5);near(n.pricePnL,-80);
 near(n.componentReconciliationError,0);assert.equal(JSON.stringify(p),before);
 assert.throws(()=>stress(p,{currencyFxShocks:{RUB:1}}),/Base currency cannot/);
});
test('foreign-only positions: entire output unchanged; missing/stale/future FX fail closed',()=>{
 const p=portfolio();p.positions.shift();
 const scenarios=[{id:'FX',defaultFxShockPct:15,defaultPriceShockPct:3,defaultDividendCutPct:20}];
 assert.deepEqual(plain(M.stressPortfolio(p,scenarios)),plain(a.M.stressPortfolio(p,scenarios)));
 for(const rates of [[],[{...fx('USD',90),knownAt:'2025-01-02'}],[{...fx('USD',90),rateDate:'2024-12-01'}]]){
  assert.throws(()=>M.stressPortfolio({...p,fxRates:rates},scenarios),/FX rate/);
 }
});
test('fundamental ratios: independent statement fixture; zero, missing, negative denominator and publication cutoff',()=>{
 const row={periodEnd:'2023-12-31',publishedAt:'2024-03-01',standard:'IFRS',periodType:'FY',currency:'RUB',source:'fixture',
 revenue:1000,grossProfit:400,operatingProfit:200,netIncome:120,ebitda:250,assets:2000,equity:800,currentAssets:500,currentLiabilities:250,debt:600,cash:100,cfo:180,capex:60,interestExpense:40,shares:100,price:20,dividendPerShare:.6,inventory:100,taxExpense:30,pretaxIncome:150,investedCapital:1000,averageAssets:1500,averageEquity:600};
 const q=F.fundamentals([row],'2024-04-01')[0].metrics;
 const expected={marketCap:2000,netDebt:500,enterpriseValue:2500,freeCashFlow:120,grossMargin:.4,operatingMargin:.2,netMargin:.12,ebitdaMargin:.25,currentRatio:2,quickRatio:1.6,debtEquity:.75,interestCoverage:5,eps:1.2,bookPerShare:8,pb:2.5,dividendYield:.03,payout:.5,pe:2000/120,ps:2,evEbitda:10,fcfYield:.06,roaEnd:.06,roeEnd:.15,roaAvg:.08,roeAvg:.2,roic:.16};
 for(const [k,v] of Object.entries(expected))near(q[k],v);
 assert.equal(F.fundamentals([row],'2024-02-01').length,0);
 const qq=F.fundamentals([{...row,periodType:'Q',netIncome:-1,equity:0,inventory:null}],'2024-04-01')[0].metrics;
 assert.equal(qq.pe,null);assert.equal(qq.roeEnd,null);assert.equal(qq.quickRatio,null);assert.equal(qq.pb,null);
 assert.throws(()=>F.fundamentals([{...row,capex:-1}],'2024-04-01'),/Negative capex/);
});
test('XIRR analytical known returns across all four day-count conventions',()=>{
 const v=[{date:'2020-01-01',cash:-1000},{date:'2021-01-01',cash:1100}];
 for(const [dayCount,t] of [['ACT/365F',366/365],['ACT/360',366/360],['ACT/ACT-ISDA',1],['30E/360',1]]){
  const q=F.xirrAnalysis(v,{dayCount});assert.equal(q.status,'unique-root');near(q.rate,1.1**(1/t)-1,1e-8);assert.ok(q.roots[0].normalizedResidual<1e-8);
 }
 const loss=F.xirrAnalysis([{date:'2021-01-01',cash:-100},{date:'2022-01-01',cash:80}]);near(loss.rate,-.2);
});
test('XIRR same-day netting, scale invariance at normal monetary scale and ambiguous cashflows',()=>{
 const flows=[{date:'2021-01-01',cash:-100},{date:'2021-01-01',cash:-20},{date:'2022-01-01',cash:132}];
 near(F.xirrAnalysis(flows).rate,.1);
 near(F.xirrAnalysis(flows.map(x=>({...x,cash:x.cash*1000}))).rate,.1);
 const multiple=F.xirrAnalysis([{date:'2021-01-01',cash:-100},{date:'2022-01-01',cash:230},{date:'2023-01-01',cash:-132}]);
 assert.equal(multiple.status,'ambiguous-multiple-sign-changes');assert.equal(multiple.rate,null);
 assert.equal(multiple.rootCount,2);near(multiple.roots[0].rate,.1,1e-7);near(multiple.roots[1].rate,.2,1e-7);
 assert.equal(F.xirrAnalysis([{date:'2021-01-01',cash:100},{date:'2022-01-01',cash:110}]).rate,null);
});
test('TWR with deposit and withdrawal; independent compound and XIRR NPV',()=>{
 const v=[{date:'2021-01-01',value:100,flow:0},{date:'2021-04-01',value:130,flow:20},{date:'2021-07-01',value:143,flow:0},{date:'2022-01-01',value:123,flow:-20}];
 const x=F.performance(v);near(x.twr,.21);near(x.annualizedTwr,.21);near(x.returns[0].return,.1);near(x.returns[1].return,.1);near(x.returns[2].return,0);
 const npv=x.flows.reduce((s,q)=>s+q.cash/(1+x.xirr)**((Date.parse(q.date)-Date.parse(v[0].date))/86400000/365),0);near(npv,0,1e-7);
 assert.throws(()=>F.performance([{date:'2021-01-01',value:100,flow:0},{date:'2022-01-01',value:100,flow:100}]),/Nonpositive/);
});
test('historical risk: sample volatility, nearest-rank VaR, tail mean, drawdown and recovery',()=>{
 const returns=[-.1,.2,-.05,.01],q=M.risk(returns,{confidence:.75,annualPeriods:4});
 const mean=returns.reduce((x,y)=>x+y,0)/4,sd=Math.sqrt(returns.reduce((s,x)=>s+(x-mean)**2,0)/3);
 near(q.annualVolatility,sd*2);near(q.sharpe,mean/sd*2);near(q.historicalVaR,.05);near(q.historicalES,.075);near(q.maxDrawdown,.1);
 const v=[100,90,108,102.6,103.626].map((value,i)=>({date:'2025-01-0'+(i+1),value,flow:0}));
 const r=M.riskPath(v,{confidence:.75,minObservations:4});near(r.maxDrawdown,.1);near(r.historicalVaR,.05);near(r.historicalES,.075);
 assert.equal(r.maxDrawdownPeakDate,'2025-01-01');assert.equal(r.maxDrawdownTroughDate,'2025-01-02');assert.equal(r.maxDrawdownRecoveryDate,'2025-01-03');assert.equal(r.quality.tailAdequate,false);
});
test('foreign currency ledger analytical stress with cash, security and fees',()=>{
 const p=[{id:'A',date:asOf,type:'DEPOSIT',currency:'RUB',amount:10000},{id:'B',date:asOf,type:'FX',currency:'RUB',amount:9000,toCurrency:'USD',toAmount:100},{id:'C',date:asOf,type:'BUY',currency:'USD',ticker:'BBB',quantity:5,price:10,fee:1}];
 const q=M.stress(p,{date:asOf,prices:{'USD:BBB':12},fx:{USD:90}},'RUB',{prices:{'USD:BBB':-.2},fx:{USD:.1}});
 near(q.before,1000+(49+60)*90);near(q.after,1000+(49+48)*99);
});
test('unchanged script set and financial engine, only portfolio script changes',()=>{
 const re=/<script\b[^>]*>[\s\S]*?<\/script\s*>/gi,aa=a.h.match(re),bb=b.h.match(re);
 assert.equal(aa.length,bb.length);const diff=aa.filter((x,i)=>x!==bb[i]);assert.equal(diff.length,1);
 assert.ok(diff[0].startsWith('<script id="sf4-portfolio-source">'));
 const old=a.h.match(/<script id="sf4-portfolio-source">([\s\S]*?)<\/script>/)[1],next=b.h.match(/<script id="sf4-portfolio-source">([\s\S]*?)<\/script>/)[1];
 assert.equal(next,old.replace('const xs=Object.hasOwn(maps.currencyFxShocks,p.currency)?maps.currencyFxShocks[p.currency]:fxShock;','const xs=p.currency===base?0:(Object.hasOwn(maps.currencyFxShocks,p.currency)?maps.currencyFxShocks[p.currency]:fxShock);'));
});
