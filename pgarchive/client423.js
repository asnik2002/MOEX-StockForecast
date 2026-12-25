/* 423 — advanced analytics, reviewed reconciliation, multi-cycle strategy. */
const Financial423=(()=>{
 const ck=(x,m)=>{if(!x)throw Error(m)},S=100000000n,when=Financial422Sessions.when,hash=Financial420.hash,dec=Financial422.dec,str=Financial422.str;
 const currency=x=>typeof x==='string'&&/^[A-Z]{3}$/.test(x)&&!['XXX','XTS','UNK','ZZZ'].includes(x),sha=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
 const mul=(a,b)=>{let n=a*b,k=n<0n?-1n:1n;return k*((n*k+S/2n)/S)},day=x=>typeof x==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&Number.isFinite(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
 const visible=(r,o)=>Number.isSafeInteger(r.publication)&&r.publication>=0&&r.publication<=o.publication&&when(r.knownAt)<=when(o.cutoff);
 const origin=o=>{ck(o&&Number.isSafeInteger(o.publication)&&o.publication>=0,'Origin required');return when(o.cutoff)};
 function xirr(flows){
  ck(Array.isArray(flows)&&flows.length>=2&&flows.length<=20000,'XIRR flow count');let by=new Map;
  for(let f of flows){ck(day(f.date),'XIRR date');by.set(f.date,(by.get(f.date)||0n)+dec(f.amount,true))}
  let a=[...by].filter(([,v])=>v!==0n).sort((a,b)=>a[0].localeCompare(b[0]));if(a.length<2)return {rate:null,reason:'no distinct nonzero dated flows'};
  let signs=a.map(([,v])=>v<0n?-1:1),changes=signs.slice(1).filter((n,i)=>n!==signs[i]).length;if(changes!==1)return {rate:null,reason:'no unique conventional sign-change root; multiple roots possible'};
  let d0=Date.parse(a[0][0]),v=a.map(([d,n])=>[(Date.parse(d)-d0)/86400000/365,Number(n)/Number(S)]),scale=v.reduce((s,[,n])=>s+Math.abs(n),0);if(!Number.isFinite(scale)||!scale)return {rate:null,reason:'range'};
  // Evaluate in log-rate space with normalized exponents; sign is unchanged.
  const npv=y=>{let top=Math.max(...v.map(([t])=>-t*y));return v.reduce((s,[t,n])=>s+n/scale*Math.exp(-t*y-top),0)};
  let lo=Math.log(1e-8),hi=Math.log(1e8),l=npv(lo),h=npv(hi);if(!Number.isFinite(l)||!Number.isFinite(h)||l*h>0)return {rate:null,reason:'root outside supported range'};
  for(let i=0;i<160;i++){let m=(lo+hi)/2,z=npv(m);if(z===0||hi-lo<1e-13){lo=hi=m;break}if(Math.sign(z)===Math.sign(l)){lo=m;l=z}else hi=m}
  let log=(lo+hi)/2,rate=Math.expm1(log),res=npv(log);return {rate,normalizedResidual:res,method:'ACT/365 XIRR; single sign change; bounded log-rate bisection',datedFlows:a.map(([date,amount])=>({date,amount:str(amount)}))};
 }
 // Exact TWR with explicit pre-flow and post-flow NAV at every external cash-flow boundary.
 async function boundaryPerformance(x){
  ck(currency(x.baseCurrency)&&Array.isArray(x.points)&&x.points.length>=2&&x.points.length<=20000,'Valuation boundary count');
  let points=[],chain=1,peak=1,dd=0,prev=null,flows=[],ids=new Set;
  for(let p of x.points){let t=origin(p.origin);ck((!prev||t>prev.t&&p.origin.publication>=prev.marker)&&sha(p.evidenceId)&&Array.isArray(p.flows),'strictly ordered evidence-backed boundaries');
   let before=dec(p.beforeNav),after=dec(p.afterNav),f=0n;
   for(let q of p.flows){ck(typeof q.id==='string'&&q.id.length>0&&q.id.length<=80&&!ids.has(q.id)&&sha(q.evidenceId)&&when(q.at)===t,'flow boundary identity/time');ids.add(q.id);let n=dec(q.amountBase,true);ck(n!==0n,'zero external flow');f+=n;flows.push({date:new Date(t).toISOString().slice(0,10),amount:str(-n),id:q.id})}
   ck(before+f===after&&before>=0n&&after>=0n,'pre/post NAV does not reconcile with external cash flow');
   let period=null;if(prev){ck(prev.after>0n,'zero starting NAV; split performance into separate periods');period=Number(before)/Number(prev.after)-1;ck(Number.isFinite(period)&&period>=-1,'invalid return');chain*=1+period;ck(Number.isFinite(chain),'performance overflow');peak=Math.max(peak,chain);dd=Math.max(dd,1-chain/peak)}
   points.push({origin:p.origin,beforeNav:str(before),afterNav:str(after),externalFlow:str(f),periodReturn:period,linkedReturn:chain-1,evidenceId:p.evidenceId});prev={after,t,marker:p.origin.publication};
  }
  // Opening investment is before first flow, all external flows are investor perspective.
  let first=x.points[0],last=x.points.at(-1),initial=dec(first.beforeNav),terminal=dec(last.afterNav);
  if(initial)flows.unshift({date:new Date(when(first.origin.cutoff)).toISOString().slice(0,10),amount:str(-initial),id:'opening-NAV'});
  if(terminal)flows.push({date:new Date(when(last.origin.cutoff)).toISOString().slice(0,10),amount:str(terminal),id:'terminal-NAV'});
  let out={kind:'advanced-performance',baseCurrency:x.baseCurrency,points,linkedReturn:chain-1,maxDrawdown:dd,xirr:flows.length>=2?xirr(flows):{rate:null,reason:'insufficient flows'},scope:'Exact arithmetic of supplied pre/post boundary NAVs; completeness and authenticity of source valuations not independently certified.'};return {...out,runHash:await hash(out)}
 }
 // Mark-to-market FX attribution for unchanged quantities, with exact fixed-point bridge incl. rounding residual.
 async function attribution(x){
  ck(currency(x.baseCurrency)&&Array.isArray(x.positions)&&x.positions.length>0&&x.positions.length<=1000,'attribution positions');
  const a=origin(x.start),b=origin(x.end);ck(b>a&&x.end.publication>=x.start.publication,'origin sequence');let ids=new Set,out=[],total=0n,market=0n,fx=0n,cross=0n,res=0n;
  for(let p of x.positions){ck(Financial419.isin(p.isin)&&currency(p.currency)&&!ids.has(p.isin),'position identity');ids.add(p.isin);let q=dec(p.quantity);ck(q>0n&&p.unchangedQuantity===true,'unchanged position required');
   const obs=(r,o)=>{ck(sha(r.evidenceId)&&visible(r,o)&&when(r.at)<=when(r.knownAt)&&when(r.at)<=origin(o),'unavailable mark');let n=dec(r.value);ck(n>0n,'positive mark');return n};
   let p0=obs(p.priceStart,x.start),p1=obs(p.priceEnd,x.end),r0=p.currency===x.baseCurrency?S:obs(p.fxStart,x.start),r1=p.currency===x.baseCurrency?S:obs(p.fxEnd,x.end);
   let v0=mul(mul(q,p0),r0),v1=mul(mul(q,p1),r1),m=mul(mul(q,p1-p0),r0),f=mul(mul(q,p0),r1-r0),c=mul(mul(q,p1-p0),r1-r0),d=v1-v0,e=d-m-f-c;
   total+=d;market+=m;fx+=f;cross+=c;res+=e;out.push({isin:p.isin,startValue:str(v0),endValue:str(v1),priceEffect:str(m),fxEffect:str(f),interaction:str(c),roundingResidual:str(e),change:str(d)});
  }
  let result={kind:'fx-attribution',baseCurrency:x.baseCurrency,positions:out,change:str(total),priceEffect:str(market),fxEffect:str(fx),interaction:str(cross),roundingResidual:str(res),scope:'Static unchanged quantities; no attribution of intraperiod trades, dividends or external cash flows.'};return {...result,runHash:await hash(result)}
 }
 async function accruedPortfolio(x){
  let r=await Financial422.portfolio(x),total=0n,missing=[],entitlements=[],taxes=new Map;
  for(const a of x.expectedTaxes||[]){ck(typeof a.account==='string'&&typeof a.entitlementId==='string'&&sha(a.evidenceId)&&visible(a,x.origin),'expected tax evidence unavailable');let key=a.account+'|'+a.entitlementId;ck(!taxes.has(key),'duplicate expected tax');taxes.set(key,a)}
  for(let a of r.accounts)for(let e of a.ledger.entitlements){let t=taxes.get(a.id+'|'+e.id),gross=dec(e.gross),net=null;if(t&&dec(t.amount)<=gross){let n=gross-dec(t.amount);if(e.currency===x.baseCurrency)net=n;else{
    const candidates=(x.fx||[]).filter(f=>f.currency===e.currency&&f.base===x.baseCurrency&&visible(f,x.origin)&&when(f.at)<=when(f.knownAt)&&when(f.at)<=origin(x.origin)&&origin(x.origin)-when(f.at)<=(x.maxAgeHours??120)*3600000&&sha(f.evidenceId));
    candidates.sort((a,b)=>when(b.at)-when(a.at)||b.publication-a.publication);let f=candidates[0];if(f){ck(!candidates.some(q=>when(q.at)===when(f.at)&&q.publication===f.publication&&q.rate!==f.rate),'conflicting FX revision');let rate=dec(f.rate);ck(rate>0n,'positive FX');net=mul(n,rate)}
   }}if(net===null)missing.push(a.id+'|'+e.id);else total+=net;entitlements.push({account:a.id,entitlementId:e.id,currency:e.currency,gross:e.gross,expectedTax:t?t.amount:null,netBase:net===null?null:str(net)});
  }
  let complete=r.complete&&missing.length===0,ans={kind:'accrued-portfolio',base:r,entitlements,missing,complete,accruedBase:missing.length?null:str(total),navIncludingAccruals:complete?str(dec(r.navBase,true)+total):null,scope:'Unpaid reviewed dividend entitlements; explicit expected tax and PIT FX required, no default zero tax.'};return {...ans,runHash:await hash(ans)}
 }
 // Explicit broker column map. No guesswork, no broker-specific certification.
 function mapCsv(raw,m){
  ck(typeof raw==='string'&&raw.length<=12*1024*1024&&m&&[',',';','\t'].includes(m.delimiter)&&['.',','].includes(m.decimalSeparator)&&m.columns&&typeof m.columns==='object','explicit CSV format mapping required');
  let rows=[],r=[],v='',quoted=false,closed=false,d=m.delimiter;raw=raw.replace(/^\uFEFF/,'');
  for(let i=0;i<raw.length;i++){let c=raw[i];if(quoted){if(c==='"'){if(raw[i+1]==='"'){v+='"';i++}else{quoted=false;closed=true}}else v+=c;continue}
   if(c==='"'){ck(!v&&!closed,'invalid quote');quoted=true;continue}
   if(c===d||c==='\r'||c==='\n'){if(c==='\r'&&raw[i+1]==='\n')i++;r.push(v);v='';closed=false;if(c!==d){rows.push(r);r=[];ck(rows.length<=20001,'row limit')}continue}ck(!closed,'invalid CSV after quote');v+=c
  }
  ck(!quoted,'unclosed CSV quote');if(v||r.length||closed){r.push(v);rows.push(r)}ck(rows.length>1,'CSV empty');let hdr=rows.shift();ck(new Set(hdr).size===hdr.length,'duplicate source headers');
  let fields=['id','type','at','currency','isin','quantity','price','fee','amount','tradeId','sessionDate','settlementDate'];ck(['id','type','at','currency'].every(k=>typeof m.columns[k]==='string')&&Object.entries(m.columns).every(([k,v])=>fields.includes(k)&&hdr.includes(v))&&new Set(Object.values(m.columns)).size===Object.keys(m.columns).length,'missing/duplicate/unknown mapped column');
  let escape=v=>'"'+v.replace(/"/g,'""')+'"',out=[fields.join(',')];
  for(let r of rows){if(!r.some(Boolean))continue;ck(r.length===hdr.length,'CSV row width mismatch');let a=Object.fromEntries(fields.map(k=>[k,m.columns[k]===undefined?'':r[hdr.indexOf(m.columns[k])].trim()]));
   if(m.types){ck(Object.hasOwn(m.types,a.type),'unknown mapped type');a.type=m.types[a.type]}
   for(let k of ['quantity','price','fee','amount'])if(a[k]){let z=a[k];if(m.decimalSeparator===','){ck(!z.includes('.')&&z.split(',').length<=2,'ambiguous decimal/thousands separator');z=z.replace(',','.')}a[k]=str(dec(z))}
   Financial422.statementRow(a);out.push(fields.map(k=>escape(a[k])).join(','))
  }
  return out.join('\n')
 }
 async function importMapped(x){let normalized=x.mapping?mapCsv(x.csv,x.mapping):x.csv,r=await Financial422.brokerImport({...x,csv:normalized});return {...r,originalSourceHash:await hash(x.csv),normalizedSourceHash:await hash(normalized)}}
 // Additional reconciliation of normalized rows, with exact economic fingerprint and closing statement balances.
 async function reconcile(x){
  let normalized=x.mapping?mapCsv(x.csv,x.mapping):x.csv,r=await Financial422.reconcile({...x,csv:normalized}),rows=r.rows,onlyA=rows.filter(r=>r.status==='broker-only'),onlyB=rows.filter(r=>r.status==='ledger-only');
  let key=row=>JSON.stringify(Object.entries(row).filter(([k])=>k!=='id').sort()),a=new Map,b=new Map;
  for(let q of onlyA){let k=key(q.broker);a.set(k,[...(a.get(k)||[]),q.id])}for(let q of onlyB){let k=key(q.ledger);b.set(k,[...(b.get(k)||[]),q.id])}
  let suggestions=[];for(let [k,aa] of a){let bb=b.get(k)||[];if(bb.length)suggestions.push({brokerIds:aa,ledgerIds:bb,status:aa.length===1&&bb.length===1?'unique-economic-candidate':'ambiguous',approved:false})}
  let balances=[];if(x.closing){
   ck(Array.isArray(x.closing.cash)&&Array.isArray(x.closing.positions)&&sha(x.closing.evidenceId)&&x.ledger&&x.origin&&visible(x.closing,x.origin)&&when(x.closing.at)===origin(x.origin),'closing snapshot + matching PIT origin required');
   let l=await Financial422Sessions.ledger(x.ledger,x.origin);
   const types=new Set(['BUY','SELL','SETTLE','DEPOSIT','WITHDRAW','FEE','TAX']),norm=items=>JSON.stringify(items.filter(e=>types.has(e.type)).map(Financial422.statementRow).sort((a,b)=>a.id.localeCompare(b.id)));
   ck(norm(x.events)===norm(x.ledger.events.filter(e=>visible(e,x.origin)&&when(e.at)<=origin(x.origin))),'closing snapshot and reconciled ledger events differ');
   const compare=(a,b,k,field)=>{let aa=new Map,bb=new Map;for(let r of a){ck(!aa.has(r[k]),'duplicate broker balance');aa.set(r[k],dec(r[field],true))}for(let r of b){ck(!bb.has(r[k]),'duplicate ledger balance');bb.set(r[k],dec(r[field],true))}for(let key of new Set([...aa.keys(),...bb.keys()])){let broker=aa.get(key),local=bb.get(key);balances.push({kind:field,key,broker:broker===undefined?null:str(broker),ledger:local===undefined?null:str(local),difference:broker===undefined||local===undefined?null:str(broker-local),status:broker===undefined?'missing-broker':local===undefined?'missing-ledger':broker===local?'match':'mismatch'})}};
   compare(x.closing.cash,l.cash,'currency','settled');compare(x.closing.positions,l.positions,'isin','quantity');
  }
  let out={kind:'advanced-reconciliation',exact:r,originalSourceHash:await hash(x.csv),suggestions,balances,approved:false,scope:'Candidates, not automatic matches; compare reviewed closing settled cash and trade-date quantity, no PDF/XLSX adapter or auto-post.'};return {...out,runHash:await hash(out)}
 }
 async function strategy(x){
  ck(Array.isArray(x.assets)&&x.assets.length>=2&&x.assets.length<=30&&currency(x.currency)&&Array.isArray(x.cycles)&&x.cycles.length>=2&&x.cycles.length<=50,'2–30 assets, 2–50 cycles required');
  const start=dec(x.capital),fee=dec(x.feeRate||'0'),slip=dec(x.slippage||'0'),look=x.lookback??10,top=x.topN??x.assets.length;
  ck(start>0n&&fee<=S/20n&&slip<=S/20n&&Number.isInteger(look)&&look>=2&&look<=100&&Number.isInteger(top)&&top>=1&&top<=x.assets.length,'strategy parameters');
  let ids=new Set,hold=new Map,assets=new Map,cash=start,reserved=0n,pending=[],results=[],trades=[],prev=null,prevMarker=-1,holdingSince=new Map,peak=Number(start),dd=0;
  for(let a of x.assets){ck(!ids.has(a.isin)&&dec(a.lotSize)>0n,'asset identity or lot');ids.add(a.isin);assets.set(a.isin,a);hold.set(a.isin,0n)}
  // Conservative settlement: assumed cash availability only at end of scheduled settlement civil date.
  const settlementAt=(date,zone)=>{ck(day(date),'settlement date');return Date.parse(date+'T00:00:00Z')+86400000-(zone==='Europe/Moscow'?10800000:0)};
  function settle(t){let rest=[];for(let p of pending){if(p.at<=t){if(p.side==='BUY'){reserved-=p.amount;cash-=p.amount}else cash+=p.amount}else rest.push(p)}pending=rest;ck(cash>=reserved&&reserved>=0n,'cash settlement invariant')}
  function net(){return pending.reduce((s,p)=>s+(p.side==='BUY'?-p.amount:p.amount),0n)}
  function nav(v){let n=cash+net();for(let [id,q] of hold){if(q){let r=v.get(id).raw.at(-1);n+=mul(q,dec(r.close.toFixed(8)))}}return n}
  function cost(q,price,side){let g=mul(q,price),f=mul(g,fee);return side==='BUY'?g+f:g-f}
  function lotBudget(budget,lot,price){let lo=0n,hi=(budget+1n)*S/(lot*price)+1n;while(lo<hi){let m=(lo+hi+1n)/2n;if(cost(m*lot,price,'BUY')<=budget)lo=m;else hi=m-1n}return lo*lot}
  function rejectActions(a,o,from,to){
   if(!from)return;let latest=new Map;for(let r of a.actions||[]){if(!visible(r,o))continue;ck(r.action&&r.action.isin===a.isin&&day(r.action.effectiveDate),'action identity');let p=latest.get(r.key);if(!p||r.publication>p.publication)latest.set(r.key,r);else if(r.publication===p.publication)ck(JSON.stringify(r)===JSON.stringify(p),'conflicting action revision')}
   ck(![...latest.values()].some(r=>r.action.status==='confirmed'&&r.action.effectiveDate>=from&&r.action.effectiveDate<=to),'corporate action during holding: explicit ledger required');
  }
  for(let c of x.cycles){
   let t=origin(c.decision),end=origin(c.evaluation);ck(end>t&&c.evaluation.publication>=c.decision.publication&&(prev===null||t>=prev&&c.decision.publication>=prevMarker),'cycles must not overlap');
   settle(t);let pre=new Map,post=new Map,signals=[];
   for(let a of x.assets){let v=Financial422Sessions.series(a,c.decision),z=v.adjusted;ck(v.raw.at(-1).currency===x.currency&&z.length>look,'currency/lookback');pre.set(a.isin,v);rejectActions(a,c.decision,holdingSince.get(a.isin),v.raw.at(-1).date);let s=z.at(-1).close/z.at(-1-look).close-1;signals.push({isin:a.isin,momentum:s,target:Financial422Sessions.target(v,1),decisionHash:await hash({raw:v.raw,adjusted:z,manifest:v.manifest})})}
   let value=nav(pre);ck(value>0n,'nonpositive decision NAV');let selected=signals.filter(s=>s.momentum>0).sort((a,b)=>b.momentum-a.momentum||a.isin.localeCompare(b.isin)).slice(0,top),chosen=new Set(selected.map(s=>s.isin)),budget=selected.length?value/BigInt(selected.length):0n,orders=[];
   for(let s of signals){let a=assets.get(s.isin),v=pre.get(s.isin),lot=dec(a.lotSize),px=dec(v.raw.at(-1).close.toFixed(8)),desired=chosen.has(s.isin)?lotBudget(budget,lot,px):0n,delta=desired-hold.get(s.isin);s.desired=str(desired);s.selected=chosen.has(s.isin);if(delta){let plan=v.cal.get(s.target);if(plan?.status==='trading'&&when(plan.intervals[0].open)>t)orders.push({isin:s.isin,side:delta>0n?'BUY':'SELL',quantity:delta>0n?delta:-delta,date:s.target,at:when(plan.intervals[0].open),settlement:plan.settlementDate});else orders.push({isin:s.isin,side:delta>0n?'BUY':'SELL',quantity:delta>0n?delta:-delta,date:s.target,at:Infinity})}}
   // The decisions above cannot use any evaluation attributes. Now reveal subsequent observations.
   for(let a of x.assets){let v=Financial422Sessions.series(a,c.evaluation);ck(v.raw.at(-1).currency===x.currency,'later currency change');post.set(a.isin,v)}
   orders.sort((a,b)=>a.at-b.at||(a.side===b.side?a.isin.localeCompare(b.isin):a.side==='SELL'?-1:1));let fills=[];
   for(let o of orders){let a=assets.get(o.isin),v=post.get(o.isin),actual=v.cal.get(o.date),row=v.raw.find(r=>r.date===o.date),lot=dec(a.lotSize);let rec={isin:o.isin,side:o.side,date:o.date,requested:str(o.quantity),status:'not-filled'};
    if(!Number.isFinite(o.at)||o.at>end||!actual||actual.status!=='trading'||when(actual.intervals[0].open)!==o.at||actual.settlementDate!==o.settlement||!row){rec.reason='session revised/unknown, no closed observation';fills.push(rec);continue}
    settle(o.at);rejectActions(a,c.evaluation,holdingSince.get(o.isin)||o.date,o.date);
    let px=mul(dec(row.open.toFixed(8)),o.side==='BUY'?S+slip:S-slip);ck(px>0n,'nonpositive execution price');let q=o.quantity;
    if(o.side==='BUY'){let affordable=lotBudget(cash-reserved,lot,px);if(q>affordable)q=affordable}else{if(q>hold.get(o.isin))q=hold.get(o.isin);q=q/lot*lot}
    if(!q){rec.reason='cash/inventory constraint';fills.push(rec);continue}
    let n=cost(q,px,o.side);ck(n>=0n,'negative proceeds');let st=settlementAt(actual.settlementDate,a.zone);ck(st>o.at,'invalid settlement time');
    if(o.side==='BUY'){reserved+=n;hold.set(o.isin,hold.get(o.isin)+q);if(!holdingSince.has(o.isin))holdingSince.set(o.isin,o.date)}else{hold.set(o.isin,hold.get(o.isin)-q);if(!hold.get(o.isin))holdingSince.delete(o.isin)}
    pending.push({side:o.side,amount:n,at:st});let fill={...rec,status:q===o.quantity?'filled':'partial',quantity:str(q),price:str(px),cashAmount:str(n),executionAt:new Date(o.at).toISOString(),settlementDate:actual.settlementDate,observationHash:await hash({raw:v.raw,manifest:v.manifest})};fills.push(fill);trades.push(fill)
   }
   settle(end);for(let [id,q] of hold)if(q)rejectActions(assets.get(id),c.evaluation,holdingSince.get(id),post.get(id).raw.at(-1).date);let ending=nav(post);peak=Math.max(peak,Number(ending));dd=Math.max(dd,1-Number(ending)/peak);results.push({decision:c.decision,evaluation:c.evaluation,decisionNAV:str(value),endingNAV:str(ending),settledCash:str(cash),reserved:str(reserved),pendingNet:str(net()),signals,fills,holdings:[...hold].map(([isin,q])=>({isin,quantity:str(q)}))});prev=end;prevMarker=c.evaluation.publication;
  }
  let ending=results.at(-1).endingNAV,out={kind:'multi-cycle-strategy',cycles:results,trades,startingNAV:str(start),endingNAV:ending,totalReturn:Number(dec(ending))/Number(start)-1,maxDrawdownAtEvaluations:dd,unsettled:pending.map(p=>({...p,amount:str(p.amount),at:new Date(p.at).toISOString()})),scope:'Long-only single currency, up to 50 non-overlapping cycles, fixed decisions based on PIT close, hypothetical next-session open, sells and buys, conservative end-of-settlement-day cash release. No observed fill, no market impact, no corporate action simulation while holding, no intraday drawdown.'};return {...out,runHash:await hash(out)}
 }
 return {xirr,boundaryPerformance,attribution,accruedPortfolio,reconcile,strategy,mapCsv,importMapped};
})();
