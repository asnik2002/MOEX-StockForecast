/* A preview with common dates, identity and origin. It cannot post a trade. */
const BondTradePreview437=(()=>{
 const keys=['instrument','tradeDate','accrualDate','zone','side','quotePercent','quantity','fee','method','brokerAccruedInterest','terms','periods','origin'];
 const day=x=>typeof x==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&Number.isFinite(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
 const check=(b,m)=>{if(!b)throw Error(m)};
 function prepare(x){
  check(x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k)),'exact unified bond preview fields required');
  check(day(x.tradeDate)&&day(x.accrualDate)&&x.tradeDate<=x.accrualDate,'accrual date precedes trade date or invalid date');
  const common={instrument:x.instrument,zone:x.zone,quantity:x.quantity,origin:x.origin};
  const a=CouponAccrual436.prepare({...common,valuationDate:x.accrualDate,method:x.method,brokerAccruedInterest:x.brokerAccruedInterest,periods:x.periods});
  const p=BondPrice435.prepare({...common,tradeDate:x.tradeDate,side:x.side,fee:x.fee,quotePercent:x.quotePercent,terms:x.terms,accruedInterest:a.accruedInterest});
  check(p.instrument.isin===a.instrument.isin&&p.instrument.currency===a.instrument.currency&&p.quantity===a.quantity&&p.accruedInterest===a.accruedInterest&&p.binding===a.binding,'inconsistent preview components');
  const {tradeInput,...accrual}=a,{tradeFields,...pricing}=p,b=a.brokerComparison;
  const status=b===null?'no-broker-comparison':b.matches?'agrees-with-reported-accrued':'review-broker-difference';
  return {kind:'bondTradePreview437',instrument:x.instrument,originRef:{origin:x.origin},tradeDate:x.tradeDate,accrualDate:x.accrualDate,
   side:x.side,binding:p.binding,status,posted:false,pricing,accrual,draftTradeFields:status==='review-broker-difference'?null:tradeFields};
 }
 return {prepare};
})();
