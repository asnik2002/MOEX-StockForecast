/* Explicit linear coupon schedule only. Calculations do not fetch data or post a trade. */
const CouponAccrual436=(()=>{
 const U=100000000n,MAX=1000000000000000000n*U,DAY=86400000,M='LINEAR_ACTUAL_DAYS';
 const check=(ok,m)=>{if(!ok)throw Error(m)},obj=x=>x&&typeof x==='object'&&!Array.isArray(x);
 const shape=(x,ks,m)=>check(obj(x)&&Object.keys(x).length===ks.length&&ks.every(k=>Object.hasOwn(x,k)),m);
 const pub=x=>Number.isSafeInteger(x)&&x>=0;
 const cur=x=>typeof x==='string'&&/^[A-Z]{3}$/.test(x)&&!['XXX','XTS','UNK','ZZZ'].includes(x);
 const day=x=>typeof x==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&Number.isFinite(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
 const span=(s,e)=>(Date.parse(e)-Date.parse(s))/DAY;
 const when=x=>Financial427Sessions.when(x),fmt=x=>Financial422.str(x);
 function dec(x){check(typeof x==='string'&&/^(?:0|[1-9]\d{0,17})(?:\.\d{1,8})?$/.test(x),'decimal field invalid');return Financial422.dec(x)}
 function prepare(x){
  shape(x,['instrument','valuationDate','zone','method','quantity','brokerAccruedInterest','periods','origin'],'exact coupon-accrual preview fields required');
  const i=x.instrument,o=x.origin,d=x.valuationDate,z=x.zone;
  shape(i,['isin','currency'],'invalid instrument fields');check(Financial419.isin(i.isin)&&cur(i.currency),'invalid instrument');
  shape(o,['cutoff','publication'],'invalid origin fields');const cut=when(o.cutoff);check(pub(o.publication),'invalid origin publication');
  check(day(d)&&['UTC','Europe/Moscow'].includes(z)&&d<=new Date(cut+(z==='Europe/Moscow'?10800000:0)).toISOString().slice(0,10),'valuation date is after knowledge cutoff or unsupported zone');
  const q=dec(x.quantity);check(q>0n,'positive quantity required');
  check(x.method===M,'unsupported coupon accrual method');
  const broker=x.brokerAccruedInterest===null?null:dec(x.brokerAccruedInterest);
  check(Array.isArray(x.periods)&&x.periods.length>=1&&x.periods.length<=200,'1–200 coupon revisions required');
  const ids=new Map,versions=new Map;
  for(const t of x.periods){
   shape(t,['isin','currency','periodId','accrualStart','accrualEnd','paymentDate','couponPerBond','method','evidenceId','knownAt','publication'],'exact coupon revision fields required');
   check(t.isin===i.isin&&t.currency===i.currency,'coupon instrument/currency mismatch');
   check(typeof t.periodId==='string'&&/^[A-Za-z0-9_.:-]{1,80}$/.test(t.periodId)&&typeof t.evidenceId==='string'&&/^[a-f0-9]{64}$/.test(t.evidenceId),'invalid coupon period identity');
   const [a,b,p]=[t.accrualStart,t.accrualEnd,t.paymentDate];check([a,b,p].every(day)&&span(a,b)>=1&&span(a,b)<=3660&&b<=p,'invalid coupon period or payment date');
   check(t.method===M,'unsupported coupon accrual method');
   const coupon=dec(t.couponPerBond),known=when(t.knownAt),n=t.publication;check(pub(n),'invalid revision publication');
   if(known>cut||n>o.publication)continue;
   const v={schema:'moex436.reviewed-coupon-period-v1',isin:t.isin,currency:t.currency,periodId:t.periodId,method:M,accrualStart:a,accrualEnd:b,paymentDate:p,couponPerBond:fmt(coupon),evidenceId:t.evidenceId,knownAt:new Date(known).toISOString(),publication:n};
   const key=v.periodId+'|'+n,other=versions.get(key);check(!other||JSON.stringify(other)===JSON.stringify(v),'conflicting coupon revisions at same publication');versions.set(key,v);
   if(!ids.has(v.periodId)||ids.get(v.periodId).publication<n)ids.set(v.periodId,v);
  }
  const rows=[...ids.values()].sort((a,b)=>a.accrualStart.localeCompare(b.accrualStart)||a.periodId.localeCompare(b.periodId));
  check(rows.every((x,j)=>j===0||rows[j-1].accrualEnd<=x.accrualStart),'overlapping visible coupon periods');
  const v=rows.find(t=>t.accrualStart<=d&&d<t.accrualEnd);check(v,'no known coupon period covers valuation date');
  const days=span(v.accrualStart,v.accrualEnd),elapsed=span(v.accrualStart,d),den=BigInt(days);
  const per=(dec(v.couponPerBond)*BigInt(elapsed)+den/2n)/den,total=(per*q+U/2n)/U;
  check(total<MAX,'result exceeds ledger decimal range');
  return {kind:'couponAccrual436',instrument:i,valuationDate:d,zone:z,method:M,binding:'supplied-document-reference',period:v,
   elapsedDays:elapsed,periodDays:days,quantity:fmt(q),accruedPerBond:fmt(per),accruedInterest:fmt(total),
   brokerComparison:broker===null?null:{reported:fmt(broker),difference:fmt(total-broker),matches:total===broker},
   tradeInput:{accruedInterest:fmt(total)},posted:false};
 }
 return {prepare};
})();
