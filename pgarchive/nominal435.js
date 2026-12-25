/* Pinned reviewed input only. No fetching or ledger writes. */
const BondPrice435=(()=>{
 const dec=x=>Financial422.dec(x),str=x=>Financial422.str(x),when=x=>Financial427Sessions.when(x),U=100000000n,MAX=1000000000000000000n*U;
 const fail=(ok,m)=>{if(!ok)throw Error(m)}, obj=x=>x&&typeof x==='object'&&!Array.isArray(x);
 const shape=(x,ks,m)=>fail(obj(x)&&Object.keys(x).length===ks.length&&ks.every(k=>Object.hasOwn(x,k)),m);
 const cur=x=>typeof x==='string'&&/^[A-Z]{3}$/.test(x)&&!['XXX','XTS','UNK','ZZZ'].includes(x);
 const pub=x=>Number.isSafeInteger(x)&&x>=0;
 const day=x=>typeof x==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&Number.isFinite(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
 const decimal=x=>{fail(typeof x==='string'&&/^(?:0|[1-9]\d{0,17})(?:\.\d{1,8})?$/.test(x),'decimal field invalid');return dec(x)};
 function prepare(x){
  shape(x,['instrument','tradeDate','zone','side','quotePercent','quantity','accruedInterest','fee','terms','origin'],'exact clean-percent quote fields required');
  const i=x.instrument,o=x.origin,d=x.tradeDate,z=x.zone,side=x.side;
  shape(i,['isin','currency'],'invalid instrument fields');fail(Financial419.isin(i.isin)&&cur(i.currency),'invalid instrument');
  shape(o,['cutoff','publication'],'invalid origin fields');const cut=when(o.cutoff);fail(pub(o.publication),'invalid origin publication');
  fail(day(d)&&['UTC','Europe/Moscow'].includes(z)&&d<=new Date(cut+(z==='Europe/Moscow'?10800000:0)).toISOString().slice(0,10),'trade date is after knowledge cutoff or unsupported zone');
  fail(['BUY','SELL'].includes(side),'invalid side');
  const [pct,q,aci,fee]=['quotePercent','quantity','accruedInterest','fee'].map(k=>decimal(x[k]));
  fail(pct>0n&&q>0n,'quote percentage and quantity must be positive');
  fail(Array.isArray(x.terms)&&x.terms.length>=1&&x.terms.length<=200,'1–200 nominal revisions required');
  let by=new Map;
  for(const t of x.terms){
   shape(t,['isin','currency','effectiveDate','nominal','evidenceId','knownAt','publication'],'exact revision fields required');
   fail(t.isin===i.isin&&t.currency===i.currency,'nominal instrument/currency mismatch');
   fail(day(t.effectiveDate)&&typeof t.evidenceId==='string'&&/^[a-f0-9]{64}$/.test(t.evidenceId),'invalid nominal date or evidence');
   const known=when(t.knownAt),n=t.publication,nv=decimal(t.nominal);
   fail(pub(n)&&nv>0n,'invalid revision publication or nominal');
   if(t.effectiveDate>d||known>cut||n>o.publication)continue;
   const v={schema:'moex435.reviewed-nominal-v1',isin:t.isin,currency:t.currency,effectiveDate:t.effectiveDate,nominal:str(nv),evidenceId:t.evidenceId,knownAt:new Date(known).toISOString(),publication:n};
   const k=t.effectiveDate+'|'+n,other=by.get(k);
   fail(!other||JSON.stringify(other)===JSON.stringify(v),'conflicting nominal revisions at same publication');
   by.set(k,v);
  }
  fail(by.size,'no known nominal applicable on trade date');
  const sel=[...by.values()].sort((a,b)=>b.effectiveDate.localeCompare(a.effectiveDate)||b.publication-a.publication)[0];
  const den=100n*U,price=(decimal(sel.nominal)*pct+den/2n)/den,clean=(q*price+U/2n)/U,dirty=clean+aci,settlement=side==='BUY'?dirty+fee:dirty-fee;
  fail(price>0n&&clean>0n&&settlement>=0n,'rounded price/gross is zero or sale commission exceeds gross');
  fail([price,clean,dirty,settlement].every(v=>v<MAX),'result exceeds ledger decimal range');
  return {kind:'bondNominal435',scope:'read-only; no financial posting or independently authenticated provider data',
   binding:'supplied-document-reference',instrument:i,tradeDate:d,zone:z,side,quotePercent:str(pct),nominal:sel.nominal,selectedTerms:sel,
   unitPrice:str(price),quantity:str(q),cleanGross:str(clean),accruedInterest:str(aci),fee:str(fee),dirtyGross:str(dirty),settlementAmount:str(settlement),
   tradeFields:{type:'BOND_'+side,...i,price:str(price),quantity:str(q),accruedInterest:str(aci),fee:str(fee)},posted:false};
 }
 return {prepare};
})();
