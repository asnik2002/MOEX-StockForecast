/* Broker-shaped input only. Offline it is not authenticated; this code cannot commit. */
const BrokerBondDraft438=(()=>{
 const fail=(x,m)=>{if(!x)throw Error(m)},obj=x=>x&&typeof x==='object'&&!Array.isArray(x);
 const shape=(x,k,m)=>fail(obj(x)&&Object.keys(x).length===k.length&&k.every(a=>Object.hasOwn(x,a)),m);
 const sha=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x),id=x=>typeof x==='string'&&/^[A-Za-z0-9_.:-]{1,80}$/.test(x);
 const seq=x=>Number.isInteger(x)&&x>=0&&x<=2147483647;
 const when=x=>Financial427Sessions.when(x),stamp=x=>new Date(x).toISOString().replace(/Z$/,'+00:00');
 function fmt(x){fail(typeof x==='string'&&/^(?:0|[1-9]\d{0,17})(?:\.\d{1,8})?$/.test(x),'decimal field invalid');return Financial422.str(Financial422.dec(x))}
 function prepare(x){
  shape(x,['preview','account','expectedHead','brokerDocument'],'exact broker bond draft fields required');
  fail(id(x.account)&&(x.expectedHead===null||sha(x.expectedHead)),'invalid ledger account or head');
  const d=x.brokerDocument;shape(d,['evidenceId','trade','settlement'],'exact broker document fields required');fail(sha(d.evidenceId),'invalid broker evidence id');
  const t={...d.trade},s={...d.settlement};
  shape(t,['id','at','sequence','currency','type','isin','quantity','price','accruedInterest','fee','sessionDate','settlementDate'],'exact broker trade fields required');
  shape(s,['id','at','sequence','currency','type','tradeId','amount'],'exact broker settlement fields required');
  fail(['BOND_BUY','BOND_SELL'].includes(t.type)&&s.type==='SETTLE','bond execution and settlement required');
  fail(id(t.id)&&id(s.id)&&seq(t.sequence)&&seq(s.sequence)&&s.tradeId===t.id&&s.id!==t.id&&s.currency===t.currency,'settlement identity or currency mismatch');
  const at=when(t.at),paid=when(s.at);fail(at<paid||at===paid&&t.sequence<s.sequence,'settlement must follow execution');
  const q=BondTradePreview437.prepare(x.preview);
  fail(q.status==='agrees-with-reported-accrued'&&q.draftTradeFields!==null,'broker accrued interest must be supplied and agree with calculation');
  fail(paid<=when(x.preview.origin.cutoff),'broker settlement is after knowledge cutoff');
  const civil=new Date(paid+(x.preview.zone==='Europe/Moscow'?10800000:0)).toISOString().slice(0,10);
  fail(t.sessionDate===q.tradeDate&&t.settlementDate===q.accrualDate&&t.settlementDate===civil,'broker trade or settlement date differs from preview');
  for(const k of ['quantity','price','accruedInterest','fee'])t[k]=fmt(t[k]);
  s.amount=fmt(s.amount);t.at=stamp(at);s.at=stamp(paid);
  fail(Object.entries(q.draftTradeFields).every(([k,v])=>t[k]===v),'broker trade economics differ from preview');
  fail(s.amount===q.pricing.settlementAmount,'broker settlement amount differs from preview');
  const eid=d.evidenceId,batch={account:x.account,expectedHead:x.expectedHead,events:[{...t,evidenceId:eid},{...s,evidenceId:eid}]};
  return {kind:'brokerBondDraft438',status:'draft-matches-input',binding:'structural-input-only',posted:false,brokerEvidenceId:eid,
   unitPrice:t.price,accruedInterest:t.accruedInterest,fee:t.fee,settlementAmount:s.amount,currency:t.currency,batch};
 }
 return {prepare};
})();
