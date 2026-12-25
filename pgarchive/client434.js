/* 427 — cash FIFO, closing/opening reconciliation and coverage; no trading. */
const Financial427=(()=>{
 const P=Financial422,S=Financial427Sessions,U=100000000n,{dec,str}=P,when=S.when,ck=(v,m)=>{if(!v)throw Error(m)},sha=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x),cu=x=>typeof x==='string'&&/^[A-Z]{3}$/.test(x)&&!['XXX','UNK','XTS','ZZZ'].includes(x),mul=(a,b)=>{let n=a*b;return n<0n?-((-n+U/2n)/U):(n+U/2n)/U},round=(a,b)=>(a+b/2n)/b;
 const vis=(e,o)=>Number.isSafeInteger(e.publication)&&e.publication>=0&&e.publication<=o.publication&&when(e.knownAt)<=when(o.cutoff)&&when(e.at)<=when(o.cutoff);
 function fxBook(x){
  let by=new Map;for(let r of x.fx){ck(cu(r.currency)&&r.currency!==x.baseCurrency&&r.base===x.baseCurrency&&sha(r.evidenceId)&&Number.isSafeInteger(r.publication)&&r.publication>=0&&when(r.at)<=when(r.knownAt)&&dec(r.rate)>0n,'Invalid FX');if(!vis(r,x.origin))continue;let k=r.currency+'|'+when(r.at)+'|'+r.publication,p=by.get(k);ck(!p||p.rate===r.rate&&p.knownAt===r.knownAt&&p.evidenceId===r.evidenceId,'Conflicting FX revision');by.set(k,r)}
  let rows=[...by.values()].sort((a,b)=>when(b.at)-when(a.at)||b.publication-a.publication);
  return (c,t)=>{if(c===x.baseCurrency)return {rate:U,evidenceId:null};let r=rows.find(r=>r.currency===c&&when(r.at)<=t&&when(r.knownAt)<=t);ck(r&&t-when(r.at)<=(x.maxAgeHours??120)*3600000,'Missing/stale cash FX: '+c);return {rate:dec(r.rate),evidenceId:r.evidenceId}}
 }
 async function accounting(x){
  let core=await Financial427Execution.execution(x),fx=fxBook(x),accounts=[];
  for(let a of x.accounts){let native=core.accounts.find(r=>r.id===a.id),lots=new Map,journal=[],pending=new Map,realized=0n,external=0n,transferBasis=0n;
   const arr=c=>{if(!lots.has(c))lots.set(c,[]);return lots.get(c)};
   const inCash=(c,q,t,e)=>{if(!q)return;let r=fx(c,t),b=mul(q,r.rate);arr(c).push({q,b,id:e.id,at:e.at,evidenceId:r.evidenceId});return b};
   const outCash=(c,q,t,e,isTransfer=false)=>{if(!q)return {value:0n,basis:0n,pnl:0n};let rem=q,basis=0n,l=arr(c);while(rem){ck(l.length,'Cash FIFO deficit '+c);let a=l[0],n=rem<a.q?rem:a.q,b=round(a.b*n,a.q);a.q-=n;a.b-=b;rem-=n;basis+=b;if(!a.q)l.shift()}let value=mul(q,fx(c,t).rate),pnl=value-basis;if(isTransfer)transferBasis+=basis;else realized+=pnl;return {value,basis,pnl:isTransfer?0n:pnl}};
   for(let e of a.ledger.events){if(!vis(e,x.origin))continue;let t=when(e.at),c=e.currency,ty=e.type,ins=0n,outs=0n,z={id:e.id,type:ty,currency:c,at:e.at,evidenceId:e.evidenceId};
    if(['BUY','SELL','BOND_BUY','BOND_SELL'].includes(ty))pending.set(e.id,ty.endsWith('BUY')?'BUY':'SELL');
    else if(ty==='SETTLE'){let p=pending.get(e.tradeId);ck(p,'Missing cash settlement');if(p==='BUY')outs=dec(e.amount);else ins=dec(e.amount);pending.delete(e.tradeId)}
    else if(ty==='DEPOSIT'){ins=dec(e.amount);external+=inCash(c,ins,t,e);z.inflowBasis=str(mul(ins,fx(c,t).rate));ins=0n}
    else if(ty==='WITHDRAW'){let q=dec(e.amount),r=outCash(c,q,t,e,true);external-=r.value;Object.assign(z,{withdrawnBasis:str(r.basis),withdrawalTranslation:str(r.value-r.basis)})}
    else if(ty==='FEE'||ty==='TAX')outs=dec(e.amount);
    else if(ty==='FX'){outs=dec(e.amount);z.receivedCurrency=e.toCurrency;z.receivedBasis=str(inCash(e.toCurrency,dec(e.toAmount),t,e))}
    else if(ty==='DIVIDEND_PAY'||ty==='COUPON_PAY')ins=dec(e.gross)-dec(e.tax);
    else if(ty==='BOND_AMORTIZATION')ins=mul(dec(e.entitledQuantity),dec(e.perShare))-dec(e.tax);
    else if(ty==='REDEMPTION')ins=mul(dec(e.quantity),dec(e.perShare))-dec(e.tax);
    else if(ty==='RIGHTS_EXERCISE')outs=mul(dec(e.quantity)*dec(e.ratioTo)/dec(e.ratioFrom),dec(e.subscriptionPrice));
    if(ins)z.inflowBasis=str(inCash(c,ins,t,e));if(outs){let r=outCash(c,outs,t,e);Object.assign(z,{disposedBasis:str(r.basis),disposalValue:str(r.value),cashFXRealized:str(r.pnl)})}journal.push(z)
   }
   let cash=[];for(let v of native.cash){let l=arr(v.currency),q=l.reduce((n,z)=>n+z.q,0n),b=l.reduce((n,z)=>n+z.b,0n);ck(str(q)===v.settled,'Cash FIFO does not reconcile '+v.currency);let r=q?fx(v.currency,when(x.origin.cutoff)):null,value=r?mul(q,r.rate):0n;cash.push({...v,baseBasis:str(b),baseValue:str(value),unrealizedFX:str(value-b),markEvidenceId:r?.evidenceId??null,lots:l.map(z=>({id:z.id,at:z.at,quantity:str(z.q),baseBasis:str(z.b),evidenceId:z.evidenceId}))})}
   accounts.push({...native,cash,cashFXRealized:str(realized),cashFXUnrealized:str(cash.reduce((n,z)=>n+dec(z.unrealizedFX,true),0n)),externalFlowsAtReference:str(external),withdrawnCashBasis:str(transferBasis),cashJournal:journal})
  }
  let result={kind:'accounting427',baseCurrency:x.baseCurrency,origin:x.origin,accounts,scope:'Long-only, settled cash FIFO, withdrawals transfer historical basis out (not realized); reference rates not executable or tax accounting; no automatic broker posting'};return {...result,runHash:await Financial420.hash(result)}
 }
 const fields={BOND_BUY:'isin quantity price accruedInterest fee sessionDate settlementDate',BOND_SELL:'isin quantity price accruedInterest fee sessionDate settlementDate',BUY:'isin quantity price fee sessionDate settlementDate',SELL:'isin quantity price fee sessionDate settlementDate',SETTLE:'tradeId amount',DEPOSIT:'amount',WITHDRAW:'amount',FEE:'amount',TAX:'amount',FX:'amount toCurrency toAmount',DIVIDEND_ENTITLEMENT:'isin paymentDate entitledQuantity perShare',COUPON_ENTITLEMENT:'isin paymentDate entitledQuantity perShare',DIVIDEND_PAY:'entitlementId gross tax',COUPON_PAY:'entitlementId gross tax',BOND_AMORTIZATION:'isin actionId entitledQuantity perShare tax basisFraction',REDEMPTION:'isin actionId quantity perShare tax',SPLIT:'isin actionId ratioFrom ratioTo',REVERSE_SPLIT:'isin actionId ratioFrom ratioTo',MERGER:'isin actionId successorISIN ratioFrom ratioTo',SPIN_OFF:'isin actionId successorISIN ratioFrom ratioTo basisFraction',RIGHTS_GRANT:'isin actionId successorISIN ratioFrom ratioTo basisFraction',RIGHTS_EXERCISE:'isin actionId successorISIN ratioFrom ratioTo quantity subscriptionPrice'};
 const nums=new Set('quantity price accruedInterest fee amount toAmount entitledQuantity perShare gross tax ratioFrom ratioTo basisFraction subscriptionPrice'.split(' '));
 function normalized(e){ck(typeof e.id==='string'&&e.id.length&&fields[e.type]&&cu(e.currency),'Unknown event / identity');let r={id:e.id,type:e.type,at:new Date(when(e.at)).toISOString(),currency:e.currency};for(let k of fields[e.type].split(' ')){ck(typeof e[k]==='string'&&e[k].length,'Missing economic field '+k);r[k]=nums.has(k)?str(dec(e[k])):e[k]}return r}
 function mapCsv427(raw,m){
  ck(typeof raw==='string'&&raw.length<=12*1024*1024&&m&&[',',';','\t'].includes(m.delimiter)&&['.',','].includes(m.decimalSeparator)&&m.columns&&typeof m.columns==='object','explicit CSV format mapping required');
  let rows=[],r=[],v='',quoted=false,closed=false,d=m.delimiter;raw=raw.replace(/^\uFEFF/,'');
  for(let i=0;i<raw.length;i++){let c=raw[i];if(quoted){if(c==='"'){if(raw[i+1]==='"'){v+='"';i++}else{quoted=false;closed=true}}else v+=c;continue}
   if(c==='"'){ck(!v&&!closed,'invalid quote');quoted=true;continue}
   if(c===d||c==='\r'||c==='\n'){if(c==='\r'&&raw[i+1]==='\n')i++;r.push(v);v='';closed=false;if(c!==d){rows.push(r);r=[];ck(rows.length<=20001,'row limit')}continue}ck(!closed,'invalid CSV after quote');v+=c
  }
  ck(!quoted,'unclosed CSV quote');if(v||r.length||closed){r.push(v);rows.push(r)}ck(rows.length>1,'CSV empty');let hdr=rows.shift();ck(new Set(hdr).size===hdr.length,'duplicate source headers');
  let cols=['id','type','at','currency',...new Set(Object.values(fields).flatMap(v=>v.split(' ')))];ck(['id','type','at','currency'].every(k=>typeof m.columns[k]==='string')&&Object.entries(m.columns).every(([k,v])=>cols.includes(k)&&hdr.includes(v))&&new Set(Object.values(m.columns)).size===Object.keys(m.columns).length,'missing/duplicate/unknown mapped column');
  let out=[];
  for(let r of rows){if(!r.some(Boolean))continue;ck(r.length===hdr.length,'CSV row width mismatch');let a=Object.fromEntries(cols.map(k=>[k,m.columns[k]===undefined?'':r[hdr.indexOf(m.columns[k])].trim()]));
   if(m.types){ck(Object.hasOwn(m.types,a.type),'unknown mapped type');a.type=m.types[a.type]}
   for(let k of nums)if(a[k]){let z=a[k];if(m.decimalSeparator===','){ck(!z.includes('.')&&z.split(',').length<=2,'ambiguous decimal/thousands separator');z=z.replace(',','.')}a[k]=str(dec(z))}
   out.push(normalized(a))
  }
  return out
 }

 async function reconcile(x){
  let a=x.account, o=x.origin, start=x.startOrigin, b=x.statement;ck(a&&b&&b.account===a.id&&sha(b.evidenceId)&&when(b.knownAt)<=when(o.cutoff)&&Number.isSafeInteger(b.publication)&&b.publication>=0&&b.publication<=o.publication&&when(start.cutoff)<when(o.cutoff)&&start.publication<=o.publication&&when(b.knownAt)>=when(b.to),'Statement identity/period/PIT'); // evaluation origin may follow statement close
  ck(when(b.from)===when(start.cutoff)&&when(b.to)<=when(o.cutoff)&&when(b.to)>when(b.from)&&((Array.isArray(b.events)&&b.events.length<=20000&&b.csv===undefined)||(b.events===undefined&&typeof b.csv==='string'&&b.mapping)),'Statement period / one source only');
  let open=await S.ledger({...a.ledger,events:a.ledger.events.filter(e=>when(e.at)<=when(b.from))},o),close=await S.ledger({...a.ledger,events:a.ledger.events.filter(e=>when(e.at)<=when(b.to))},o),rows=[];
  let index=(es)=>{let m=new Map;for(let e of es){let z=normalized(e);ck(!m.has(z.id),'Duplicate event id');m.set(z.id,z)}return m};
  let local=index(a.ledger.events.filter(e=>vis(e,o)&&when(e.at)>when(b.from)&&when(e.at)<=when(b.to))),external=index(b.events??mapCsv427(b.csv,b.mapping));
  for(let z of external.values())ck(when(z.at)>when(start.cutoff)&&when(z.at)<=when(b.to),'Broker event outside statement period');
  for(let id of new Set([...local.keys(),...external.keys()])){let l=local.get(id),r=external.get(id),diff=l&&r?Object.keys({...l,...r}).filter(k=>l[k]!==r[k]):[];rows.push({id,status:!l?'broker-only':!r?'ledger-only':diff.length?'mismatch':'match',fields:diff,local:l??null,broker:r??null})}
  let balances=[];for(let [label,actual,expected] of [['opening',open,b.opening],['closing',close,b.closing]]){ck(expected&&Array.isArray(expected.cash)&&Array.isArray(expected.positions)&&Array.isArray(expected.pending)&&Array.isArray(expected.entitlements),'Full balance snapshot required');for(let [kind,key,fields] of [['cash','currency',['settled','reserved']],['positions','isin',['quantity']],['pending','id',['amount','currency','side','isin','date']],['entitlements','id',['gross','currency','isin','date']]]){const idx=rs=>{let m=new Map;for(let r of rs){ck(typeof r[key]==='string'&&!m.has(r[key]),'Duplicate balance key');m.set(r[key],r)}return m};let l=idx(actual[kind]),r=idx(expected[kind]);for(let id of new Set([...l.keys(),...r.keys()])){let left=l.get(id),right=r.get(id),diff=left&&right?fields.filter(f=>['settled','reserved','quantity','amount','gross'].includes(f)?dec(left[f])!==dec(right[f]):left[f]!==right[f]):[];balances.push({label,kind,id,status:!left?'broker-only':!right?'ledger-only':diff.length?'mismatch':'match',fields:diff})}}}
  let result={kind:'reconcile427',account:a.id,origin:o,startOrigin:start,statementEvidence:b.evidenceId,statementHash:await Financial420.hash(b),csvHash:typeof b.csv==='string'?await Financial420.hash(b.csv):null,rows,balances,complete:rows.every(r=>r.status==='match')&&balances.every(r=>r.status==='match'),approved:false,scope:'Exact event IDs and reviewed full opening/closing state; no authenticity, no automatic postings; retrospective opening/closing as known at evaluation origin, not a historical decision snapshot'};return {...result,runHash:await Financial420.hash(result)}
 }
 async function coverage(x){
  ck(Array.isArray(x.market)&&x.market.length<=100&&Array.isArray(x.fxExpected)&&x.fxExpected.length<=10000&&Array.isArray(x.fxRows)&&x.fxRows.length<=100000,'Coverage bounds');
  let reports=[];for(let q of x.market)reports.push(await Financial424.quality({...q,origin:x.origin}));
  let keys=new Set,by=new Map;for(let r of x.fxRows){ck(cu(r.currency)&&cu(r.base)&&r.currency!==r.base&&sha(r.evidenceId)&&/^\d{4}-\d{2}-\d{2}$/.test(r.date)&&when(r.at)<=when(r.knownAt)&&dec(r.rate)>0n&&Number.isSafeInteger(r.publication)&&r.publication>=0,'FX coverage row');if(!vis(r,x.origin))continue;let k=[r.date,r.currency,r.base].join('|'),old=by.get(k);ck(!old||old.publication!==r.publication||old.rate===r.rate&&old.evidenceId===r.evidenceId,'FX coverage conflict');if(!old||old.publication<r.publication)by.set(k,r)}
  let fx=[];for(let r of x.fxExpected){ck(cu(r.currency)&&cu(r.base)&&r.currency!==r.base&&sha(r.evidenceId)&&Number.isSafeInteger(r.publication)&&r.publication<=x.origin.publication&&when(r.knownAt)<=when(x.origin.cutoff)&&/^\d{4}-\d{2}-\d{2}$/.test(r.date)&&when(r.date+'T00:00:00Z')<=when(x.origin.cutoff),'Explicit effective-date expectation');let k=[r.date,r.currency,r.base].join('|');ck(!keys.has(k),'Duplicate expected FX');keys.add(k);fx.push({...r,status:by.has(k)?'available':'missing'})}
  let result={kind:'coverage427',origin:x.origin,market:reports,fx,complete:!!(reports.length||fx.length)&&reports.every(r=>r.complete)&&fx.every(r=>r.status==='available'),scope:'Explicit reviewed expectation only; no weekend assumptions or claims beyond stated scope; no fabricated values'};return {...result,runHash:await Financial420.hash(result)}
 }
 return {accounting,reconcile,coverage}
})();
