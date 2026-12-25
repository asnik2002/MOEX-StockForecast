/* 424 — explicit-range source quality, PIT tax revisions; no network dependency. */
const Financial424=(()=>{
 const S=Financial422Sessions,ck=(v,m)=>{if(!v)throw Error(m)},sha=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v),code=v=>typeof v==='string'&&/^[A-Za-z0-9_.:-]{1,80}$/.test(v),day=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
 const when=s=>{ck(typeof s==='string'&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?(?:Z|[+-]\d{2}:\d{2})$/.test(s)&&day(s.slice(0,10))&&Number(s.slice(11,13))<24&&Number(s.slice(14,16))<60&&Number(s.slice(17,19))<60&&Number.isFinite(Date.parse(s)),'timestamp');return Date.parse(s)};
 const pub=p=>Number.isSafeInteger(p)&&p>=0,visible=(r,o)=>{ck(pub(r.publication),'publication');return r.publication<=o.publication&&when(r.knownAt)<=when(o.cutoff)},next=d=>new Date(Date.parse(d)+86400000).toISOString().slice(0,10);
 const canonical=x=>JSON.stringify(x,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
 const number=v=>{ck(typeof v==='string'&&/^(?:0|[1-9]\d{0,17})(?:\.\d{1,12})?$/.test(v),'decimal value');let [a,b='']=v.split('.');return BigInt(a)*1000000000000n+BigInt(b.padEnd(12,'0'))};
 function latest(rows,o,key,check,max=50000){ck(Array.isArray(rows)&&rows.length<=max&&pub(o.publication),'revision limit');let m=new Map;for(let r of rows){if(!visible(r,o))continue;check(r);let k=key(r),a=m.get(k);if(!a||a.publication<r.publication)m.set(k,r);else if(a.publication===r.publication)ck(canonical(a)===canonical(r),'conflicting revision '+k)}return m}
 async function quality(x){
  const o=x.origin;when(o.cutoff);ck(pub(o.publication)&&day(x.from)&&day(x.to)&&x.from<=x.to&&(Date.parse(x.to)-Date.parse(x.from))/86400000<=3660,'explicit date range');
  ck(Financial419.isin(x.isin)&&code(x.market)&&code(x.board)&&['UTC','Europe/Moscow'].includes(x.zone)&&/^[A-Z]{3}$/.test(x.currency)&&!['XXX','XTS','UNK','ZZZ'].includes(x.currency),'identity');
  ck(Array.isArray(x.sources)&&x.sources.length>=1&&x.sources.length<=10&&x.sources.every(code)&&new Set(x.sources).size===x.sources.length,'source list');
  const cal=S.calendar(x,o),cut=when(o.cutoff),rows=latest(x.rows,o,r=>r.source+'|'+r.date,r=>{
   ck(day(r.date)&&r.isin===x.isin&&r.market===x.market&&r.board===x.board&&r.currency===x.currency&&x.sources.includes(r.source)&&r.adjustment==='raw'&&sha(r.evidenceId)&&typeof r.final==='boolean','row scope/provenance');
   let [a,h,l,c,v]=['open','high','low','close','volume'].map(k=>number(r[k]));ck(a>0n&&c>0n&&l>0n&&h>=a&&h>=c&&l<=a&&l<=c&&v>=0n,'OHLCV geometry');
  });
  let record=[],counts={},eligible=0,verified=0,missingCalendar=0,notYetClosed=0,unexpected=0,disagreements=0;
  const add=(date,source,status,detail='')=>{record.push({date,source,status,detail});counts[status]=(counts[status]||0)+1};
  for(let d=x.from;d<=x.to;d=next(d)){
   let s=cal.get(d),present=x.sources.map(id=>rows.get(id+'|'+d));
   if(!s){missingCalendar++;add(d,'calendar','calendar-missing');for(let r of present)if(r){unexpected++;add(d,r.source,'unverified-session')}continue}
   if(s.status!=='trading'){add(d,'calendar',s.status);for(let r of present)if(r){unexpected++;add(d,r.source,'unexpected-candle',s.status)}continue}
   let close=when(s.intervals.at(-1).close);
   if(close>cut){notYetClosed++;add(d,'calendar','not-yet-closed');for(let r of present)if(r?.final){unexpected++;add(d,r.source,'premature-final')}continue}
   eligible++;let good=[];
   for(let i=0;i<x.sources.length;i++){let r=present[i],id=x.sources[i];if(!r)add(d,id,'missing');else if(!r.final)add(d,id,'non-final');else if(when(r.knownAt)<close)add(d,id,'premature-final');else {good.push(r);add(d,id,'available')}}
   let differ=false;for(let i=1;i<good.length;i++){let keys=['open','high','low','close','volume'].filter(k=>number(good[i][k])!==number(good[0][k]));if(keys.length){differ=true;add(d,good[i].source,'source-difference',good[0].source+': '+keys.join(', '))}}
   if(differ)disagreements++;if(good.length===x.sources.length&&!differ)verified++;
  }
  let result={kind:'source-quality',origin:o,identity:{isin:x.isin,market:x.market,board:x.board,currency:x.currency},from:x.from,to:x.to,sources:x.sources,counts,eligible,verified,missingCalendar,notYetClosed,unexpected,disagreements,complete:eligible>0&&eligible===verified&&!missingCalendar&&!unexpected&&!notYetClosed,record,scope:'Structural PIT comparison, not provider authentication; exact decimals, raw only. A single agreeing source is not independent verification.'};
  return {...result,runHash:await Financial420.hash(result)}
 }
 async function accrued(x){
  const o=x.origin;when(o.cutoff);const m=latest(x.expectedTaxes||[],o,r=>r.account+'|'+r.entitlementId,r=>{ck(code(r.account)&&code(r.entitlementId)&&sha(r.evidenceId)&&/^[A-Z]{3}$/.test(r.currency)&&number(r.amount)<=number(r.gross),'tax evidence/gross/currency')},20000);
  // Bind the tax estimate to the exact unpaid entitlement, not only its ID.
  const base=await Financial422.portfolio(x),accepted=[],rejected=[];
  for(let a of base.accounts)for(let e of a.ledger.entitlements){let t=m.get(a.id+'|'+e.id);if(t&&t.currency===e.currency&&number(t.gross)===number(e.gross))accepted.push(t);else if(t)rejected.push({account:a.id,entitlementId:e.id,reason:'tax terms no longer match entitlement'})}
  let result=await Financial423.accruedPortfolio({...x,expectedTaxes:accepted});delete result.runHash;result.rejectedTaxTerms=rejected;result.taxBasis='Latest visible evidence-bound estimate, not actual tax liability';return {...result,runHash:await Financial420.hash(result)}
 }
 // Quality gate for mathematical model: exact same original dataset and calendar.
 async function qualityModels(x){
  ck(Array.isArray(x.model.origins)&&x.model.origins.length>0&&x.model.origins.length<=100,'model origins');
  let model=x.model,q=x.quality;ck(model.mode==='raw'&&q.isin===model.isin&&q.market===model.market&&q.board===model.board&&q.zone===model.zone&&canonical(q.calendar)===canonical(model.calendar)&&q.sources.includes(x.modelSource),'matching raw model & calendar required');
  let checked=[];
  for(let o of model.origins){
   let to=S.marketDate(when(o.cutoff),q.zone);ck(to>=q.from&&to<=q.to,'origin outside coverage range');let r=await quality({...q,to,origin:o});ck(r.complete,'quality gate blocked at '+o.cutoff);
   let source=latest(q.rows,o,r=>r.source+'|'+r.date,()=>{}), actual=S.series(model,o).raw;ck(actual.length===r.eligible,'model range differs from reviewed window');
   for(let a of actual){let z=source.get(x.modelSource+'|'+a.date);ck(z&&a.date>=q.from&&a.date<=q.to&&a.currency===q.currency&&['open','high','low','close','volume'].every(k=>Number(z[k])===a[k])&&a.knownAt===z.knownAt&&a.publication===z.publication,'model row differs from source '+a.date)}
   checked.push({origin:o,qualityHash:r.runHash})
  }
  let result=await S.models(model.origins.map(o=>({x:model,o})),model.options||{});return {kind:'quality-models',quality:checked,model:result}
 }
 async function packetQuality(x,snapshot){
  let calendar=[],rows=[];ck(Array.isArray(snapshot.packets)&&snapshot.packets.length<=30,'source packets');
  for(let p of snapshot.packets){
   ck(sha(p.id)&&sha(p.reviewEvidenceId)&&sha(p.rawHash),'packet provenance');
   for(let r of p.rows){
    let common={publication:p.publication,knownAt:p.knownAt};
    if(p.provider==='reviewed-calendar'&&r.market===x.market&&r.board===x.board&&r.zone===x.zone)calendar.push({...r,...common});
    if(p.provider==='moex-history'&&r.isin===x.isin&&r.market===x.market&&r.board===x.board&&r.currency===x.currency)rows.push({...r,...common,source:'moex-history',final:true,evidenceId:p.reviewEvidenceId});
   }
  }
  return quality({...x,origin:snapshot.origin,calendar,rows,sources:['moex-history']});
 }
 async function ledgerPerformance(x){
  ck(Array.isArray(x.boundaries)&&x.boundaries.length>=2&&x.boundaries.length<=100,'2–100 valuation boundaries');
  let points=[],previous=null,seen=new Set,dec=Financial422.dec,str=Financial422.str;
  for(let b of x.boundaries){
   let o=b.origin,t=when(o.cutoff);ck(pub(o.publication)&&sha(b.evidenceId)&&(!previous||t>previous.time&&o.publication>=previous.origin.publication),'boundary order/evidence');
   let accountRows=[],flows=[],keys=[];
   for(let a of x.accounts){
    let e=a.ledger.events.filter(e=>visible(e,o)&&when(e.at)<=t),current=e.filter(e=>when(e.at)===t&&['DEPOSIT','WITHDRAW'].includes(e.type));
    for(let r of e){let k=a.id+'|'+r.id;keys.push(k);if(previous&&!seen.has(k)){ck(when(r.at)>previous.time,'late historical ledger event, cannot link performance');if(['DEPOSIT','WITHDRAW'].includes(r.type))ck(when(r.at)===t,'missing external-flow valuation boundary')}}
    if(current.length){ck(e.filter(e=>when(e.at)===t).every(e=>['DEPOSIT','WITHDRAW'].includes(e.type)),'simultaneous non-flow operation requires separate reviewed NAV');
     for(let r of current){ck(when(r.knownAt)===t,'flow must be known at exact boundary');flows.push({account:a.id,event:r})}}
    accountRows.push({...a,ledger:{...a.ledger,events:a.ledger.events.filter(r=>!current.includes(r))}});
   }
   let after=await accrued({...x,origin:o}),before=await accrued({...x,origin:o,accounts:accountRows});ck(after.complete&&before.complete,'incomplete boundary NAV');
   let f=[];for(let {account,event:r} of flows){let z=after.base.accounts.find(a=>a.id===account).flows.find(f=>f.id===r.id);ck(z&&z.baseAmount!==null,'missing historical FX at flow');f.push({id:await Financial420.hash([account,r.id]),at:r.at,amountBase:z.baseAmount,evidenceId:r.evidenceId})}
   ck(dec(before.navIncludingAccruals)+f.reduce((n,q)=>n+dec(q.amountBase,true),0n)===dec(after.navIncludingAccruals),'computed pre/post NAV differs from external flow');
   points.push({origin:o,evidenceId:b.evidenceId,beforeNav:before.navIncludingAccruals,afterNav:after.navIncludingAccruals,flows:f});seen=new Set(keys);previous={origin:o,time:t};
  }
  let out=await Financial423.boundaryPerformance({baseCurrency:x.baseCurrency,points});delete out.runHash;out.scope='Computed NAV before and after exact visible ledger flows using same PIT marks; no retrospective flow insertion, no simultaneous non-flow event; supplied data not authenticated';return {...out,runHash:await Financial420.hash(out)}
 }
 return {quality,accrued,qualityModels,packetQuality,ledgerPerformance};
})();
