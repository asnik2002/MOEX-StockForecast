/* Stage 65.11: RUB cash-dividend research. No quotes or payments fabricated. */
(function(root){'use strict';
const finite=(x,min,max)=>typeof x==='number'&&Number.isFinite(x)&&x>=min&&x<=max, day=x=>typeof x==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&Number.isFinite(Date.parse(x))&&new Date(x+'T00:00:00Z').toISOString().slice(0,10)===x;
function requireNum(x,min,max,label){if(!finite(x,min,max))throw Error('Invalid '+label);return x}
function text(x,label){if(typeof x!=='string'||!x.trim()||x.length>180||/[\x00-\x1f]/.test(x))throw Error('Invalid '+label);return x.trim()}
const ticker=x=>typeof x==='string'&&/^[A-Z0-9.]{1,20}$/.test(x);
function tax(gross,opts={}){requireNum(gross,0,1e15,'gross');let prior=requireNum(opts.prior??0,0,1e15,'prior dividends');if(opts.mode==='flat')return gross*requireNum(opts.rate??13,0,100,'tax rate')/100;if(opts.mode!==undefined&&opts.mode!=='resident')throw Error('Invalid tax mode');const below=Math.min(gross,Math.max(0,2400000-prior));return below*.13+(gross-below)*.15}
function anniversary(d,offset){let y=+d.slice(0,4)+offset,m=+d.slice(5,7),n=+d.slice(8,10),last=new Date(Date.UTC(y,m,0)).getUTCDate();return String(y).padStart(4,'0')+'-'+String(m).padStart(2,'0')+'-'+String(Math.min(n,last)).padStart(2,'0')}
// Explicit effective-date split ratios: new shares / old shares. No inferred actions.
function splitHistory(rows,asOf,splits=[]){if(!day(asOf)||!Array.isArray(rows)||!Array.isArray(splits)||splits.length>1000||rows.length>10000)throw Error('Invalid split history');let seen=new Set();for(const a of splits){if(!a||!day(a.date)||seen.has(a.date)||!finite(a.ratio,1e-6,1e6)||typeof a.source!=='string'||!a.source.trim()||!day(a.knownDate)||a.knownDate>a.date)throw Error('Invalid split evidence');seen.add(a.date)}return rows.map(r=>{if(!r||!day(r.registryclosedate)||!finite(r.value,0,1e8))throw Error('Invalid dividend row');if(r.splitAdjustment!==undefined)throw Error('Already adjusted dividend row');let factor=1;for(const a of splits)if(a.date>r.registryclosedate&&a.date<=asOf&&a.knownDate<=asOf)factor*=a.ratio;let value=r.value/factor;if(!finite(value,0,1e8)||!Number.isFinite(factor)||factor<=0)throw Error('Split adjustment overflow');return {...r,value,splitAdjustment:{asOf,factor,originalValue:r.value}}})}
// Calendar must contain all trading sessions and their actual settlement dates.
function lastEligibleTrade(recordDate,sessions){if(!day(recordDate)||!Array.isArray(sessions)||sessions.length>10000)throw Error('Invalid settlement calendar');let seen=new Set(),eligible=[];for(const s of sessions){if(!s||!day(s.tradeDate)||!day(s.settlementDate)||s.settlementDate<s.tradeDate||seen.has(s.tradeDate))throw Error('Invalid settlement session');seen.add(s.tradeDate);if(s.settlementDate<=recordDate)eligible.push(s.tradeDate)}return eligible.sort().at(-1)??null}
function entitlement(recordDate,calendar){if(!day(recordDate)||!calendar||!day(calendar.from)||!day(calendar.through)||calendar.from>recordDate||calendar.through<recordDate)throw Error('Complete sourced settlement calendar required');const clean=validateSettlementCalendar(calendar),sessions=clean.sessions,last=lastEligibleTrade(recordDate,sessions);if(!last||!sessions.some(s=>s.tradeDate>last&&s.settlementDate>recordDate))return {status:'insufficient',lastTrade:null,provenance:clean.provenance};return {status:'calendar-estimate',lastTrade:last,source:clean.source,provenance:clean.provenance};}
function history(rows,asOf,splits=[]){rows=splitHistory(rows,asOf,splits);if(!day(asOf)||!Array.isArray(rows)||rows.length>10000)throw Error('Invalid dividend history');let seen=new Set(),past=[],future=[];for(let r of rows){let date=r.registryclosedate,amount=r.value,currency=r.currencyid;if(!day(date)||!finite(amount,0,1e8)||!['RUB','SUR'].includes(currency))throw Error('Invalid or non-RUB ISS dividend row');let k=date+'|'+amount;if(seen.has(k))throw Error('Ambiguous duplicate ISS dividend row');seen.add(k);(date<=asOf?past:future).push({date,amount});}let start=anniversary(asOf,-1),ttm=past.filter(r=>r.date>start).reduce((s,r)=>s+r.amount,0);let y=+asOf.slice(0,4),years=Array.from({length:10},(_,i)=>y-10+i).map(year=>({year,total:past.filter(r=>r.date.startsWith(String(year))).reduce((s,r)=>s+r.amount,0)}));return {ttm,years,positiveYears:years.filter(x=>x.total>0).length,past,future};}
// Unknown history coverage is not evidence of zero payments. Growth is only
// calculated between consecutive, explicitly covered, positive full years.
function dividendQuality(rows,asOf,splits=[],coverage=null){
 const h=history(rows,asOf,splits), y=+asOf.slice(0,4);
 if(coverage!==null&&(!coverage||!day(coverage.from)||!day(coverage.through)||coverage.from>coverage.through||coverage.through>asOf||typeof coverage.source!=='string'||!coverage.source.trim()))throw Error('Invalid history coverage');
 const years=h.years.map(r=>({...r,covered:!!coverage&&coverage.from<=r.year+'-01-01'&&coverage.through>=r.year+'-12-31'}));
 const known=years.filter(r=>r.covered), positive=known.filter(r=>r.total>0), growth=[];
 for(let i=1;i<years.length;i++){let a=years[i-1],b=years[i];if(a.covered&&b.covered&&a.total>0)growth.push({year:b.year,rate:b.total/a.total-1});}
 const last=years.at(-1);let streak=0;for(let i=years.length-1;i>=0&&years[i].covered&&years[i].total>0;i--)streak++;
 return {years,coveredYears:known.length,positiveYears:positive.length,paymentFrequency:known.length?positive.length/known.length:null,consecutivePositiveYears:last.covered?streak:null,growth,latestGrowth:growth.at(-1)?.year===y-1?growth.at(-1).rate:null,source:coverage?.source??null,coverage:coverage?{from:coverage.from,through:coverage.through,source:coverage.source,verified:false}:null,provenance:{status:'unverified',verified:false,reason:'User-declared coverage/source; no independent issuer or exchange confirmation'}};
}
// Total-return index using explicit ex-dates. Prices remain unadjusted; on a split
// date the previous close is converted to the post-split share basis. Dividend
// cash is added only on its ex-date. All evidence remains explicitly unverified.
function totalReturn(rows,dividends,opts={}){
 const asOf=opts.asOf,splits=opts.splits??[];
 if(!day(asOf)||!Array.isArray(rows)||rows.length<2||rows.length>20000||!Array.isArray(dividends)||dividends.length>5000||!Array.isArray(splits)||splits.length>1000)throw Error('Invalid total-return input');
 const bars=rows.map(r=>{if(!r||!day(r.date)||r.date>asOf||!finite(r.close,1e-8,1e12))throw Error('Invalid price row');return {date:r.date,close:r.close}}).sort((a,b)=>a.date.localeCompare(b.date));
 for(let i=1;i<bars.length;i++)if(bars[i].date===bars[i-1].date)throw Error('Duplicate price date');
 const actionDates=new Set(),actions=splits.map(a=>{if(!a||!day(a.date)||a.date>asOf||actionDates.has(a.date)||!finite(a.ratio,1e-6,1e6)||!day(a.knownDate)||a.knownDate>a.date||typeof a.source!=='string'||!a.source.trim())throw Error('Invalid split action');actionDates.add(a.date);return a}).sort((a,b)=>a.date.localeCompare(b.date));
 const cashByDate=new Map(),eventKeys=new Set();
 for(const d of dividends){if(!d||!day(d.exDate)||d.exDate>asOf||!finite(d.amount,0,1e8)||!['RUB','SUR'].includes(d.currency)||!day(d.knownDate)||d.knownDate>d.exDate||typeof d.source!=='string'||!d.source.trim())throw Error('Invalid dividend evidence or future-known event');const key=d.exDate+'|'+d.amount+'|'+d.currency;if(eventKeys.has(key))throw Error('Duplicate dividend event');eventKeys.add(key);cashByDate.set(d.exDate,(cashByDate.get(d.exDate)||0)+d.amount)}
 const dates=new Set(bars.map(x=>x.date));for(const d of cashByDate.keys())if(!dates.has(d))throw Error('Dividend ex-date has no matching price session');for(const a of actions)if(!dates.has(a.date))throw Error('Split date has no matching price session');
 if(cashByDate.has(bars[0].date)||actionDates.has(bars[0].date))throw Error('Event on base date requires preceding price session');
 let index=100,priceIndex=100;const observations=[{date:bars[0].date,close:bars[0].close,periodReturn:null,priceReturn:null,totalReturnIndex:index,priceIndex}];
 for(let i=1;i<bars.length;i++){const prev=bars[i-1],cur=bars[i];let ratio=1;for(const a of actions)if(a.date===cur.date)ratio*=a.ratio;const comparablePrev=prev.close/ratio,dividend=cashByDate.get(cur.date)||0;const pr=cur.close/comparablePrev-1,tr=(cur.close+dividend)/comparablePrev-1;if(!Number.isFinite(tr)||!Number.isFinite(pr)||tr< -1||!Number.isFinite(index*(1+tr)))throw Error('Total-return calculation overflow');priceIndex*=1+pr;index*=1+tr;observations.push({date:cur.date,close:cur.close,splitRatio:ratio,dividendPerShare:dividend,periodReturn:tr,priceReturn:pr,totalReturnIndex:index,priceIndex});}
 return {asOf,baseDate:bars[0].date,observations,totalReturnIndex:index,priceIndex,priceReturn:priceIndex/100-1,totalReturn:index/100-1,dividendEvents:cashByDate.size,splitEvents:actions.length,provenance:{status:'unverified',verified:false,reason:'User-supplied prices and corporate-action evidence; no independent issuer/exchange confirmation'}};
}
// Attach a buy-and-hold total-return benchmark to an existing strategy backtest.
// Strategy equity remains unchanged: this is a comparator, not a rewrite of fills.
function compareBacktestBenchmark(backtest,rows,dividends,opts={}){
 if(!backtest||typeof backtest!=='object'||!finite(backtest.initialCapital,0.01,1e12)||!finite(backtest.finalEquity,0,1e15)||!day(backtest.startDate)||!day(backtest.endDate)||backtest.startDate>backtest.endDate)throw Error('Invalid backtest result');
 if(!Array.isArray(rows))throw Error('Invalid benchmark prices');
 const window=rows.filter(r=>r&&day(r.date)&&r.date>=backtest.startDate&&r.date<=backtest.endDate).slice().sort((a,b)=>a.date.localeCompare(b.date));
 if(window.length<2||window[0].date!==backtest.startDate||window.at(-1).date!==backtest.endDate)throw Error('Benchmark history must cover the complete backtest period');
 const benchmark=returnComparison(window,dividends,{...opts,asOf:opts.asOf||backtest.endDate});
 const strategyReturn=backtest.finalEquity/backtest.initialCapital-1;
 const benchmarkEquity=backtest.initialCapital*(1+benchmark.totalReturn);
 return {period:{from:backtest.startDate,through:backtest.endDate},strategy:{id:backtest.strategyId||backtest.strategy||null,return:strategyReturn,returnPct:strategyReturn*100,finalEquity:backtest.finalEquity},benchmark:{priceReturn:benchmark.priceReturn,totalReturn:benchmark.totalReturn,priceReturnPct:benchmark.priceReturn*100,totalReturnPct:benchmark.totalReturn*100,finalEquity:benchmarkEquity,maxDrawdown:benchmark.maxDrawdown,priceMaxDrawdown:benchmark.priceMaxDrawdown},excessReturn:strategyReturn-benchmark.totalReturn,excessReturnPct:(strategyReturn-benchmark.totalReturn)*100,beatsTotalReturnBenchmark:strategyReturn>benchmark.totalReturn,assumptions:{benchmark:'buy-and-hold total-return index; gross dividends reinvested on ex-date; no tax/fees',strategy:'existing backtest result including its configured fees/slippage',alignment:'exact start/end dates required',provenance:benchmark.provenance}};
}

function prepareSavedBacktest(run,historyRows){
 if(!run||typeof run!=='object'||Array.isArray(run))throw Error('Invalid saved Backtesting run');
 const r=run.result&&typeof run.result==='object'?{...run,...run.result}:run;
 const tickerValue=String(r.ticker||r.symbol||'').toUpperCase();
 if(!ticker(tickerValue))throw Error('Saved run has no valid ticker');
 if(!Array.isArray(historyRows)||historyRows.length<2||historyRows.length>10000)throw Error('Imported price history is unavailable');
 const equity=Array.isArray(r.equity)?r.equity:[];
 const startDate=r.startDate||equity[0]?.date,endDate=r.endDate||equity.at(-1)?.date;
 if(!day(startDate)||!day(endDate)||startDate>=endDate)throw Error('Saved run has invalid period');
 const initialCapital=r.initialCapital,finalEquity=r.finalEquity;
 requireNum(initialCapital,0.01,1e15,'saved initial capital');requireNum(finalEquity,0,1e15,'saved final equity');
 const seen=new Set(),rows=[];
 for(const x of historyRows){if(!x||!day(x.date)||!finite(x.close,0.000001,1e12))continue;if(x.date<startDate||x.date>endDate)continue;if(seen.has(x.date))throw Error('Imported history contains duplicate dates');seen.add(x.date);rows.push({date:x.date,close:x.close})}
 rows.sort((a,b)=>a.date.localeCompare(b.date));
 if(rows.length<2||rows[0].date!==startDate||rows.at(-1).date!==endDate)throw Error('Imported history must exactly cover the saved backtest period');
 if(equity.length&& (equity[0]?.date!==startDate||equity.at(-1)?.date!==endDate))throw Error('Saved equity dates do not match saved period');
 return {backtest:{id:r.id||null,ticker:tickerValue,strategyId:r.strategyId||r.strategy||null,initialCapital,finalEquity,startDate,endDate},prices:{ticker:tickerValue,rows},source:{kind:'saved-backtest',runId:r.id||null,history:'locally imported OHLC; exact period coverage',verified:false}};
}

function normalize(raw,o){if(!Array.isArray(raw)||!raw.length||raw.length>100)throw Error('1–100 candidates required');const seen=new Set(),groups=new Map(),end=anniversary(o.asOf,1);return raw.map(a=>{if(!a||!ticker(a.ticker)||seen.has(a.ticker))throw Error('Invalid or duplicate ticker');seen.add(a.ticker);let issuer=text(a.issuer,'issuer'),sector=text(a.sector,'sector');if(groups.has(issuer)&&groups.get(issuer)!==sector)throw Error('One issuer must have one sector');groups.set(issuer,sector);let price=requireNum(a.price,.01,1e8,'price '+a.ticker),lot=requireNum(a.lot,1,1e6,'lot '+a.ticker);if(!Number.isInteger(lot))throw Error('Whole lot size required');let dps=requireNum(a.dps,0,1e8,'annual DPS '+a.ticker),cut=requireNum(a.cut??o.cut,0,100,'stress cut'),status=a.status;if(!['estimate','historical','approved','demo'].includes(status))throw Error('Invalid payout status '+a.ticker);if(!day(a.priceDate)||a.priceDate>o.asOf)throw Error('Invalid price date '+a.ticker);if(!day(a.dataDate)||a.dataDate>o.asOf)throw Error('Invalid data date '+a.ticker);let source=text(a.source,'source'),years=a.positiveYears??null;if(years!==null&&(!Number.isInteger(years)||years<0||years>10))throw Error('Invalid positive years');let events=a.events??[];if(!Array.isArray(events)||events.length>120)throw Error('Invalid events');let dates=new Set();events=events.map(e=>{if(!day(e.date)||e.date<=o.asOf||e.date>end||dates.has(e.date))throw Error('Invalid/duplicate payment date');dates.add(e.date);return {date:e.date,amount:requireNum(e.amount,0,1e8,'event amount')}});if(events.reduce((s,e)=>s+e.amount,0)>dps+1e-8)throw Error('Dated payouts exceed annual DPS');let baseCost=Math.ceil(price*lot*100-1e-7),fee=Math.ceil(baseCost*o.fee/100-1e-7),cost=baseCost+fee;if(!Number.isSafeInteger(cost)||cost<=0)throw Error('Lot cost overflow');let payout=dps*lot,stress=payout*(1-cut/100),value=o.objective==='stress'?stress:payout;return{ticker:a.ticker,issuer,sector,price,lot,dps,cut,status,source,priceDate:a.priceDate,dataDate:a.dataDate,positiveYears:years,events,baseCost,fee,cost,payout,stress,value}})}
function optimize(raw,opts={}){
 const o={
  asOf:opts.asOf,budget:requireNum(opts.budget,1,1e10,'budget'),
  reserve:requireNum(opts.reserve??0,0,100,'reserve'),
  issuerCap:requireNum(opts.issuerCap??20,.01,100,'issuer cap'),
  sectorCap:requireNum(opts.sectorCap??40,.01,100,'sector cap'),
  perPositionCapPct:requireNum(opts.perPositionCapPct??100,.01,100,'per-position cap'),
  minIssuerCount:requireNum(opts.minIssuerCount??0,0,100,'minimum issuer count'),
  minSectorCount:requireNum(opts.minSectorCount??0,0,100,'minimum sector count'),
  minPositions:requireNum(opts.minPositions??0,0,100,'minimum positions'),
  maxPositions:requireNum(opts.maxPositions??100,1,100,'maximum positions'),
  fee:requireNum(opts.fee??.1,0,10,'fee'),cut:requireNum(opts.cut??30,0,100,'stress cut'),
  minYears:requireNum(opts.minYears??0,0,10,'min years'),objective:opts.objective??'income',
  approvedOnly:opts.approvedOnly===true,tax:opts.tax??{},maxAge:requireNum(opts.maxAge??30,0,36500,'price age')
 };
 if(!day(o.asOf)||!['income','stress'].includes(o.objective)||!Number.isInteger(o.minYears)||
    ![o.minIssuerCount,o.minSectorCount,o.minPositions,o.maxPositions].every(Number.isInteger)||
    o.minPositions>o.maxPositions)throw Error('Invalid options or position-count constraints');
 tax(0,o.tax);
 const all=normalize(raw,o);
 if(all.some(a=>a.status==='demo')&&!all.every(a=>a.status==='demo'))throw Error('Demo and non-demo rows cannot be mixed');
 const B=Math.floor(o.budget*100),spend=Math.floor(B*(100-o.reserve)/100+1e-7),
  I=Math.floor(B*o.issuerCap/100+1e-7),S=Math.floor(B*o.sectorCap/100+1e-7),
  P=Math.floor(B*o.perPositionCapPct/100+1e-7),excluded=[];
 let a=all.filter(x=>{
  let why=x.value<=0?'zero objective':o.approvedOnly&&x.status!=='approved'?'not approved':
   o.minYears>0&&(x.positiveYears===null||x.positiveYears<o.minYears)?'history criterion':
   (Date.parse(o.asOf)-Date.parse(x.priceDate))/864e5>o.maxAge?'stale price':
   x.cost>Math.min(spend,I,S,P)?'lot exceeds budget/issuer/sector/position limit':null;
  if(why)excluded.push({ticker:x.ticker,reason:why});return !why;
 }).sort((x,y)=>y.value/y.cost-x.value/x.cost||x.ticker.localeCompare(y.ticker));
 const n=a.length,availableIssuers=new Set(a.map(x=>x.issuer)).size,availableSectors=new Set(a.map(x=>x.sector)).size;
 if(o.minIssuerCount>availableIssuers||o.minSectorCount>availableSectors||o.minPositions>n)
  throw Error('Minimum issuer/sector/position constraints exceed eligible candidate universe');
 const counts=Array(n).fill(0),best=Array(n).fill(0),ig=new Map(),sg=new Map();
 let bestValue=-Infinity,nodes=0,exhausted=true;
 const constrained=o.minIssuerCount>0||o.minSectorCount>0||o.minPositions>0||o.perPositionCapPct<100||o.maxPositions<n;
 const avail=(x,b)=>Math.max(0,Math.min(b,I-(ig.get(x.issuer)||0),S-(sg.get(x.sector)||0),P));
 function change(x,k){ig.set(x.issuer,(ig.get(x.issuer)||0)+k*x.cost);sg.set(x.sector,(sg.get(x.sector)||0)+k*x.cost)}
 function bound(start,b){let g=new Map(ig),sec=new Map(sg),v=0;for(let j=start;j<n&&b>0;j++){let x=a[j],c=Math.max(0,Math.min(b,I-(g.get(x.issuer)||0),S-(sec.get(x.sector)||0),P));v+=c*x.value/x.cost;b-=c;g.set(x.issuer,(g.get(x.issuer)||0)+c);sec.set(x.sector,(sec.get(x.sector)||0)+c)}return v}
 const upper=bound(0,spend);
 let left=spend,greedyValue=0;
 if(!constrained){
  for(let j=0;j<n;j++){let x=a[j],k=Math.floor(avail(x,left)/x.cost);best[j]=k;change(x,k);left-=k*x.cost;greedyValue+=k*x.value}
  bestValue=greedyValue;ig.clear();sg.clear();
 }
 const selectedIssuers=new Map(),selectedSectors=new Map();let selectedPositions=0;
 function mark(x,delta){
  selectedPositions+=delta;
  for(const [m,key] of [[selectedIssuers,x.issuer],[selectedSectors,x.sector]]){const v=(m.get(key)||0)+delta;if(v>0)m.set(key,v);else m.delete(key)}
 }
 const meets=()=>selectedPositions>=o.minPositions&&selectedPositions<=o.maxPositions&&selectedIssuers.size>=o.minIssuerCount&&selectedSectors.size>=o.minSectorCount;
 function canStillMeet(j){
  if(selectedPositions>o.maxPositions)return false;
  if(selectedPositions+Math.min(o.maxPositions-selectedPositions,n-j)<o.minPositions)return false;
  const issuers=new Set(selectedIssuers.keys()),sectors=new Set(selectedSectors.keys());
  for(let k=j;k<n;k++){issuers.add(a[k].issuer);sectors.add(a[k].sector)}
  return issuers.size>=o.minIssuerCount&&sectors.size>=o.minSectorCount;
 }
 const nodeLimit=constrained?150000:60000;
 function dfs(j,b,val){
  if(++nodes>nodeLimit){exhausted=false;return}
  if(meets()&&val>bestValue+1e-8){bestValue=val;for(let z=0;z<n;z++)best[z]=counts[z]}
  if(j===n||!canStillMeet(j))return;
  if(Number.isFinite(bestValue)&&val+bound(j,b)<=bestValue+1e-8)return;
  const x=a[j];let m=Math.floor(avail(x,b)/x.cost);
  if(selectedPositions>=o.maxPositions)m=0;
  for(let k=m;k>=0&&exhausted;k--){
   counts[j]=k;if(k>0)mark(x,1);change(x,k);
   dfs(j+1,b-k*x.cost,val+k*x.value);
   change(x,-k);if(k>0)mark(x,-1);counts[j]=0;
  }
 }
 if(constrained){dfs(0,spend,0);if(!Number.isFinite(bestValue))throw Error(exhausted?'No feasible portfolio satisfies minimum issuer/sector/position constraints':'Constraint search budget exhausted before a feasible portfolio was found');}
 else if(n<=18&&upper-bestValue>1e-8&&a.every(x=>Math.min(spend,I,S,P)/x.cost<=1500))dfs(0,spend,0);
 else if(upper-bestValue>1e-8)exhausted=false;
 const positions=a.flatMap((x,i)=>best[i]?[{...x,lots:best[i],shares:best[i]*x.lot,invested:best[i]*x.baseCost/100,commission:best[i]*x.fee/100,gross:best[i]*x.payout,stressGross:best[i]*x.stress}]:[]),
  sum=k=>positions.reduce((s,p)=>s+p[k],0),invested=sum('invested'),commission=sum('commission'),gross=sum('gross'),stressGross=sum('stressGross'),
  net=gross-tax(gross,o.tax),stressNet=stressGross-tax(stressGross,o.tax),calendar=new Map();
 for(const p of positions)for(const e of p.events){const month=e.date.slice(0,7);calendar.set(month,(calendar.get(month)||0)+p.shares*e.amount)}
 const dated=[...calendar.values()].reduce((s,x)=>s+x,0);
 if(!Number.isFinite(bestValue))bestValue=0;
 return {options:o,positions,excluded,invested,commission,cash:Math.max(0,B/100-invested-commission),gross,net,netAfterFee:net-commission,stressGross,stressNet,
  yieldOnBudget:net/o.budget*100,yieldOnInvested:invested?net/invested*100:0,averageMonthly:net/12,
  calendar:[...calendar].sort().map(([month,gross])=>({month,gross})),undatedGross:Math.max(0,gross-dated),
  method:exhausted?'exact':'bounded feasible',objectiveValue:bestValue,upperBound:exhausted?bestValue:Math.max(bestValue,upper),
  gap:exhausted||!upper?0:Math.max(0,(upper-bestValue)/upper*100),nodes,demo:all.every(x=>x.status==='demo'),
  constraints:{minIssuerCount:o.minIssuerCount,minSectorCount:o.minSectorCount,minPositions:o.minPositions,maxPositions:o.maxPositions,perPositionCapPct:o.perPositionCapPct,satisfied:positions.length>=o.minPositions&&positions.length<=o.maxPositions&&new Set(positions.map(x=>x.issuer)).size>=o.minIssuerCount&&new Set(positions.map(x=>x.sector)).size>=o.minSectorCount&&positions.every(x=>(x.invested+x.commission)/o.budget*100<=o.perPositionCapPct+1e-8)}};
}
// DIV-05.2/05.3: portfolio concentration diagnostics and dividend-cut/cancellation stress.
// This is a deterministic scenario engine, not a statistical VaR or price-drawdown model.
function analyzePortfolioRisk(result){
 if(!result||!Array.isArray(result.positions)||!result.options||!finite(result.options.budget,1,1e10))throw Error('Valid optimized portfolio required');
 const budget=result.options.budget,issuer=new Map(),sector=new Map();let invested=0,fees=0,gross=0;
 for(const p of result.positions){
  if(!p||typeof p.ticker!=='string'||typeof p.issuer!=='string'||typeof p.sector!=='string'||!finite(p.invested,0,1e15)||!finite(p.commission,0,1e15)||!finite(p.gross,0,1e15))throw Error('Invalid optimized position');
  const cost=p.invested+p.commission;invested+=cost;fees+=p.commission;gross+=p.gross;
  issuer.set(p.issuer,(issuer.get(p.issuer)||0)+cost);sector.set(p.sector,(sector.get(p.sector)||0)+cost);
 }
 const rows=m=>[...m].map(([name,value])=>({name,amount:value,weightPct:value/budget*100})).sort((a,b)=>b.amount-a.amount||a.name.localeCompare(b.name));
 const issuerRows=rows(issuer),sectorRows=rows(sector),hhi=m=>rows(m).reduce((a,x)=>a+(x.amount/Math.max(invested,1e-12))**2,0)*10000;
 const issuerMax=issuerRows[0]?.weightPct??0,sectorMax=sectorRows[0]?.weightPct??0;
 const maxPositionWeightPct=result.positions.reduce((m,p)=>Math.max(m,(p.invested+p.commission)/budget*100),0);
 const c=result.options,minimumIssuerCountMet=issuer.size>=(c.minIssuerCount??0),minimumSectorCountMet=sector.size>=(c.minSectorCount??0),
  minimumPositionsMet=result.positions.length>=(c.minPositions??0),maximumPositionsMet=result.positions.length<=(c.maxPositions??100),
  positionCapBreached=maxPositionWeightPct>(c.perPositionCapPct??100)+1e-8;
 const constraintBreaches=[];if(issuerMax>(c.issuerCap??100)+1e-8)constraintBreaches.push('issuer-cap');if(sectorMax>(c.sectorCap??100)+1e-8)constraintBreaches.push('sector-cap');if(positionCapBreached)constraintBreaches.push('position-cap');if(!minimumIssuerCountMet)constraintBreaches.push('minimum-issuers');if(!minimumSectorCountMet)constraintBreaches.push('minimum-sectors');if(!minimumPositionsMet)constraintBreaches.push('minimum-positions');if(!maximumPositionsMet)constraintBreaches.push('maximum-positions');
 return {budget,invested,fees,gross,unusedCash:Math.max(0,budget-invested),cashWeightPct:Math.max(0,budget-invested)/budget*100,issuerExposure:issuerRows,sectorExposure:sectorRows,issuerHHI:hhi(issuer),sectorHHI:hhi(sector),maxIssuerWeightPct:issuerMax,maxSectorWeightPct:sectorMax,maxPositionWeightPct,issuerCapPct:c.issuerCap,sectorCapPct:c.sectorCap,issuerCapBreached:issuerMax>c.issuerCap+1e-8,sectorCapBreached:sectorMax>c.sectorCap+1e-8,positionCapBreached,minimumIssuerCountMet,minimumSectorCountMet,minimumPositionsMet,maximumPositionsMet,constraintBreaches,positionCount:result.positions.length,issuerCount:issuer.size,sectorCount:sector.size,method:'Concentration diagnostics on invested capital plus purchase commission; HHI uses invested weights. Does not estimate covariance, price volatility, liquidity or maximum drawdown.'};
}
function stressDividendPortfolio(result,scenarios,opts={}){
 if(!result||!Array.isArray(result.positions)||!result.options||!finite(result.options.budget,1,1e10))throw Error('Valid optimized portfolio required');
 if(!Array.isArray(scenarios)||scenarios.length<1||scenarios.length>20)throw Error('1–20 stress scenarios required');
 const ids=new Set(),taxOptions=opts.tax??result.options.tax??{};tax(0,taxOptions);
 let totalCommission=0;for(const p of result.positions){if(!finite(p.gross,0,1e15)||!finite(p.commission,0,1e15))throw Error('Invalid portfolio position');totalCommission+=p.commission}
 const rows=scenarios.map(sc=>{
  if(!sc||typeof sc!=='object'||Array.isArray(sc)||typeof sc.id!=='string'||!/^[A-Za-z0-9._:-]{1,80}$/.test(sc.id)||ids.has(sc.id))throw Error('Invalid or duplicate stress scenario ID');ids.add(sc.id);
  const cut=requireNum(sc.defaultCutPct??0,0,100,'default dividend cut');
  const cancelledTickers=sc.cancelledTickers??[],cancelledIssuers=sc.cancelledIssuers??[],cancelledSectors=sc.cancelledSectors??[];
  for(const [arr,label] of [[cancelledTickers,'cancelled tickers'],[cancelledIssuers,'cancelled issuers'],[cancelledSectors,'cancelled sectors']])if(!Array.isArray(arr)||arr.length>100||arr.some(x=>typeof x!=='string'||!x.trim()||x.length>180)||new Set(arr).size!==arr.length)throw Error('Invalid '+label);
  const tickerCuts=sc.tickerCuts??{};if(!tickerCuts||typeof tickerCuts!=='object'||Array.isArray(tickerCuts)||Object.keys(tickerCuts).length>100)throw Error('Invalid ticker cuts');
  for(const [key,value] of Object.entries(tickerCuts)){if(!ticker(key)||!finite(value,0,100))throw Error('Invalid ticker-specific cut')}
  let gross=0,affected=[];
  for(const p of result.positions){const cancelled=cancelledTickers.includes(p.ticker)||cancelledIssuers.includes(p.issuer)||cancelledSectors.includes(p.sector);const pct=cancelled?100:(Object.hasOwn(tickerCuts,p.ticker)?tickerCuts[p.ticker]:cut);const amount=p.gross*(1-pct/100);gross+=amount;affected.push({ticker:p.ticker,cutPct:pct,cancelled,baselineGross:p.gross,scenarioGross:amount})}
  const taxAmount=tax(gross,taxOptions),netAfterFees=gross-taxAmount-totalCommission;
  if(!Number.isFinite(netAfterFees))throw Error('Stress result overflow');
  return {id:sc.id,label:typeof sc.label==='string'?text(sc.label,'scenario label'):sc.id,defaultCutPct:cut,cancelledTickers:cancelledTickers.slice(),cancelledIssuers:cancelledIssuers.slice(),cancelledSectors:cancelledSectors.slice(),grossDividends:gross,tax:taxAmount,fees:totalCommission,netAfterFees,netYieldOnBudgetPct:netAfterFees/result.options.budget*100,deltaVsBaseline:netAfterFees-(result.netAfterFee??(result.net-totalCommission)),deltaPctPoints:netAfterFees/result.options.budget*100-((result.netAfterFee??(result.net-totalCommission))/result.options.budget*100),affected};
 });
 return {currency:'RUB',asOf:result.options.asOf,scenarioCount:rows.length,baseline:{grossDividends:result.gross,netAfterFees:result.netAfterFee,netYieldOnBudgetPct:result.yieldOnBudget},scenarios:rows,provenance:'User-entered candidate data and deterministic stress assumptions; not issuer guidance or a probability forecast.',scope:'Dividend cash-flow shock only. Share-price losses, covariance, liquidity, FX, changing tax residency and legal tax treatment are not modelled.'};
}
// DIV-05.6: combined deterministic market-price and dividend cash-flow shocks.
function normalizeStressScenario(sc,seen){
 if(!sc||typeof sc!=='object'||Array.isArray(sc)||typeof sc.id!=='string'||!/^[A-Za-z0-9._:-]{1,80}$/.test(sc.id)||seen.has(sc.id))throw Error('Invalid or duplicate stress scenario ID');
 seen.add(sc.id);const arrays={};
 for(const [key,label] of [['cancelledTickers','cancelled tickers'],['cancelledIssuers','cancelled issuers'],['cancelledSectors','cancelled sectors']]){const a=sc[key]??[];if(!Array.isArray(a)||a.length>100||a.some(x=>typeof x!=='string'||!x.trim()||x.length>180)||new Set(a).size!==a.length)throw Error('Invalid '+label);arrays[key]=a.slice()}
 const maps={};for(const [key,check,label] of [['tickerCuts',ticker,'ticker cuts'],['tickerPriceShocks',ticker,'ticker price shocks'],['sectorPriceShocks',x=>typeof x==='string'&&!!x.trim()&&x.length<=180,'sector price shocks']]){const a=sc[key]??{};if(!a||typeof a!=='object'||Array.isArray(a)||Object.keys(a).length>100)throw Error('Invalid '+label);const out={};for(const [k,v] of Object.entries(a)){if(!check(k)||!finite(v,key==='tickerCuts'?0:-100,key==='tickerCuts'?100:1000))throw Error('Invalid '+label);out[k]=v}maps[key]=out}
 return {id:sc.id,label:sc.label===undefined?sc.id:text(sc.label,'scenario label'),defaultCutPct:requireNum(sc.defaultCutPct??0,0,100,'default dividend cut'),...arrays,...maps,priceShockPct:requireNum(sc.priceShockPct??0,-100,1000,'price shock')};
}
function normalizeStressScenarios(scenarios){if(!Array.isArray(scenarios)||scenarios.length<1||scenarios.length>20)throw Error('1–20 stress scenarios required');const seen=new Set();return scenarios.map(x=>normalizeStressScenario(x,seen))}
function stressPortfolioCombined(result,scenarios,opts={}){
 if(!result||!Array.isArray(result.positions)||!result.options||!finite(result.options.budget,1,1e10)||!finite(result.cash,0,1e15))throw Error('Valid optimized portfolio with cash balance required');
 const clean=normalizeStressScenarios(scenarios),cashStress=stressDividendPortfolio(result,clean,opts),budget=result.options.budget;
 const baseMarketValue=result.positions.reduce((sum,p)=>{if(!finite(p.price,1e-8,1e12)||!finite(p.shares,1e-8,1e12))throw Error('Invalid position mark for price stress');return sum+p.price*p.shares},0);
 const baseEquity=baseMarketValue+result.cash;if(!Number.isFinite(baseEquity)||baseEquity<0)throw Error('Invalid baseline marked equity');
 const rows=cashStress.scenarios.map((cashRow,i)=>{
  const sc=clean[i];let stressedMarketValue=0,pricePnL=0;const positions=result.positions.map(p=>{
   const shock=Object.hasOwn(sc.tickerPriceShocks,p.ticker)?sc.tickerPriceShocks[p.ticker]:Object.hasOwn(sc.sectorPriceShocks,p.sector)?sc.sectorPriceShocks[p.sector]:sc.priceShockPct;
   const before=p.price*p.shares,after=before*(1+shock/100);if(!Number.isFinite(after)||after<0)throw Error('Price stress overflow');stressedMarketValue+=after;pricePnL+=after-before;
   return {ticker:p.ticker,issuer:p.issuer,sector:p.sector,referencePrice:p.price,shares:p.shares,priceShockPct:shock,referenceMarketValue:before,stressedMarketValue:after,pricePnL:after-before};
  });
  const netDividendCash=cashRow.grossDividends-cashRow.tax,endingEquity=stressedMarketValue+result.cash+netDividendCash;
  const deltaFromMarkedBaseline=endingEquity-baseEquity,netPnLVsInitialBudget=endingEquity-budget;
  if(![stressedMarketValue,pricePnL,netDividendCash,endingEquity,deltaFromMarkedBaseline,netPnLVsInitialBudget].every(Number.isFinite))throw Error('Combined stress result overflow');
  const {netAfterFees:dividendOnlyNetAfterFees,netYieldOnBudgetPct:dividendOnlyYieldAfterFees,deltaVsBaseline,deltaPctPoints,...dividendMetrics}=cashRow;
  return {...dividendMetrics,dividendOnlyNetAfterFees,dividendOnlyYieldAfterFees,priceShockPct:sc.priceShockPct,tickerPriceShocks:{...sc.tickerPriceShocks},sectorPriceShocks:{...sc.sectorPriceShocks},baseMarketValue,stressedMarketValue,pricePnL,netDividendCash,cashBalance:result.cash,baselineMarkedEquity:baseEquity,endingEquity,deltaFromMarkedBaseline,netPnLVsInitialBudget,returnVsInitialBudgetPct:netPnLVsInitialBudget/budget*100,returnFromMarkedBaselinePct:baseEquity>0?deltaFromMarkedBaseline/baseEquity*100:null,feesAlreadyPaid:result.commission??0,feesAlreadyIncludedInCash:true,feesDeductedAgain:0,referencePriceBasis:'Optimizer input price; not a live market mark.',positions};
 });
 return {schema:'moex-stockforecast.combined-portfolio-stress',schemaVersion:1,currency:'RUB',asOf:result.options.asOf,scenarioCount:rows.length,baseline:{budget,marketValue:baseMarketValue,cash:result.cash,markedEquity:baseEquity,feesAlreadyPaid:result.commission??0},scenarios:rows,provenance:'Deterministic user-defined shocks applied to optimizer input prices and user-supplied dividend assumptions; no market or issuer forecast.',scope:'Combined instantaneous price and dividend-cash stress. Purchase fees are already reflected in cash and are not deducted twice. No FX, covariance, VaR/ES, liquidity, path-dependent drawdown, tax-law verification or live market marks.'};
}
// DIV-05.7: portable deterministic scenario sets; JSON and RFC-4180 CSV.
function exportStressScenarios(scenarios,meta={}){const clean=normalizeStressScenarios(scenarios);if(meta.label!==undefined)text(meta.label,'scenario set label');return {schema:'moex-stockforecast.portfolio-stress-scenarios',schemaVersion:1,label:meta.label??'Portfolio stress scenarios',scenarios:clean,disclaimer:'User-defined deterministic assumptions; not probabilities or forecasts.'}}
function importStressScenarios(input){let obj=input;if(typeof input==='string'){if(input.length>250000)throw Error('Stress scenario file too large');try{obj=JSON.parse(input)}catch{throw Error('Invalid stress scenario JSON')}}const rows=Array.isArray(obj)?obj:(obj&&obj.schema==='moex-stockforecast.portfolio-stress-scenarios'&&obj.schemaVersion===1?obj.scenarios:null);if(!rows)throw Error('Unsupported stress scenario schema/version');return normalizeStressScenarios(rows)}
function csvCell(value){let s=String(value??'');if(typeof value==='string'&&/^[=+\-@]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"'}
function exportStressScenariosCsv(scenarios){const clean=normalizeStressScenarios(scenarios),keys=['id','label','defaultCutPct','cancelledTickers','cancelledIssuers','cancelledSectors','tickerCuts','priceShockPct','tickerPriceShocks','sectorPriceShocks'];return '\uFEFF'+keys.join(',')+'\r\n'+clean.map(sc=>keys.map(k=>csvCell(['cancelledTickers','cancelledIssuers','cancelledSectors','tickerCuts','tickerPriceShocks','sectorPriceShocks'].includes(k)?JSON.stringify(sc[k]):sc[k])).join(',')).join('\r\n')+'\r\n'}
function parseCsvRows(input){if(typeof input!=='string'||input.length>250000)throw Error('CSV input too large or invalid');let s=input.charCodeAt(0)===0xFEFF?input.slice(1):input,rows=[],row=[],field='',quoted=false;for(let i=0;i<s.length;i++){const c=s[i];if(quoted){if(c==='"'&&s[i+1]==='"'){field+='"';i++}else if(c==='"')quoted=false;else field+=c}else if(c==='"'){if(field)throw Error('Invalid CSV quote');quoted=true}else if(c===','){row.push(field);field=''}else if(c==='\n'||c==='\r'){if(c==='\r'&&s[i+1]==='\n')i++;row.push(field);field='';if(row.some(x=>x!==''))rows.push(row);row=[]}else field+=c}if(quoted)throw Error('Unclosed CSV quote');if(field!==''||row.length){row.push(field);if(row.some(x=>x!==''))rows.push(row)}return rows}
function importStressScenariosCsv(input){const rows=parseCsvRows(input);const header=['id','label','defaultCutPct','cancelledTickers','cancelledIssuers','cancelledSectors','tickerCuts','priceShockPct','tickerPriceShocks','sectorPriceShocks'];if(!rows.length||JSON.stringify(rows[0])!==JSON.stringify(header)||rows.length>21)throw Error('Unsupported stress scenario CSV header or row count');const parseJson=(v,def)=>{if(!v)return def;try{return JSON.parse(v)}catch{throw Error('Invalid JSON field in stress CSV')}};const scenarios=rows.slice(1).map(r=>{if(r.length!==header.length)throw Error('Invalid stress CSV column count');const label=/^'[=+\-@]/.test(r[1])?r[1].slice(1):r[1];return {id:r[0],label,defaultCutPct:Number(r[2]),cancelledTickers:parseJson(r[3],[]),cancelledIssuers:parseJson(r[4],[]),cancelledSectors:parseJson(r[5],[]),tickerCuts:parseJson(r[6],{}),priceShockPct:Number(r[7]),tickerPriceShocks:parseJson(r[8],{}),sectorPriceShocks:parseJson(r[9],{})}});return normalizeStressScenarios(scenarios)}
function replayStressScenarios(result,input,opts={}){let scenarios;if(Array.isArray(input))scenarios=normalizeStressScenarios(input);else if(typeof input==='string'&&/^\s*\uFEFF?\s*id,label,defaultCutPct,/.test(input))scenarios=importStressScenariosCsv(input);else scenarios=importStressScenarios(input);return stressPortfolioCombined(result,scenarios,opts)}
// DATA-08: reconcile supplied evidence without pretending to fetch or authenticate URLs.
function reconcileCorporateActionEvidence(records,opts={}){
 const asOf=opts.asOf,minSources=requireNum(opts.minSources??2,2,5,'minimum evidence sources'),tolerance=requireNum(opts.tolerance??1e-8,0,1,'evidence tolerance');
 if(!day(asOf)||!Number.isInteger(minSources)||!Array.isArray(records)||records.length<1||records.length>2000)throw Error('Invalid corporate-action evidence input');
 const ids=new Set(),groups=new Map();
 for(const r of records){
  if(!r||typeof r!=='object'||Array.isArray(r)||!ticker(r.ticker)||!['DIVIDEND','SPLIT'].includes(r.kind)||!day(r.effectiveDate)||!day(r.publishedAt)||!['RUB','SUR'].includes(r.currency??'RUB')&&r.kind==='DIVIDEND')throw Error('Invalid corporate-action evidence row');
  const providerId=text(r.providerId,'evidence provider'),evidenceId=text(r.evidenceId,'evidence ID');if(ids.has(evidenceId))throw Error('Duplicate evidence ID');ids.add(evidenceId);
  if(typeof r.sourceUrl!=='string'||!/^https:\/\//i.test(r.sourceUrl)||r.sourceUrl.length>2000||/[\x00-\x20]/.test(r.sourceUrl))throw Error('HTTPS evidence URL required');let parsedUrl;try{parsedUrl=new URL(r.sourceUrl)}catch{throw Error('Invalid evidence URL')}if(parsedUrl.protocol!=='https:'||!parsedUrl.hostname||parsedUrl.username||parsedUrl.password)throw Error('Invalid evidence URL');
  const value=r.kind==='DIVIDEND'?requireNum(r.amount,0,1e8,'dividend amount'):requireNum(r.ratio,1e-6,1e6,'split ratio');
  const currency=r.kind==='DIVIDEND'?r.currency:'—',key=[r.ticker,r.kind,r.effectiveDate].join('|'),arr=groups.get(key)||[];
  arr.push({ticker:r.ticker,kind:r.kind,effectiveDate:r.effectiveDate,publishedAt:r.publishedAt,providerId,evidenceId,sourceUrl:r.sourceUrl,value,currency});groups.set(key,arr);
 }
 const events=[...groups.values()].map(group=>{
  const eligible=group.filter(x=>x.publishedAt<=asOf).sort((a,b)=>a.publishedAt.localeCompare(b.publishedAt)||a.providerId.localeCompare(b.providerId));
  if(!eligible.length)return {ticker:group[0].ticker,kind:group[0].kind,effectiveDate:group[0].effectiveDate,status:'future-evidence',providerCount:0,evidenceCount:group.length,usableForResearch:false};
  const first=eligible[0],conflict=eligible.some(x=>x.currency!==first.currency||Math.abs(x.value-first.value)>tolerance*Math.max(1,Math.abs(first.value)));
  const providers=[...new Set(eligible.map(x=>x.providerId))],byProvider=providers.map(id=>eligible.find(x=>x.providerId===id)).sort((a,b)=>a.publishedAt.localeCompare(b.publishedAt));
  const status=conflict?'conflict':providers.length>=minSources?'corroborated':'single-source';
  return {ticker:first.ticker,kind:first.kind,effectiveDate:first.effectiveDate,...(first.kind==='DIVIDEND'?{amount:first.value,currency:first.currency}:{ratio:first.value}),status,providerCount:providers.length,evidenceCount:eligible.length,providers,firstPublishedAt:byProvider[0]?.publishedAt??null,corroboratedAt:status==='corroborated'?byProvider[minSources-1].publishedAt:null,knownAt:status==='corroborated'?byProvider[minSources-1].publishedAt:byProvider[0]?.publishedAt??null,evidence:eligible.map(x=>({providerId:x.providerId,evidenceId:x.evidenceId,sourceUrl:x.sourceUrl,publishedAt:x.publishedAt})),usableForResearch:status==='corroborated',verification:'URL and provider claims are not fetched or authenticated; corroboration is a metadata/value comparison only'};
 });
 return {schema:'moex-stockforecast.corporate-action-evidence',schemaVersion:1,asOf,minSources,eventCount:events.length,summary:{corroborated:events.filter(x=>x.status==='corroborated').length,singleSource:events.filter(x=>x.status==='single-source').length,conflicts:events.filter(x=>x.status==='conflict').length,futureEvidence:events.filter(x=>x.status==='future-evidence').length},events,provenance:'User-supplied evidence references; no live source retrieval, issuer authentication or exchange confirmation.'};
}
// DATA-10: validate portable calendars while preserving the distinction between
// a user-claimed complete calendar and independently verified exchange data.

// DATA-08.2: append-only observation history for MOEX ISS dividend-record rows.
// First-observed timestamps are not historical publication dates and never
// make an event eligible for look-ahead-safe backtests.
function diffCorporateActionSnapshots(previous,currentEvents,observedAt){
 const instant=x=>typeof x==='string'&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:?\d{2})$/.test(x)&&Number.isFinite(Date.parse(x));if(!instant(observedAt)||!Array.isArray(currentEvents)||currentEvents.length>10000)throw Error('Invalid corporate-action snapshot input');
 const previousEvents=previous==null?[]:(previous&&previous.schema==='moex-stockforecast.corporate-action-snapshot'&&previous.schemaVersion===1&&Array.isArray(previous.events)?previous.events:null);if(!previousEvents)throw Error('Unsupported previous corporate-action snapshot');if(previous?.history!==undefined&&(!Array.isArray(previous.history)||previous.history.length>50000||previous.history.some(x=>!x||typeof x!=='object'||typeof x.type!=='string'||typeof x.key!=='string'||!instant(x.observedAt))))throw Error('Invalid previous corporate-action history');if(previous?.version!==undefined&&(!Number.isInteger(previous.version)||previous.version<1||previous.version>1000000))throw Error('Invalid previous corporate-action snapshot version');if(previous?.observedAt&&(!instant(previous.observedAt)||Date.parse(previous.observedAt)>Date.parse(observedAt)))throw Error('Corporate-action observation time moved backwards');
 const key=e=>[e.ticker,e.isin??'',e.recordDate].join('|'),valid=e=>e&&ticker(e.ticker)&&(e.isin===null||e.isin===undefined||typeof e.isin==='string'&&e.isin.length<=36)&&day(e.recordDate)&&finite(e.amount,0,1e8)&&typeof e.currency==='string'&&/^[A-Z]{3}$/.test(e.currency);
 const oldMap=new Map(),newMap=new Map();for(const e of previousEvents){if(!valid(e)||oldMap.has(key(e)))throw Error('Invalid or duplicate previous snapshot event');oldMap.set(key(e),e)}for(const e of currentEvents){if(!valid(e)||newMap.has(key(e)))throw Error('Invalid or duplicate current snapshot event');newMap.set(key(e),e)}
 const changes=[],events=[];for(const [k,e] of newMap){const old=oldMap.get(k);if(!old){changes.push({type:'inserted',key:k,observedAt,before:null,after:{amount:e.amount,currency:e.currency}});events.push({...e,firstObservedAt:observedAt,lastObservedAt:observedAt,version:1,status:'active',knownAt:null,backtestEligible:false})}else{const changed=old.amount!==e.amount||old.currency!==e.currency,reappeared=old.status==='removed-from-feed',version=(old.version??1)+((changed||reappeared)?1:0);if(changed)changes.push({type:'updated',key:k,observedAt,before:{amount:old.amount,currency:old.currency},after:{amount:e.amount,currency:e.currency}});if(reappeared)changes.push({type:'reappeared-in-feed',key:k,observedAt,before:null,after:{amount:e.amount,currency:e.currency}});events.push({...e,firstObservedAt:old.firstObservedAt??observedAt,lastObservedAt:observedAt,version,status:'active',knownAt:null,backtestEligible:false})}}
 for(const [k,e] of oldMap)if(!newMap.has(k)){if(e.status==='removed-from-feed'){events.push(e);continue}changes.push({type:'removed-from-feed',key:k,observedAt,before:{amount:e.amount,currency:e.currency},after:null,notEvidenceOfCancellation:true});events.push({...e,firstObservedAt:e.firstObservedAt??observedAt,lastObservedAt:e.lastObservedAt??observedAt,version:e.version??1,status:'removed-from-feed',removedObservedAt:observedAt,knownAt:null,backtestEligible:false,notEvidenceOfCancellation:true})}
 const history=[...(previous?.history??[]),...changes];if(history.length>50000)throw Error('Corporate-action observation history limit exceeded');return {schema:'moex-stockforecast.corporate-action-snapshot',schemaVersion:1,version:(previous?.version??0)+1,observedAt,events,changes,history,summary:{inserted:changes.filter(x=>x.type==='inserted').length,updated:changes.filter(x=>x.type==='updated').length,removedFromFeed:changes.filter(x=>x.type==='removed-from-feed').length},provenance:'Snapshot differences describe changes observed in successive MOEX ISS history responses. First-observed time is not the issuer publication time; removals are not proof of cancellation.'};
}

function validateSettlementCalendar(calendar){
 if(!calendar||typeof calendar!=='object'||Array.isArray(calendar)||!day(calendar.from)||!day(calendar.through)||calendar.from>calendar.through||calendar.complete!==true||typeof calendar.source!=='string'||!calendar.source.trim()||calendar.source.length>180||/[\x00-\x1f]/.test(calendar.source)||!Array.isArray(calendar.sessions)||calendar.sessions.length<1||calendar.sessions.length>10000)throw Error('Complete sourced settlement calendar required');
 const seen=new Set();let previousTrade='',previousSettlement='';
 const sessions=calendar.sessions.map(s=>{if(!s||!day(s.tradeDate)||!day(s.settlementDate)||s.tradeDate<calendar.from||s.tradeDate>calendar.through||s.settlementDate<s.tradeDate||seen.has(s.tradeDate)||s.tradeDate<=previousTrade||s.settlementDate<previousSettlement)throw Error('Invalid, duplicate or unsorted settlement session');seen.add(s.tradeDate);previousTrade=s.tradeDate;previousSettlement=s.settlementDate;return {...s}});
 return {...calendar,sessions,provenance:{status:'user-supplied-unverified',verified:false,source:calendar.source,coverageClaim:calendar.complete===true,reason:'Session completeness, holidays and settlement dates have not been independently checked against an exchange calendar'}};
}
function exportSettlementCalendar(calendar){const clean=validateSettlementCalendar(calendar);return {schema:'moex-stockforecast.settlement-calendar',schemaVersion:1,calendar:clean,disclaimer:'User-supplied calendar; not independently verified against exchange or clearing-house records.'}}
function importSettlementCalendar(input){let obj=input;if(typeof input==='string'){if(input.length>1000000)throw Error('Settlement calendar file too large');try{obj=JSON.parse(input)}catch{throw Error('Invalid settlement calendar JSON')}}if(!obj||obj.schema!=='moex-stockforecast.settlement-calendar'||obj.schemaVersion!==1||!obj.calendar)throw Error('Unsupported settlement calendar schema/version');return validateSettlementCalendar(obj.calendar)}
function project(capital,yieldPct,years,monthly,reinvest){requireNum(capital,0,1e12,'capital');requireNum(yieldPct,0,1000,'yield');requireNum(years,1,30,'years');requireNum(monthly,0,1e9,'monthly contribution');if(!Number.isInteger(years))throw Error('Whole years required');let c=capital,total=0,out=[];for(let y=1;y<=years;y++){let income=c*yieldPct/100;total+=income;c+=monthly*12+(reinvest?income:0);out.push({year:y,capital:c,income,cumulativeIncome:total,contributions:capital+monthly*12*y});}return out}
function capitalFor(monthly,netYield){requireNum(monthly,0,1e12,'target');requireNum(netYield,0,1000,'yield');return netYield>0?monthly*1200/netYield:null}
function returnComparison(rows,dividends,opts={}){
 const r=totalReturn(rows,dividends,opts);let peak=100,drawdown=0,pricePeak=100,priceDrawdown=0;
 for(const x of r.observations){peak=Math.max(peak,x.totalReturnIndex);pricePeak=Math.max(pricePeak,x.priceIndex);drawdown=Math.max(drawdown,1-x.totalReturnIndex/peak);priceDrawdown=Math.max(priceDrawdown,1-x.priceIndex/pricePeak)}
 return {...r,dividendContribution:r.totalReturn-r.priceReturn,maxDrawdown:drawdown,priceMaxDrawdown:priceDrawdown};
}
// Walk-forward evaluation rebuilds the training index at each origin using
// only corporate actions whose effective AND known dates are no later than
// that origin. The realized target includes only events known by the target.
// This prevents later announcements from leaking into historical features.
function evaluateTotalReturnWalkForward(rows,dividends,splits,settings,ids){
 const evidence=root.SF4Evidence||(typeof require==='function'?require('./evidence-engine.js'):null);
 if(!evidence)throw Error('Evidence engine unavailable');
 const origins=[];
 for(let i=settings.trainBars-1;i+settings.horizon<rows.length;i+=settings.step)origins.push(i);
 const selected=origins.slice(-settings.maxOrigins);
 if(!selected.length)return null;
 const records=[];
 for(const i of selected){
  const originDate=rows[i].date,targetRow=rows[i+settings.horizon],targetDate=targetRow.date;
  const knownAt=(events,dateKey,cutoff)=>events.filter(e=>e[dateKey]<=cutoff&&e.knownDate<=cutoff);
  const originDividends=knownAt(dividends,'exDate',originDate),originSplits=knownAt(splits,'date',originDate);
  const originTR=totalReturn(rows.slice(0,i+1),originDividends,{asOf:originDate,splits:originSplits});
  const originBars=originTR.observations.map(r=>({date:r.date,open:r.totalReturnIndex,high:r.totalReturnIndex,low:r.totalReturnIndex,close:r.totalReturnIndex,volume:null}));
  if(originBars.length<settings.trainBars)continue;
  const targetDividends=knownAt(dividends,'exDate',targetDate),targetSplits=knownAt(splits,'date',targetDate);
  const targetTR=totalReturn(rows.slice(0,i+settings.horizon+1),targetDividends,{asOf:targetDate,splits:targetSplits});
  const actual=targetTR.observations.at(-1).totalReturnIndex;
  const base=originTR.totalReturnIndex;
  const predictions=Object.fromEntries(ids.map(id=>[id,evidence.predict(id,originBars.slice(-settings.trainBars),settings)]));
  records.push({asOf:originDate,target:targetDate,base,actual,predictions,knownDividendEventsAtOrigin:originDividends.length,knownSplitEventsAtOrigin:originSplits.length});
 }
 if(!records.length)return null;
 const avg=a=>a.reduce((x,y)=>x+y,0)/a.length;
 const naiveMAE=avg(records.map(r=>Math.abs(r.base-r.actual)));
 const metrics=ids.map(id=>{const errors=records.map(r=>r.predictions[id]-r.actual),mae=avg(errors.map(Math.abs));return {id,n:records.length,mae,rmse:Math.sqrt(avg(errors.map(x=>x*x))),mape:100*avg(records.map(r=>Math.abs(r.predictions[id]-r.actual)/Math.max(Math.abs(r.actual),1e-12))),directionAccuracy:100*avg(records.map(r=>Number(Math.sign(r.predictions[id]-r.base)===Math.sign(r.actual-r.base)))),relativeMAE:naiveMAE>0?mae/naiveMAE:null}});
 return {settings,models:ids,records,metrics,naiveMAE,asOf:records.at(-1).target,scope:'Leakage-controlled walk-forward evaluation. Each origin rebuilds total-return history using only actions effective and known by that origin; realized target uses actions known by target. Overlapping horizons imply dependent errors; not an independent final holdout.'};
}
// Convert explicitly confirmed dividend cash payments into the existing
// multi-currency ledger schema. Payment date (not ex-date) is the cash date.
// This is a preview/export only: caller decides when to append the events.
// Idempotency is enforced both by deterministic IDs and economic-key matching.
function buildLedgerEvents(payments,opts={}){
 const ledger=root.SF4Multi||(typeof require==='function'?require('./multicurrency-engine.js'):null);
 if(!ledger)throw Error('Multi-currency ledger unavailable');
 if(!Array.isArray(payments)||payments.length>5000)throw Error('Invalid dividend payments');
 const existing=opts.existingRows??[];
 if(!Array.isArray(existing)||existing.length>20000)throw Error('Invalid existing ledger');
 const withholding=opts.withholdingRate??0;
 requireNum(withholding,0,100,'withholding rate');
 // User-authored, date-effective assumptions only. Jurisdiction/residency is
 // never inferred. A rule may optionally scope to a ticker and/or currency.
 const taxRules=opts.taxRules??[];
 if(!Array.isArray(taxRules)||taxRules.length>500)throw Error('Invalid tax rules');
 const ruleIds=new Set();
 for(const rule of taxRules){
  if(!rule||typeof rule!=='object'||Array.isArray(rule)||typeof rule.id!=='string'||! /^[A-Za-z0-9._:-]{1,80}$/.test(rule.id)||ruleIds.has(rule.id)||!day(rule.effectiveFrom)||!(rule.effectiveTo===null||rule.effectiveTo===undefined||day(rule.effectiveTo))||(rule.effectiveTo&&rule.effectiveTo<rule.effectiveFrom))throw Error('Invalid tax rule dates or ID');
  requireNum(rule.rate,0,100,'tax rule rate');
  if(rule.ticker!==undefined&&!ticker(rule.ticker))throw Error('Invalid tax rule ticker');
  if(rule.currency!==undefined&&!['RUB','USD','EUR','CNY','HKD','GBP','JPY','CHF','KZT','TRY','AED'].includes(rule.currency))throw Error('Invalid tax rule currency');
  if(rule.label!==undefined)text(rule.label,'tax rule label');
  ruleIds.add(rule.id);
 }
 const resolveRule=(payment)=>{
  const matches=taxRules.filter(r=>payment.paymentDate>=r.effectiveFrom&&(!r.effectiveTo||payment.paymentDate<=r.effectiveTo)&&(!r.ticker||r.ticker===payment.ticker)&&(!r.currency||r.currency===payment.currency));
  if(payment.taxRuleId!==undefined&&taxRules.length){const chosen=matches.find(r=>r.id===payment.taxRuleId);if(!chosen)throw Error('Payment taxRuleId is not effective or does not match payment');return chosen;}
  if(matches.length>1)throw Error('Ambiguous effective tax rules for '+payment.ticker+' on '+payment.paymentDate);
  return matches[0]??null;
 };
 const ids=new Set(),economic=new Set();
 for(const r of existing){
  if(!r||typeof r.id!=='string'||!r.id||!day(r.date)||typeof r.type!=='string')throw Error('Invalid existing ledger row');
  ids.add(r.id);
  if(r.type==='DIVIDEND_PER_SHARE'&&ticker(r.ticker)&&day(r.date)&&typeof r.currency==='string'&&finite(r.perShare,0,1e8)&&finite(r.entitledQuantity,0,1e12))economic.add([r.date,r.ticker,r.currency,r.perShare,r.entitledQuantity].join('|'));
 }
 const seen=new Set(),events=[],audit=[];
 for(const x of payments){
  if(!x||!ticker(x.ticker)||!day(x.exDate)||!day(x.paymentDate)||x.paymentDate<x.exDate||!day(x.knownDate)||x.knownDate>x.paymentDate||!['RUB','USD','EUR','CNY','HKD','GBP','JPY','CHF','KZT','TRY','AED'].includes(x.currency)||!finite(x.perShare,0,1e8)||!finite(x.entitledQuantity,0,1e12)||x.entitledQuantity<=0||typeof x.source!=='string'||!x.source.trim()||x.source.length>180)throw Error('Invalid dividend payment evidence');
  const key=[x.paymentDate,x.ticker,x.currency,x.perShare,x.entitledQuantity].join('|');
  if(seen.has(key))throw Error('Duplicate dividend payment');seen.add(key);
  if(economic.has(key)){audit.push({ticker:x.ticker,paymentDate:x.paymentDate,status:'already-recorded'});continue;}
  const gross=x.perShare*x.entitledQuantity;
  if(!Number.isFinite(gross)||gross<=0||gross>1e15)throw Error('Dividend cash amount overflow');
  const effectiveRule=resolveRule(x);
  const rate=x.withholdingRate===undefined?(effectiveRule?effectiveRule.rate:withholding):requireNum(x.withholdingRate,0,100,'payment withholding rate');
  const taxRuleId=x.taxRuleId===undefined?(effectiveRule?.id??null):text(x.taxRuleId,'tax rule id');
  const baseId='DIV:'+x.ticker+':'+x.exDate+':'+x.paymentDate+':'+x.currency;
  const dividendId=baseId.slice(0,100),taxId=('TAX:'+baseId).slice(0,100);
  if(ids.has(dividendId)||ids.has(taxId))throw Error('Ledger ID collision; reconcile manually');
  events.push({id:dividendId,date:x.paymentDate,type:'DIVIDEND_PER_SHARE',currency:x.currency,ticker:x.ticker,perShare:x.perShare,entitledQuantity:x.entitledQuantity});
  if(rate>0){const amount=gross*rate/100;if(!Number.isFinite(amount)||amount>gross)throw Error('Invalid withholding amount');if(amount>0)events.push({id:taxId,date:x.paymentDate,type:'TAX',currency:x.currency,amount});}
  ids.add(dividendId);if(rate>0)ids.add(taxId);
  audit.push({ticker:x.ticker,exDate:x.exDate,paymentDate:x.paymentDate,currency:x.currency,gross,withholdingRate:rate,taxRuleId,taxRuleLabel:effectiveRule?.label??null,taxRuleEffectiveFrom:effectiveRule?.effectiveFrom??null,taxRuleEffectiveTo:effectiveRule?.effectiveTo??null,taxRuleSource:effectiveRule?.source??'user-assumption',withholding:gross*rate/100,net:gross*(1-rate/100),source:x.source,knownDate:x.knownDate,status:'preview',verified:false});
 }
 events.sort((a,b)=>a.date.localeCompare(b.date)||a.id.localeCompare(b.id));
 // Validate against the exact ledger contract before returning an import preview.
 ledger.validateRows([...existing,...events].sort((a,b)=>a.date.localeCompare(b.date)||a.id.localeCompare(b.id)));
 return {events,audit,withholdingRate:withholding,taxRules:taxRules.map(r=>({...r})),provenance:{verified:false,status:'user-supplied',reason:'Payment dates, entitlement quantities and source labels require independent confirmation; no automatic ledger mutation.'},scope:'Preview/export only. Gross dividend is credited once on payment date; optional user-configured withholding is a separate TAX debit in the same currency. No FX conversion or automatic append.'};
}
// Build an atomic, validated ledger-import bundle after explicit user confirmation.
// The returned rows are a new immutable array; no storage is mutated by this module.
function confirmLedgerImport(existingRows,preview,opts={}){
 const ledger=root.SF4Multi||(typeof require==='function'?require('./multicurrency-engine.js'):null);
 if(!ledger)throw Error('Multi-currency ledger unavailable');
 if(opts.confirmed!==true)throw Error('Explicit import confirmation required');
 if(!Array.isArray(existingRows)||existingRows.length>20000||!preview||!Array.isArray(preview.events)||preview.events.length>10000)throw Error('Invalid import bundle');
 ledger.validateRows(existingRows);
 const priorIds=new Set(existingRows.map(x=>x.id));
 for(const event of preview.events){if(!event||typeof event.id!=='string'||priorIds.has(event.id))throw Error('Ledger ID collision; no rows imported');}
 const merged=[...existingRows,...preview.events].sort((a,b)=>a.date.localeCompare(b.date)||a.id.localeCompare(b.id));
 if(merged.length>20000)throw Error('Ledger event limit exceeded');
 ledger.validateRows(merged);
 const imported=preview.events.map(x=>x.id);
 return {rows:merged,receipt:{version:1,importedIds:imported,importedRows:preview.events.map(x=>({...x})),importedCount:imported.length,previousCount:existingRows.length,createdAt:opts.createdAt??null,rollbackPolicy:'Remove only these exact imported IDs; retain all other subsequent ledger rows.',provenance:'User-confirmed import bundle; source and entitlement remain unverified.'},provenance:preview.provenance??{verified:false,status:'unverified'}};
}
function rollbackLedgerImport(currentRows,receipt){
 const ledger=root.SF4Multi||(typeof require==='function'?require('./multicurrency-engine.js'):null);
 if(!ledger)throw Error('Multi-currency ledger unavailable');
 if(!Array.isArray(currentRows)||!receipt||receipt.version!==1||!Array.isArray(receipt.importedIds)||receipt.importedIds.length>10000||new Set(receipt.importedIds).size!==receipt.importedIds.length||!Array.isArray(receipt.importedRows)||receipt.importedRows.length!==receipt.importedIds.length)throw Error('Invalid rollback receipt');
 ledger.validateRows(currentRows);
 const ids=new Set(receipt.importedIds),present=currentRows.filter(x=>ids.has(x.id)),expected=new Map(receipt.importedRows.map(x=>[x.id,x]));
 const same=(a,b)=>!!a&&!!b&&Object.keys(a).sort().join('|')===Object.keys(b).sort().join('|')&&Object.keys(a).every(k=>a[k]===b[k]);
 if(present.length!==ids.size||present.some(x=>!same(x,expected.get(x.id)))||receipt.importedRows.some(x=>!ids.has(x.id)))throw Error('Rollback conflict: imported rows missing or changed');
 const remaining=currentRows.filter(x=>!ids.has(x.id));ledger.validateRows(remaining);
 return {rows:remaining,removedIds:[...ids],removedCount:ids.size,provenance:'Rollback removes only the exact imported IDs; no other ledger entries are changed.'};
}
// Forecast an index, never a tradable share price. Future events are excluded.
function forecastTotalReturn(rows,dividends,opts={}){
 const asOf=opts.asOf, splits=opts.splits??[], evidence=root.SF4Evidence||(typeof require==='function'?require('./evidence-engine.js'):null);
 if(!day(asOf)||!Array.isArray(rows)||!Array.isArray(dividends)||!Array.isArray(splits)||!evidence)throw Error('Invalid forecast input');
 const validateEvents=(events,key)=>events.map(e=>{if(!e||!day(e[key])||!day(e.knownDate))throw Error('Invalid event date');return e});
 const eligible=rows.filter(r=>{if(!r||!day(r.date))throw Error('Invalid price date');return r.date<=asOf}).slice().sort((a,b)=>a.date.localeCompare(b.date));
 for(let i=1;i<eligible.length;i++)if(eligible[i].date===eligible[i-1].date)throw Error('Duplicate price date');
 const validDividends=validateEvents(dividends,'exDate'),validSplits=validateEvents(splits,'date');
 const cutoff=(events,key)=>events.filter(e=>e[key]<=asOf&&e.knownDate<=asOf);
 const tr=totalReturn(eligible,cutoff(validDividends,'exDate'),{asOf,splits:cutoff(validSplits,'date')});
 const bars=tr.observations.map(r=>({date:r.date,open:r.totalReturnIndex,high:r.totalReturnIndex,low:r.totalReturnIndex,close:r.totalReturnIndex,volume:null}));
 const settings=evidence.settings(opts.settings??{}), ids=opts.ids??evidence.registry.map(x=>x.id);
 if(bars.length<settings.trainBars)throw Error('Insufficient training history');
 if(!Array.isArray(ids)||!ids.length||new Set(ids).size!==ids.length||ids.some(id=>!evidence.registry.some(m=>m.id===id)))throw Error('Invalid model selection');
 const models=ids.map(id=>{const index=evidence.predict(id,bars.slice(-settings.trainBars),settings);return {id,index,returnPct:100*(index/tr.totalReturnIndex-1)}});
 const evaluation=bars.length>=settings.trainBars+settings.horizon?evaluateTotalReturnWalkForward(eligible,validDividends,validSplits,settings,ids):null;
 return {asOf,lastDate:bars.at(-1).date,baseIndex:tr.totalReturnIndex,horizon:settings.horizon,settings,models,evaluation,provenance:tr.provenance,scope:'Gross reinvested total-return index; origin-time corporate-action availability enforced in walk-forward evaluation; no future payout assumptions; unverified data; no calibrated probabilities'};
}
// DIV-03.9.2: portable, versioned user-authored tax-rule sets.
function validateTaxRules(rules){
 if(!Array.isArray(rules)||rules.length>500)throw Error('Invalid tax rules');
 const ids=new Set();
 for(const r of rules){
  if(!r||typeof r!=='object'||Array.isArray(r)||typeof r.id!=='string'||! /^[A-Za-z0-9._:-]{1,80}$/.test(r.id)||ids.has(r.id)||!day(r.effectiveFrom)||(r.effectiveTo!==null&&r.effectiveTo!==undefined&&!day(r.effectiveTo))||(r.effectiveTo&&r.effectiveTo<r.effectiveFrom))throw Error('Invalid tax rule dates or ID');
  requireNum(r.rate,0,100,'tax rule rate');
  if(r.ticker!==undefined&&!ticker(r.ticker))throw Error('Invalid tax rule ticker');
  if(r.currency!==undefined&&!['RUB','USD','EUR','CNY','HKD','GBP','JPY','CHF','KZT','TRY','AED'].includes(r.currency))throw Error('Invalid tax rule currency');
  if(r.label!==undefined)text(r.label,'tax rule label');
  if(r.source!==undefined)text(r.source,'tax rule source');
  ids.add(r.id);
 }
 return rules.map(r=>({...r}));
}
function exportTaxRules(rules,meta={}){
  const clean=validateTaxRules(rules);
  if(meta.label!==undefined)text(meta.label,'tax rule set label');
  return {schema:'moex-stockforecast.tax-rules',schemaVersion:1,createdBy:'user',label:meta.label??'User tax assumptions',rules:clean,disclaimer:'User-authored assumptions only. Not legal or tax advice; jurisdiction and residency are not inferred.'};
}
function importTaxRules(input){
 let obj=input;
 if(typeof input==='string'){if(input.length>250000)throw Error('Tax rule file too large');try{obj=JSON.parse(input)}catch{throw Error('Invalid tax rule JSON')}}
 if(!obj||typeof obj!=='object'||Array.isArray(obj)||obj.schema!=='moex-stockforecast.tax-rules'||obj.schemaVersion!==1||!Array.isArray(obj.rules))throw Error('Unsupported tax rule schema/version');
 return {schema:obj.schema,schemaVersion:1,label:typeof obj.label==='string'?text(obj.label,'tax rule set label'):'Imported tax assumptions',rules:validateTaxRules(obj.rules),imported:true,provenance:'User-supplied; not independently verified'};
}
// DIV-04: explicit transaction/FX/custody fee scenarios. No currency conversion
// is inferred: each fee is denominated in the event currency supplied by user.
function calculateFeeScenario(events,rules){
 if(!Array.isArray(events)||events.length>10000)throw Error('Invalid fee events');
 const clean=validateFeeRules(rules),seen=new Set(),rows=[],totals={};
 for(const e of events){
  if(!e||typeof e.id!=='string'||! /^[A-Za-z0-9._:-]{1,100}$/.test(e.id)||seen.has(e.id)||!day(e.date)||!['BUY','SELL','FX','CUSTODY','CANCEL','AMEND'].includes(e.type)||!finite(e.amount,0,1e15)||!['RUB','USD','EUR','CNY','HKD','GBP','JPY','CHF','KZT','TRY','AED'].includes(e.currency)||(e.ticker!==undefined&&!ticker(e.ticker)))throw Error('Invalid fee event');
  seen.add(e.id);
  const matches=clean.filter(r=>e.date>=r.effectiveFrom&&(!r.effectiveTo||e.date<=r.effectiveTo)&&r.eventType===e.type&&(!r.currency||r.currency===e.currency)&&(!r.ticker||r.ticker===e.ticker));
  if(matches.length>1)throw Error('Ambiguous fee rules for '+e.id);
  const rule=matches[0]??null;
  let fee=0;
  if(rule){fee=e.amount*rule.ratePct/100+(rule.fixed??0);if(rule.minFee!==undefined)fee=Math.max(fee,rule.minFee);if(rule.maxFee!==undefined)fee=Math.min(fee,rule.maxFee);if(!Number.isFinite(fee)||fee<0||fee>e.amount)throw Error('Invalid fee amount for '+e.id)}
  totals[e.currency]=(totals[e.currency]??0)+fee;
  rows.push({eventId:e.id,date:e.date,type:e.type,currency:e.currency,baseAmount:e.amount,fee,ruleId:rule?.id??null,netAmount:e.type==='CANCEL'||e.type==='AMEND'?-fee:e.amount+(e.type==='SELL'?-fee:e.type==='BUY'||e.type==='FX'||e.type==='CUSTODY'?fee:0)});
 }
 return {rows,totalsByCurrency:totals,provenance:'User-configured fee assumptions; no broker tariff or FX rate independently verified.',scope:'Scenario only. Fees remain in the event currency; no conversion, tax treatment, settlement or ledger mutation.'};
}
// DIV-04.3: apply explicitly supplied, same-currency fee events to a saved backtest.
// No FX conversion, tax estimate, or mutation of the original backtest is performed.
function applyFeesToBacktest(backtest,events,rules,opts={}){
 if(!backtest||typeof backtest!=='object'||Array.isArray(backtest)||!finite(backtest.initialCapital,.01,1e15)||!finite(backtest.finalEquity,0,1e15)||!day(backtest.startDate)||!day(backtest.endDate)||backtest.startDate>=backtest.endDate)throw Error('Invalid backtest result');
 const currency=opts.baseCurrency;if(!['RUB','USD','EUR','CNY','HKD','GBP','JPY','CHF','KZT','TRY','AED'].includes(currency))throw Error('Explicit supported base currency required');
 if(!Array.isArray(events)||events.length>10000)throw Error('Invalid backtest fee events');
 for(const e of events){if(!e||!day(e.date)||e.date<backtest.startDate||e.date>backtest.endDate)throw Error('Fee event outside backtest period');if(e.currency!==currency)throw Error('Mixed-currency fees require an explicit verified FX conversion; scenario rejected')}
 const scenario=calculateFeeScenario(events,rules),total=scenario.totalsByCurrency[currency]??0;
 if(Object.keys(scenario.totalsByCurrency).some(k=>k!==currency))throw Error('Mixed-currency fee totals are not supported');
 const adjusted=backtest.finalEquity-total;if(!Number.isFinite(adjusted)||adjusted<0)throw Error('Fees exceed final backtest equity');
 const grossReturn=backtest.finalEquity/backtest.initialCapital-1,netReturn=adjusted/backtest.initialCapital-1;
 return {backtestId:backtest.id??null,period:{from:backtest.startDate,through:backtest.endDate},currency,initialCapital:backtest.initialCapital,grossFinalEquity:backtest.finalEquity,fees:total,netFinalEquity:adjusted,grossReturn,grossReturnPct:grossReturn*100,netReturn,netReturnPct:netReturn*100,feeRows:scenario.rows,feeTotalsByCurrency:scenario.totalsByCurrency,provenance:scenario.provenance,scope:'Scenario only; original backtest is unchanged. Same-currency fee events only; no FX conversion, taxes, settlement or persistent ledger mutation.'};
}
// DIV-04.4: unified net investment result. Accounting flags are mandatory so
// existing Backtesting costs/dividends/taxes cannot be silently counted twice.
function calculateNetInvestmentResult(backtest,dividendLedgerRows,feeEvents,feeRules,opts={}){
 if(!backtest||typeof backtest!=='object'||Array.isArray(backtest)||!finite(backtest.initialCapital,.01,1e15)||!finite(backtest.finalEquity,0,1e15)||!day(backtest.startDate)||!day(backtest.endDate)||backtest.startDate>=backtest.endDate)throw Error('Invalid backtest result');
 const currency=opts.baseCurrency;
 if(!['RUB','USD','EUR','CNY','HKD','GBP','JPY','CHF','KZT','TRY','AED'].includes(currency))throw Error('Explicit supported base currency required');
 const accounting=opts.accounting;
 if(!accounting||typeof accounting!=='object'||typeof accounting.feesIncluded!=='boolean'||typeof accounting.dividendsIncluded!=='boolean'||typeof accounting.taxesIncluded!=='boolean')throw Error('Explicit accounting inclusion flags required');
 if(!Array.isArray(dividendLedgerRows)||dividendLedgerRows.length>10000||!Array.isArray(feeEvents)||feeEvents.length>10000)throw Error('Invalid cashflow rows');
 const partialFills=opts.partialFills??[];if(!Array.isArray(partialFills)||partialFills.length>20000)throw Error('Invalid partial fills');
 if(partialFills.length&&feeEvents.length)throw Error('Use either fee events or partial fills; mixing can double-count execution fees');
 if(accounting.dividendsIncluded&&dividendLedgerRows.length)throw Error('Dividend rows supplied although backtest already includes dividends');
 if(accounting.feesIncluded&&(feeEvents.length||partialFills.length))throw Error('Fee rows or partial fills supplied although backtest already includes fees');
 const ids=new Set();let grossDividends=0,taxDebits=0;
 for(const r of dividendLedgerRows){
  if(!r||typeof r.id!=='string'||!/^[A-Za-z0-9._:-]{1,100}$/.test(r.id)||ids.has(r.id)||!day(r.date)||r.date<backtest.startDate||r.date>backtest.endDate||r.currency!==currency)throw Error('Invalid or mismatched dividend ledger row');
  ids.add(r.id);
  if(r.type==='DIVIDEND_PER_SHARE'){
   requireNum(r.perShare,0,1e8,'dividend per share');requireNum(r.entitledQuantity,0,1e12,'entitled quantity');
   const amount=r.perShare*r.entitledQuantity;if(!Number.isFinite(amount)||amount>1e15)throw Error('Dividend amount overflow');grossDividends+=amount;
  }else if(r.type==='DIVIDEND_CASH')grossDividends+=requireNum(r.amount,0,1e15,'cash dividend');
  else if(r.type==='TAX')taxDebits+=requireNum(r.amount,0,1e15,'tax debit');
  else throw Error('Unsupported dividend ledger event type');
 }
 if(accounting.taxesIncluded&&taxDebits>0)throw Error('Tax rows supplied although backtest already includes taxes');
 if(taxDebits>grossDividends+1e-8)throw Error('Dividend tax exceeds gross dividend cash');
 if(!Number.isFinite(grossDividends)||!Number.isFinite(taxDebits))throw Error('Dividend cashflow overflow');
 let fees=0,feeRows=[],partialFillRows=[],partialFillOrders=0;
 if(!accounting.feesIncluded){
  for(const e of feeEvents){if(!e||!day(e.date)||e.date<backtest.startDate||e.date>backtest.endDate||e.currency!==currency)throw Error('Fee event outside period or currency mismatch');}
  if(partialFills.length){for(const f of partialFills){if(!f||!day(f.date)||f.date<backtest.startDate||f.date>backtest.endDate||f.currency!==currency)throw Error('Partial fill outside period or currency mismatch');}
   const allocation=applyPartialFillFees(partialFills,feeRules,{baseCurrency:currency});fees=allocation.totalsByCurrency[currency]??0;partialFillRows=allocation.rows;partialFillOrders=allocation.orders;feeRows=allocation.rows.map(r=>({...r,source:'PARTIAL_FILL'}));
  }else{const scenario=calculateFeeScenario(feeEvents,feeRules);fees=scenario.totalsByCurrency[currency]??0;feeRows=scenario.rows;}
 }else if(feeRules?.length)throw Error('Fee rules supplied although backtest already includes fees');
 const netDividends=accounting.dividendsIncluded?0:grossDividends-(accounting.taxesIncluded?0:taxDebits);
 const netFees=accounting.feesIncluded?0:fees;
 const netFinalEquity=backtest.finalEquity+netDividends-netFees;
 if(!Number.isFinite(netFinalEquity)||netFinalEquity<0)throw Error('Net final equity is invalid');
 const grossReturn=backtest.finalEquity/backtest.initialCapital-1,netReturn=netFinalEquity/backtest.initialCapital-1;
 return {backtestId:backtest.id??null,period:{from:backtest.startDate,through:backtest.endDate},currency,initialCapital:backtest.initialCapital,backtestFinalEquity:backtest.finalEquity,grossDividends:accounting.dividendsIncluded?null:grossDividends,taxDebits:accounting.taxesIncluded?null:taxDebits,netExternalDividends:netDividends,fees:netFees,partialFillOrders,partialFillRows,netFinalEquity,grossReturn,grossReturnPct:grossReturn*100,netReturn,netReturnPct:netReturn*100,feeRows,accounting:{...accounting},provenance:'User-supplied ledger rows and fee rules; not independently verified.',scope:'Unified scenario only. Explicit inclusion flags prevent double counting; same-currency only; no FX conversion, tax-law determination, persistent ledger mutation or source Backtesting mutation.'};
}
function validateFeeRules(rules){
 if(!Array.isArray(rules)||rules.length>500)throw Error('Invalid fee rules');const ids=new Set();
 for(const r of rules){
  if(!r||typeof r!=='object'||Array.isArray(r)||typeof r.id!=='string'||! /^[A-Za-z0-9._:-]{1,80}$/.test(r.id)||ids.has(r.id)||!day(r.effectiveFrom)||(r.effectiveTo!==null&&r.effectiveTo!==undefined&&!day(r.effectiveTo))||(r.effectiveTo&&r.effectiveTo<r.effectiveFrom)||!['BUY','SELL','FX','CUSTODY','CANCEL','AMEND'].includes(r.eventType))throw Error('Invalid fee rule dates, ID or event type');
  requireNum(r.ratePct,0,100,'fee rate');requireNum(r.fixed??0,0,1e12,'fixed fee');
  if(r.minFee!==undefined)requireNum(r.minFee,0,1e12,'minimum fee');if(r.maxFee!==undefined)requireNum(r.maxFee,0,1e12,'maximum fee');
  if(r.minFee!==undefined&&r.maxFee!==undefined&&r.minFee>r.maxFee)throw Error('Invalid fee bounds');
  if(r.ticker!==undefined&&!ticker(r.ticker))throw Error('Invalid fee ticker');
  if(r.currency!==undefined&&!['RUB','USD','EUR','CNY','HKD','GBP','JPY','CHF','KZT','TRY','AED'].includes(r.currency))throw Error('Invalid fee currency');ids.add(r.id);
 }
 return rules.map(r=>({...r}));
}
// DIV-04.5: per-order minimum fees allocated deterministically across partial fills.
// The broker rule is applied once to the aggregate order notional, then split
// proportionally by fill notional; the final fill receives the rounding residual.
function applyPartialFillFees(fills,rules,opts={}){
 if(!Array.isArray(fills)||fills.length<1||fills.length>20000)throw Error('Invalid partial fills');
 const clean=validateFeeRules(rules),currency=opts.baseCurrency;
 if(!['RUB','USD','EUR','CNY','HKD','GBP','JPY','CHF','KZT','TRY','AED'].includes(currency))throw Error('Explicit supported base currency required');
 const ids=new Set(),groups=new Map();
 for(const f of fills){
  if(!f||typeof f!=='object'||Array.isArray(f)||typeof f.fillId!=='string'||!/^[A-Za-z0-9._:-]{1,100}$/.test(f.fillId)||ids.has(f.fillId)||typeof f.orderId!=='string'||!/^[A-Za-z0-9._:-]{1,100}$/.test(f.orderId)||!day(f.date)||!['BUY','SELL'].includes(f.side)||!finite(f.quantity,1e-12,1e12)||!finite(f.price,1e-12,1e12)||f.currency!==currency||(f.ticker!==undefined&&!ticker(f.ticker)))throw Error('Invalid fill or currency mismatch');
  ids.add(f.fillId);const notional=f.quantity*f.price;if(!Number.isFinite(notional)||notional<=0||notional>1e15)throw Error('Fill notional overflow');
  const k=f.orderId,arr=groups.get(k)||[];arr.push({...f,notional});groups.set(k,arr);
 }
 const output=[],totals={};
 for(const [orderId,arr] of groups){
  const first=arr[0];if(arr.some(f=>f.side!==first.side||f.currency!==first.currency||f.ticker!==first.ticker))throw Error('Partial fills in one order must share side, currency and ticker');
  const orderDate=arr.map(f=>f.date).sort()[0],total=arr.reduce((a,f)=>a+f.notional,0);if(!Number.isFinite(total)||total>1e15)throw Error('Order notional overflow');
  const matches=clean.filter(r=>orderDate>=r.effectiveFrom&&(!r.effectiveTo||orderDate<=r.effectiveTo)&&r.eventType===first.side&&(!r.currency||r.currency===currency)&&(!r.ticker||r.ticker===first.ticker));
  if(matches.length>1)throw Error('Ambiguous fee rules for order '+orderId);const rule=matches[0]||null;
  // Reject fills spanning a tariff boundary: a single order cannot silently mix tariff versions.
  if(arr.some(f=>clean.some(r=>r.eventType===first.side&&(!r.currency||r.currency===currency)&&(!r.ticker||r.ticker===first.ticker)&&f.date>=r.effectiveFrom&&(!r.effectiveTo||f.date<=r.effectiveTo))&&(!rule||!(arr.every(x=>x.date>=rule.effectiveFrom&&(!rule.effectiveTo||x.date<=rule.effectiveTo))))))throw Error('Order fills cross fee-rule effective-date boundary');
  let fee=rule?total*rule.ratePct/100+(rule.fixed??0):0;if(rule?.minFee!==undefined)fee=Math.max(fee,rule.minFee);if(rule?.maxFee!==undefined)fee=Math.min(fee,rule.maxFee);
  if(!Number.isFinite(fee)||fee<0||fee>total)throw Error('Invalid order fee');let allocated=0;
  arr.forEach((f,i)=>{const part=i===arr.length-1?fee-allocated:fee*f.notional/total;allocated+=part;const signed=first.side==='BUY'?part:-part;output.push({fillId:f.fillId,orderId,date:f.date,side:f.side,ticker:f.ticker??null,currency,quantity:f.quantity,price:f.price,notional:f.notional,orderFee:fee,allocatedFee:part,ruleId:rule?.id??null,netCashImpact:(first.side==='BUY'?-f.notional:-0)+signed});});
  totals[currency]=(totals[currency]??0)+fee;
 }
 output.sort((a,b)=>a.date.localeCompare(b.date)||a.orderId.localeCompare(b.orderId)||a.fillId.localeCompare(b.fillId));
 return {rows:output,totalsByCurrency:totals,orders:groups.size,fillCount:output.length,allocation:'Per-order fee calculated once; allocated pro-rata by fill notional; final fill receives floating-point residual.',provenance:'User-supplied fills and tariff assumptions; broker execution reports not independently verified.',scope:'Scenario only. Same-currency only; no FX conversion, settlement, tax treatment or ledger mutation.'};
}
// DIV-04.6: portable broker tariff sets; tariffs remain user-supplied assumptions.
function exportFeeRules(rules,meta={}){const clean=validateFeeRules(rules);if(meta.label!==undefined)text(meta.label,'fee tariff set label');return {schema:'moex-stockforecast.broker-fees',schemaVersion:1,createdBy:'user',label:meta.label??'User broker tariff assumptions',rules:clean,disclaimer:'User-supplied tariff assumptions; broker applicability and current validity are not independently verified.'};}
function importFeeRules(input){let obj=input;if(typeof input==='string'){if(input.length>250000)throw Error('Fee tariff file too large');try{obj=JSON.parse(input)}catch{throw Error('Invalid fee tariff JSON')}}if(!obj||typeof obj!=='object'||Array.isArray(obj)||obj.schema!=='moex-stockforecast.broker-fees'||obj.schemaVersion!==1||!Array.isArray(obj.rules))throw Error('Unsupported broker fee schema/version');return {schema:obj.schema,schemaVersion:1,label:typeof obj.label==='string'?text(obj.label,'fee tariff set label'):'Imported broker tariff assumptions',rules:validateFeeRules(obj.rules),imported:true,provenance:'User-supplied; not independently verified'};}

// DATA-08.3/08.4: normalized issuer-action timeline. Snapshot observation time is
// deliberately kept separate from issuer announcement/known-at time.
function normalizeCorporateActionTimeline(events,asOf='9999-12-31'){
 const instant=x=>typeof x==='string'&&x.length<=40&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:?\d{2})$/.test(x)&&Number.isFinite(Date.parse(x));
 if(!day(asOf)||!Array.isArray(events)||events.length>10000)throw Error('Invalid corporate action timeline');const ids=new Set();
 const out=events.map((e,i)=>{
  const allowed=['id','ticker','isin','type','amount','currency','ratio','announcementDate','knownAt','exDate','recordDate','paymentDate','effectiveDate','source','sourceId','status','version'];
  if(!e||typeof e!=='object'||Array.isArray(e)||Object.keys(e).some(k=>!allowed.includes(k))||typeof e.id!=='string'||!/^[A-Za-z0-9._:-]{1,100}$/.test(e.id)||ids.has(e.id)||!ticker(e.ticker)||!['DIVIDEND','SPLIT','MERGER','SPINOFF','OTHER'].includes(e.type)||typeof e.source!=='string'||!e.source.trim()||e.source.length>180||/[\x00-\x1f]/.test(e.source))throw Error('Invalid corporate action '+(i+1));
  ids.add(e.id);for(const k of ['announcementDate','exDate','recordDate','paymentDate','effectiveDate'])if(e[k]!==undefined&&e[k]!==null&&!day(e[k]))throw Error('Invalid corporate action date '+k);
  if(e.knownAt!==undefined&&e.knownAt!==null&&!instant(e.knownAt))throw Error('Invalid corporate action knownAt');
  if(e.announcementDate&&e.knownAt&&Date.parse(e.knownAt)<Date.parse(e.announcementDate+'T00:00:00Z'))throw Error('knownAt precedes announcementDate');
  if(e.isin!==undefined&&e.isin!==null&&(typeof e.isin!=='string'||e.isin.length>36))throw Error('Invalid corporate action ISIN');
  if(e.type==='DIVIDEND'){requireNum(e.amount,0,1e8,'corporate action dividend amount');if(typeof e.currency!=='string'||!/^[A-Z]{3}$/.test(e.currency)||(!e.exDate&&!e.recordDate))throw Error('Dividend requires currency and exDate or recordDate');if(e.exDate&&e.recordDate&&e.exDate>e.recordDate||e.recordDate&&e.paymentDate&&e.recordDate>e.paymentDate||e.exDate&&e.paymentDate&&e.exDate>e.paymentDate)throw Error('Inconsistent dividend event dates');}
  if(e.type==='SPLIT'){requireNum(e.ratio,1e-6,1e6,'split ratio');if(!e.effectiveDate)throw Error('Split requires effectiveDate');}
  if(e.status!==undefined&&!['announced','confirmed','corrected','cancelled','superseded','unknown'].includes(e.status))throw Error('Invalid corporate action status');
  if(e.version!==undefined&&(!Number.isInteger(e.version)||e.version<1||e.version>1000000))throw Error('Invalid corporate action version');
  const effectiveDate=e.effectiveDate??e.exDate??e.recordDate??e.paymentDate??null;
  return {...e,announcementDate:e.announcementDate??null,knownAt:e.knownAt??null,exDate:e.exDate??null,recordDate:e.recordDate??null,paymentDate:e.paymentDate??null,effectiveDate,temporallyKnown:e.knownAt!==undefined&&e.knownAt!==null&&Date.parse(e.knownAt)<=Date.parse(asOf+'T00:00:00.000Z'),temporallyEffective:!!effectiveDate&&effectiveDate<=asOf,provenanceStatus:'user-supplied-unverified'};
 });
 return out;
}
function eligibleCorporateActions(events,targetDate,knowledgeCutoff){
 if(!day(targetDate))throw Error('Invalid corporate action target date');const cutoff=knowledgeCutoff??(targetDate+'T00:00:00.000Z');if(typeof cutoff!=='string'||!Number.isFinite(Date.parse(cutoff))||new Date(Date.parse(cutoff)).toISOString().slice(0,10)!==targetDate)throw Error('Invalid or future corporate action knowledge cutoff');
 const normalized=normalizeCorporateActionTimeline(events,targetDate),eligible=[],excluded=[];
 for(const e of normalized){let reason=null;if(!e.knownAt)reason='unknown-known-at';else if(Date.parse(e.knownAt)>Date.parse(cutoff))reason='future-known';else if(!e.effectiveDate||e.effectiveDate>targetDate)reason='not-yet-effective';else if(e.status==='cancelled'||e.status==='superseded')reason=e.status;else eligible.push({...e,temporallyKnown:true,temporallyEffective:true,eligibleAtCutoff:true});if(reason)excluded.push({id:e.id,ticker:e.ticker,reason,knownAt:e.knownAt,effectiveDate:e.effectiveDate});}
 return {targetDate,knowledgeCutoff:cutoff,eligible,excluded,provenance:'Temporal eligibility only. Source labels and knownAt are user-supplied and are not independently authenticated; snapshot firstObservedAt is never substituted for knownAt.'};
}
function diffIssuerActionSnapshots(previous,currentEvents,observedAt){
 const instant=x=>typeof x==='string'&&x.length<=40&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:?\d{2})$/.test(x)&&Number.isFinite(Date.parse(x));if(!instant(observedAt))throw Error('Invalid issuer-action observation time');
 const events=normalizeCorporateActionTimeline(currentEvents,observedAt.slice(0,10));const prior=previous==null?[]:(previous?.schema==='moex-stockforecast.issuer-action-snapshot'&&previous.schemaVersion===1&&Array.isArray(previous.events)&&previous.events.length<=10000?previous.events:null);if(!prior)throw Error('Unsupported issuer-action snapshot');if(previous?.history!==undefined&&(!Array.isArray(previous.history)||previous.history.length>50000||previous.history.some(x=>!x||typeof x.type!=='string'||typeof x.id!=='string'||!instant(x.observedAt))))throw Error('Invalid issuer-action snapshot history');if(previous?.version!==undefined&&(!Number.isInteger(previous.version)||previous.version<1||previous.version>1000000))throw Error('Invalid issuer-action snapshot version');if(previous?.observedAt&&(!instant(previous.observedAt)||Date.parse(previous.observedAt)>Date.parse(observedAt)))throw Error('Issuer-action observation time moved backwards');
 const key=e=>e.id,old=new Map(),now=new Map();for(const e of prior){if(!e||typeof e.id!=='string'||old.has(key(e))||!instant(e.firstObservedAt)||!instant(e.lastObservedAt)||Date.parse(e.firstObservedAt)>Date.parse(e.lastObservedAt)||!Number.isInteger(e.version)||e.version<1||!['announced','confirmed','corrected','cancelled','superseded','unknown','removed-from-feed'].includes(e.status))throw Error('Invalid or duplicate previous issuer action');old.set(key(e),e);}for(const e of events){if(now.has(key(e)))throw Error('Duplicate issuer action');now.set(key(e),e);}
 const changes=[],out=[];for(const [id,e] of now){const p=old.get(id);if(!p){changes.push({type:'inserted',id,observedAt,knownAt:e.knownAt});out.push({...e,firstObservedAt:observedAt,lastObservedAt:observedAt,version:1,status:e.status??'unknown'});continue;}
  const fields=['ticker','isin','type','amount','currency','ratio','announcementDate','knownAt','exDate','recordDate','paymentDate','effectiveDate','source','sourceId','status'];const reappeared=p.status==='removed-from-feed',changed=fields.some(k=>(p[k]??null)!==(e[k]??null)),version=(p.version??1)+((changed||reappeared)?1:0);if(changed)changes.push({type:'updated',id,observedAt,before:Object.fromEntries(fields.map(k=>[k,p[k]??null])),after:Object.fromEntries(fields.map(k=>[k,e[k]??null])),knownAt:e.knownAt??null});if(reappeared)changes.push({type:'reappeared-in-feed',id,observedAt,knownAt:e.knownAt??null,notEvidenceOfCancellation:true});out.push({...e,firstObservedAt:p.firstObservedAt??observedAt,lastObservedAt:observedAt,version,status:e.status??'unknown'});
 }
 for(const [id,e] of old)if(!now.has(id)){if(e.status==='removed-from-feed'){out.push(e);continue;}changes.push({type:'removed-from-feed',id,observedAt,notEvidenceOfCancellation:true,knownAt:e.knownAt??null});out.push({...e,lastObservedAt:observedAt,status:'removed-from-feed',removedObservedAt:observedAt,notEvidenceOfCancellation:true});}
 const history=[...(previous?.history??[]),...changes];if(history.length>50000)throw Error('Issuer-action history limit exceeded');return {schema:'moex-stockforecast.issuer-action-snapshot',schemaVersion:1,version:(previous?.version??0)+1,observedAt,events:out,changes,history,summary:{inserted:changes.filter(x=>x.type==='inserted').length,updated:changes.filter(x=>x.type==='updated').length,removedFromFeed:changes.filter(x=>x.type==='removed-from-feed').length,reappearedInFeed:changes.filter(x=>x.type==='reappeared-in-feed').length},provenance:'Versioned observation history. Feed removal is not cancellation evidence. firstObservedAt is observation time, never issuer publication/knownAt.'};
}


// DATA-08.5: strict portable issuer-action feed. Metadata is not authenticated.
function importIssuerCorporateActionFeed(input){
 let pack=input;if(typeof input==='string'){if(input.length>2000000)throw Error('Corporate-action feed exceeds 2 MB');try{pack=JSON.parse(input)}catch{throw Error('Invalid corporate-action feed JSON')}}
 if(!pack||typeof pack!=='object'||Array.isArray(pack)||Object.keys(pack).some(k=>!['schema','schemaVersion','source','events'].includes(k))||pack.schema!=='moex-stockforecast.issuer-corporate-action-feed'||pack.schemaVersion!==1||!pack.source||typeof pack.source!=='object'||Array.isArray(pack.source)||!Array.isArray(pack.events)||pack.events.length>10000)throw Error('Unsupported issuer corporate-action feed schema/version');
 const source=pack.source,allowedSource=['id','name','uri','provider','retrievedAt'];if(Object.keys(source).some(k=>!allowedSource.includes(k))||typeof source.id!=='string'||!/^[A-Za-z0-9._:-]{1,80}$/.test(source.id)||typeof source.name!=='string'||!source.name.trim()||source.name.length>180||/[\u0000-\u001f]/.test(source.name))throw Error('Invalid corporate-action feed source');
 const instant=x=>typeof x==='string'&&x.length<=40&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(Z|[+-]\d{2}:?\d{2})$/.test(x)&&Number.isFinite(Date.parse(x));
 if(!instant(source.retrievedAt))throw Error('Feed retrievedAt must be an explicit ISO timestamp');
 if(source.uri!==undefined){let u;try{u=new URL(source.uri)}catch{throw Error('Invalid corporate-action source URI')}if(u.protocol!=='https:'||u.username||u.password||u.href.length>2000)throw Error('Corporate-action source URI must be HTTPS without credentials')}
 if(source.provider!==undefined&&(typeof source.provider!=='string'||!source.provider.trim()||source.provider.length>80))throw Error('Invalid corporate-action provider');
 const events=pack.events.map((e,i)=>{if(!e||typeof e!=='object'||Array.isArray(e))throw Error('Invalid corporate action '+(i+1));if(e.source!==undefined&&e.source!==source.name||e.sourceId!==undefined&&e.sourceId!==source.id)throw Error('Corporate-action event source does not match feed envelope');if(e.knownAt!==undefined&&e.knownAt!==null&&(!instant(e.knownAt)||Date.parse(e.knownAt)>Date.parse(source.retrievedAt)))throw Error('Corporate-action knownAt is later than feed retrieval time');return{...e,source:source.name,sourceId:source.id}});
 const normalized=normalizeCorporateActionTimeline(events,source.retrievedAt.slice(0,10));
 return{schema:'moex-stockforecast.issuer-corporate-action-feed',schemaVersion:1,source:{...source,originVerified:false,authentication:'not-performed'},events:normalized.map(e=>({...e,retrievedAt:source.retrievedAt})),summary:{events:normalized.length,withAnnouncementDate:normalized.filter(e=>e.announcementDate).length,withKnownAt:normalized.filter(e=>e.knownAt).length,withExDate:normalized.filter(e=>e.exDate).length,withPaymentDate:normalized.filter(e=>e.paymentDate).length,unknownKnownAt:normalized.filter(e=>!e.knownAt).length},provenance:'Imported feed metadata only. URI, provider name, announcement time and knownAt are not independently authenticated; missing dates are never inferred.'};
}
function exportIssuerCorporateActionFeed(feed){if(!feed||typeof feed!=='object'||Array.isArray(feed))throw Error('Invalid corporate-action feed export');const src=feed.source||{},source={id:src.id,name:src.name,...(src.uri?{uri:src.uri}:{}),...(src.provider?{provider:src.provider}:{}),retrievedAt:src.retrievedAt},events=(feed.events||[]).map(e=>{const x={...e};for(const k of ['temporallyKnown','temporallyEffective','provenanceStatus','retrievedAt'])delete x[k];return x});const clean=importIssuerCorporateActionFeed({schema:'moex-stockforecast.issuer-corporate-action-feed',schemaVersion:1,source,events});return{schema:clean.schema,schemaVersion:clean.schemaVersion,source,events:clean.events.map(e=>{const x={...e};for(const k of ['temporallyKnown','temporallyEffective','provenanceStatus','retrievedAt'])delete x[k];return x})}}

// DATA-08.6: replay raw OHLCV bars for each as-of date using only splits
// effective by the target date and known no later than its end-of-day cutoff.
function replaySplitAdjustmentsAsOf(rows,splits,asOfDates,opts={}){
 const instant=x=>typeof x==='string'&&x.length<=40&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(Z|[+-]\d{2}:?\d{2})$/.test(x)&&Number.isFinite(Date.parse(x));
 if(!Array.isArray(rows)||rows.length<2||rows.length>10000||!Array.isArray(splits)||splits.length>2000||!Array.isArray(asOfDates)||!asOfDates.length||asOfDates.length>1000||!opts||typeof opts!=='object'||Object.keys(opts).some(k=>!['maxPairs','cutoffs'].includes(k)))throw Error('Invalid split replay input');
 const maxPairs=opts.maxPairs??2000000;if(!Number.isInteger(maxPairs)||maxPairs<1||maxPairs>5000000)throw Error('Invalid split replay workload limit');
 let prev='';const bars=rows.map((r,i)=>{if(!r||typeof r!=='object'||Array.isArray(r)||Object.keys(r).some(k=>!['date','open','high','low','close','volume'].includes(k))||!day(r.date)||r.date<=prev||!finite(r.close,1e-8,1e12))throw Error('Invalid or unsorted split replay bar '+(i+1));prev=r.date;const out={date:r.date,close:r.close};for(const k of ['open','high','low'])if(r[k]!==undefined){if(!finite(r[k],1e-8,1e12))throw Error('Invalid split replay '+k);out[k]=r[k]}if(r.volume!==undefined){if(!finite(r.volume,0,1e15))throw Error('Invalid split replay volume');out.volume=r.volume}if(out.high!==undefined&&out.low!==undefined&&out.high<out.low)throw Error('Invalid OHLC range');return out});
 const ids=new Set(),actions=splits.map((e,i)=>{if(!e||typeof e!=='object'||Array.isArray(e)||Object.keys(e).some(k=>!['id','ticker','effectiveDate','ratio','knownAt','source','status','version'].includes(k))||typeof e.id!=='string'||!/^[A-Za-z0-9._:-]{1,100}$/.test(e.id)||ids.has(e.id)||!ticker(e.ticker)||!day(e.effectiveDate)||!finite(e.ratio,1e-6,1e6)||!instant(e.knownAt)||typeof e.source!=='string'||!e.source.trim()||e.source.length>180||e.status!==undefined&&!['announced','confirmed','corrected','cancelled','superseded','unknown'].includes(e.status))throw Error('Invalid split replay event '+(i+1));ids.add(e.id);return{...e}}).sort((a,b)=>a.effectiveDate.localeCompare(b.effectiveDate)||a.id.localeCompare(b.id));
 let last='';for(const d of asOfDates){if(!day(d)||d<=last||!bars.some(x=>x.date===d))throw Error('As-of dates must be ascending exact bar dates');last=d}const cutoffs=opts.cutoffs??asOfDates.map(d=>d+'T00:00:00.000Z');if(!Array.isArray(cutoffs)||cutoffs.length!==asOfDates.length||cutoffs.some((x,i)=>typeof x!=='string'||!instant(x)||new Date(Date.parse(x)).toISOString().slice(0,10)!==asOfDates[i]))throw Error('Split replay cutoffs must contain one explicit ISO timestamp within each as-of UTC date');
 const pairs=asOfDates.reduce((n,d)=>n+bars.findIndex(x=>x.date===d)+1,0);if(pairs>maxPairs)throw Error('Split replay workload exceeds configured limit');
 const snapshots=[];for(let ai=0;ai<asOfDates.length;ai++){const asOf=asOfDates[ai],cutoff=Date.parse(cutoffs[ai]),eligible=actions.filter(e=>e.effectiveDate<=asOf&&Date.parse(e.knownAt)<=cutoff&&e.status!=='cancelled'&&e.status!=='superseded'),excluded=actions.filter(e=>!eligible.includes(e)).map(e=>({id:e.id,ticker:e.ticker,effectiveDate:e.effectiveDate,knownAt:e.knownAt,reason:e.status==='cancelled'||e.status==='superseded'?e.status:e.effectiveDate>asOf?'not-yet-effective':Date.parse(e.knownAt)>cutoff?'not-known-at-cutoff':'not-eligible'})),end=bars.findIndex(x=>x.date===asOf);
  const adjustedRows=bars.slice(0,end+1).map(bar=>{let factor=1;const applied=[];for(const e of eligible)if(e.effectiveDate>bar.date){factor*=e.ratio;applied.push(e.id)}if(!Number.isFinite(factor)||factor<=0||factor>1e12)throw Error('Split adjustment factor overflow');const out={date:bar.date,close:bar.close/factor,splitAdjustment:{factor,asOf,appliedEventIds:applied}};for(const k of ['open','high','low'])if(bar[k]!==undefined)out[k]=bar[k]/factor;if(bar.volume!==undefined)out.volume=bar.volume*factor;return out});
  snapshots.push({asOf,cutoff:new Date(cutoff).toISOString(),adjustedRows,eligibleSplits:eligible.map(e=>({id:e.id,ticker:e.ticker,effectiveDate:e.effectiveDate,ratio:e.ratio,knownAt:e.knownAt,source:e.source})),excludedSplits:excluded,provenance:'As-of split replay. Only events effective by the target date and known by the explicit cutoff are applied; date-only defaults use 00:00 UTC conservatively to earlier bars. Source labels and knownAt are not independently authenticated.'});
 }
 return{schema:'moex-stockforecast.split-replay',schemaVersion:1,snapshots,method:'For each as-of date, earlier OHLC prices are divided by the product of eligible new-shares/old-shares ratios; historical volume is multiplied by the same factor. Events not known at the cutoff are excluded.',workloadPairs:pairs,sourceVerified:false};
}

/* DATA-08.10: append-only corporate-action lifecycle with document-backed commands.
   User-supplied document references are recorded, never authenticated by this module. */
function applyCorporateActionCommand(previous,command){
 const instant=x=>typeof x==='string'&&x.length<=40&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:?\d{2})$/.test(x)&&Number.isFinite(Date.parse(x));
 const allowed=['commandId','actionId','type','observedAt','documentRef','event','patch'];if(!command||typeof command!=='object'||Array.isArray(command)||Object.keys(command).some(k=>!allowed.includes(k))||typeof command.commandId!=='string'||!/^[A-Za-z0-9._:-]{1,100}$/.test(command.commandId)||typeof command.actionId!=='string'||!/^[A-Za-z0-9._:-]{1,100}$/.test(command.actionId)||!['ANNOUNCE','CONFIRM','CORRECT','CANCEL'].includes(command.type)||!instant(command.observedAt)||typeof command.documentRef!=='string'||command.documentRef.length>500||!(/^(https:\/\/[^\s]{1,450}|DOC:[A-Za-z0-9._:-]{1,100})$/.test(command.documentRef)))throw Error('Invalid corporate-action lifecycle command');
 const state=previous??{schema:'moex-stockforecast.corporate-action-lifecycle',schemaVersion:1,version:0,observedAt:null,events:[],history:[],commandIds:[]};if(!state||state.schema!=='moex-stockforecast.corporate-action-lifecycle'||state.schemaVersion!==1||!Number.isInteger(state.version)||state.version<0||!Array.isArray(state.events)||!Array.isArray(state.history)||!Array.isArray(state.commandIds)||state.events.length>10000||state.history.length>50000||state.commandIds.length>50000)throw Error('Invalid previous corporate-action lifecycle snapshot');if(state.commandIds.includes(command.commandId))throw Error('Duplicate corporate-action command ID');if(state.observedAt&&(!instant(state.observedAt)||Date.parse(command.observedAt)<Date.parse(state.observedAt)))throw Error('Corporate-action observation time moved backwards');
 const eventFields=['id','ticker','isin','type','amount','currency','ratio','announcementDate','knownAt','exDate','recordDate','paymentDate','effectiveDate','source','sourceId','status'];const cleanEvent=e=>Object.fromEntries(eventFields.filter(k=>e[k]!==undefined).map(k=>[k,e[k]]));const stateIds=new Set();for(const e of state.events){if(!e||typeof e.id!=='string'||stateIds.has(e.id)||!Number.isInteger(e.version)||e.version<1||!['announced','confirmed','corrected','cancelled','superseded','unknown'].includes(e.status)||!instant(e.firstObservedAt)||!instant(e.lastObservedAt)||Date.parse(e.firstObservedAt)>Date.parse(e.lastObservedAt)||!/^https:\/\/[^\s]{1,450}$|^DOC:[A-Za-z0-9._:-]{1,100}$/.test(e.documentRef||''))throw Error('Invalid corporate-action lifecycle event state');stateIds.add(e.id);normalizeCorporateActionTimeline([cleanEvent(e)],state.observedAt?.slice(0,10)??command.observedAt.slice(0,10));}const commandSet=new Set(state.commandIds);if(commandSet.size!==state.commandIds.length||state.history.length!==state.commandIds.length||state.history.some((h,i)=>!h||h.commandId!==state.commandIds[i]||h.sequence!==i+1))throw Error('Invalid corporate-action lifecycle command history');
 const events=state.events.map(x=>({...x})),idx=events.findIndex(x=>x.id===command.actionId),current=idx>=0?events[idx]:null;let next;
 if(command.type==='ANNOUNCE'){
  if(current)throw Error('Corporate action already exists; use CORRECT or a new action ID');if(!command.event||typeof command.event!=='object'||Array.isArray(command.event)||command.event.id!==command.actionId)throw Error('ANNOUNCE requires an event with matching actionId');const normalized=normalizeCorporateActionTimeline([{...command.event,status:'announced'}],command.observedAt.slice(0,10))[0];if(!normalized.knownAt||Date.parse(normalized.knownAt)>Date.parse(command.observedAt))throw Error('ANNOUNCE requires knownAt not later than observedAt');next={...normalized,status:'announced',version:1,documentRef:command.documentRef,firstObservedAt:command.observedAt,lastObservedAt:command.observedAt};events.push(next);
 }else{
  if(!current)throw Error('Corporate action does not exist');if(current.status==='cancelled'||current.status==='superseded')throw Error('Cancelled/superseded corporate action is terminal; create a new action ID');
  if(command.type==='CONFIRM'){if(current.status!=='announced')throw Error('CONFIRM is only allowed from announced state');const normalized=normalizeCorporateActionTimeline([{...cleanEvent(current),status:'confirmed',knownAt:command.observedAt}],command.observedAt.slice(0,10))[0];next={...normalized,status:'confirmed',version:current.version+1,documentRef:command.documentRef,firstObservedAt:current.firstObservedAt,lastObservedAt:command.observedAt};}
  else if(command.type==='CORRECT'){if(!['announced','confirmed','corrected'].includes(current.status)||!command.patch||typeof command.patch!=='object'||Array.isArray(command.patch))throw Error('CORRECT requires an active action and patch');const patchAllowed=['amount','currency','ratio','announcementDate','exDate','recordDate','paymentDate','effectiveDate','source','sourceId'];if(Object.keys(command.patch).length===0||Object.keys(command.patch).some(k=>!patchAllowed.includes(k)))throw Error('Invalid corporate-action correction fields');const merged={...cleanEvent(current),...command.patch,knownAt:command.observedAt,status:'corrected'};const normalized=normalizeCorporateActionTimeline([merged],command.observedAt.slice(0,10))[0];next={...normalized,status:'corrected',version:current.version+1,documentRef:command.documentRef,firstObservedAt:current.firstObservedAt,lastObservedAt:command.observedAt};}
  else{if(!['announced','confirmed','corrected'].includes(current.status))throw Error('CANCEL is not allowed from current state');const normalized=normalizeCorporateActionTimeline([{...cleanEvent(current),status:'cancelled',knownAt:command.observedAt}],command.observedAt.slice(0,10))[0];next={...normalized,status:'cancelled',version:current.version+1,documentRef:command.documentRef,firstObservedAt:current.firstObservedAt,lastObservedAt:command.observedAt};}
  events[idx]=next;
 }
 const history=[...state.history,{sequence:state.history.length+1,commandId:command.commandId,actionId:command.actionId,type:command.type,observedAt:command.observedAt,documentRef:command.documentRef,previousStatus:current?.status??null,nextStatus:next.status,previousVersion:current?.version??0,nextVersion:next.version,patch:command.type==='CORRECT'?{...command.patch}:null}];return{schema:'moex-stockforecast.corporate-action-lifecycle',schemaVersion:1,version:state.version+1,observedAt:command.observedAt,events:events.sort((a,b)=>a.id.localeCompare(b.id)),history,commandIds:[...state.commandIds,command.commandId],provenance:'Append-only state transitions with document references supplied by the user. Document authenticity and issuer authority are not independently verified.'};
}
function replayCorporateActionLifecycle(commands){if(!Array.isArray(commands)||commands.length>50000)throw Error('Invalid corporate-action command history');let state=null;for(const command of commands)state=applyCorporateActionCommand(state,command);return state??{schema:'moex-stockforecast.corporate-action-lifecycle',schemaVersion:1,version:0,observedAt:null,events:[],history:[],commandIds:[],provenance:'Empty lifecycle; no corporate-action commands supplied.'};}
const api=Object.freeze({normalizeCorporateActionTimeline,eligibleCorporateActions,diffIssuerActionSnapshots,applyCorporateActionCommand,replayCorporateActionLifecycle,importIssuerCorporateActionFeed,exportIssuerCorporateActionFeed,replaySplitAdjustmentsAsOf,analyzePortfolioRisk,stressDividendPortfolio,stressPortfolioCombined,diffCorporateActionSnapshots,exportStressScenarios,importStressScenarios,exportStressScenariosCsv,importStressScenariosCsv,replayStressScenarios,reconcileCorporateActionEvidence,validateSettlementCalendar,exportSettlementCalendar,importSettlementCalendar,validateTaxRules,exportTaxRules,importTaxRules,validateFeeRules,exportFeeRules,importFeeRules,calculateFeeScenario,applyPartialFillFees,applyFeesToBacktest,calculateNetInvestmentResult,buildLedgerEvents,confirmLedgerImport,rollbackLedgerImport,forecastTotalReturn,evaluateTotalReturnWalkForward,returnComparison,compareBacktestBenchmark,prepareSavedBacktest,tax,history,dividendQuality,splitHistory,lastEligibleTrade,entitlement,totalReturn,optimize,project,capitalFor,anniversary,ticker});root.SF4Dividend=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);
