/* 421 — strict calendar-aware model origins and exact execution ledger. */
const Financial421=(()=>{
 const check=(ok,m)=>{if(!ok)throw Error(m)},finite=Number.isFinite,day=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&finite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
 const when=s=>{check(typeof s==='string'&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?(?:Z|[+-]\d{2}:\d{2})$/.test(s)&&day(s.slice(0,10))&&Number(s.slice(11,13))<24&&Number(s.slice(14,16))<60&&Number(s.slice(17,19))<60&&finite(Date.parse(s)),'Invalid timestamp (explicit offset required)');return Date.parse(s)};
 const pub=p=>Number.isSafeInteger(p)&&p>=0,sha=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s),code=s=>typeof s==='string'&&/^[A-Za-z0-9_.:-]{1,80}$/.test(s),currency=s=>typeof s==='string'&&/^[A-Z]{3}$/.test(s)&&!['XXX','XTS','UNK','ZZZ'].includes(s);
 const stable=x=>JSON.stringify(x,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
 const plusDay=d=>new Date(Date.parse(d)+86400000).toISOString().slice(0,10);
 function marketDate(t,zone){check(zone==='Europe/Moscow'||zone==='UTC','Only explicit Europe/Moscow or UTC calendar');const parts=new Intl.DateTimeFormat('en-CA',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(t);return ['year','month','day'].map(k=>parts.find(q=>q.type===k).value).join('-')}
 function latest(items,o,key,validate,max=30000){
  check(Array.isArray(items)&&items.length<=max&&pub(o.publication),'Invalid revision array/marker');const cut=when(o.cutoff),m=new Map;
  for(const r of items){check(r&&pub(r.publication),'Missing revision publication');if(r.publication>o.publication||when(r.knownAt)>cut)continue;validate(r);const k=key(r),old=m.get(k);if(!old||old.publication<r.publication)m.set(k,r);else if(old.publication===r.publication)check(stable(old)===stable(r),'Conflicting same-publication revision: '+k)}
  return m
 }
 function validateSession(r,market,board,zone){
  check(day(r.date)&&r.market===market&&r.board===board&&r.zone===zone&&['trading','closed','halted'].includes(r.status)&&sha(r.evidenceId)&&code(r.source),'Invalid session identity/source');
  check(Array.isArray(r.intervals)&&r.intervals.length<=24,'Invalid session intervals');
  if(r.status!=='trading'){check(!r.intervals.length&&!r.settlementDate,'Closed session has trade intervals');return}
  check(r.intervals.length>0&&day(r.settlementDate)&&r.settlementDate>=r.date,'Settlement date required');
  let prev=-Infinity;
  for(const i of r.intervals){let a=when(i.open),b=when(i.close);check(a<b&&a>=prev&&b-a<=86400000&&marketDate(a,zone)>=new Date(Date.parse(r.date)-86400000).toISOString().slice(0,10)&&marketDate(b-1,zone)<=plusDay(r.date),'Invalid/overlapping session intervals');prev=b}
 }
 function calendar(x,o){
  check(code(x.market)&&code(x.board)&&['UTC','Europe/Moscow'].includes(x.zone),'Explicit calendar identity required');
  const m=latest(x.calendar,o,r=>r.date,r=>validateSession(r,x.market,x.board,x.zone));
  const intervals=[...m.values()].flatMap(r=>r.intervals.map(i=>[when(i.open),when(i.close),r.date])).sort((a,b)=>a[0]-b[0]);
  for(let i=1;i<intervals.length;i++)check(intervals[i][0]>=intervals[i-1][1],'Overlapping session dates');
  return m
 }
 function closeTime(r){return when(r.intervals.at(-1).close)}
 function contains(r,t){return r?.status==='trading'&&r.intervals.some(i=>when(i.open)<=t&&t<when(i.close))}
 function economicOrder(events,reviews,o){
  if(events.length<=1)return events;
  const keys=new Map(events.map(a=>[a.key,a.publication]));let exact=reviews.filter(r=>r.publication<=o.publication&&when(r.knownAt)<=when(o.cutoff)&&r.date===events[0].action.effectiveDate&&Array.isArray(r.members)&&r.members.length===events.length&&new Set(r.members.map(m=>m.key)).size===events.length&&r.members.every(m=>keys.get(m.key)===m.publication));
  check(exact.length>=1&&exact.sort((a,b)=>b.publication-a.publication)[0].status==='confirmed'&&exact[0].distinct===true&&sha(exact[0].evidenceId)&&!(exact[1]&&exact[1].publication===exact[0].publication),'Same-day events need exact reviewed sequence');return exact[0].members.map(m=>events.find(a=>a.key===m.key))
 }
 function series(x,o){
  check(Financial419.isin(x.isin)&&['raw','split','total-return'].includes(x.mode),'Invalid ISIN/mode');const cal=calendar(x,o),cut=when(o.cutoff),dateNow=marketDate(cut,x.zone);
  const rawmap=latest(x.rows,o,r=>r.date,r=>{check(day(r.date)&&r.isin===x.isin&&r.seriesKey===x.seriesKey&&r.adjustment==='raw'&&!r.migration&&r.unit==='price'&&currency(r.currency),'Invalid raw identity');check(r.final===true&&['open','high','low','close'].every(k=>finite(r[k])&&r[k]>0)&&r.low<=Math.min(r.open,r.close)&&r.high>=Math.max(r.open,r.close)&&(r.volume==null||finite(r.volume)&&r.volume>=0),'Final raw OHLCV required')},20000);
  const raw=[...rawmap.values()].filter(r=>r.date<=dateNow&&(!r.retrievedAt||when(r.retrievedAt)<=cut)).sort((a,b)=>a.date.localeCompare(b.date));
  check(raw.length&&raw.every(r=>r.currency===raw[0].currency),'Missing raw or mixed currency');let rows=[];
  for(const r of raw){const s=cal.get(r.date);check(s&&s.status==='trading','Raw candle outside trading calendar: '+r.date);if(closeTime(s)<=cut){check(when(r.knownAt)>=closeTime(s)&&(!r.retrievedAt||when(r.retrievedAt)>=closeTime(s)),'Final candle observed before session close');rows.push(r)}}
  check(rows.length>=5,'Five closed observations required');const first=rows[0].date,last=rows.at(-1).date,byDate=new Map(rows.map(r=>[r.date,r]));
  let count=0;for(let d=first;d<=dateNow;d=plusDay(d)){check(++count<=20000,'Calendar range too large');const s=cal.get(d);check(s,'Missing calendar date '+d);if(s.status==='trading'&&closeTime(s)<=cut)check(byDate.has(d),'Missing closed trading candle '+d)}
  const act=latest(x.actions||[],o,a=>a.key,a=>check(code(a.key)&&a.action&&a.action.isin===x.isin&&day(a.action.effectiveDate)&&['announced','confirmed','cancelled'].includes(a.action.status),'Invalid action revision'),5000);
  const reviews=x.orderReviews||[];check(Array.isArray(reviews)&&reviews.length<=5000,'Review size');
  const groups=new Map;for(const a of act.values()){let z=a.action,d=z.effectiveDate;if(z.status!=='confirmed'||d<=first||d>last||(z.announcementDate||'')>dateNow)continue;if(!groups.has(d))groups.set(d,[]);groups.get(d).push(a)}
  const factors=[];
  if(x.mode!=='raw')for(const [d,events] of [...groups].sort((a,b)=>a[0].localeCompare(b[0]))){
   check(cal.get(d)?.status==='trading'&&byDate.has(d),'Action requires explicit effective trading candle');let theoretical=rows.filter(r=>r.date<d).at(-1).close,p=1,v=1;
   for(const a of economicOrder(events,reviews,o)){const z=a.action,dec=s=>{check(typeof s==='string'&&/^(?:0|[1-9]\d{0,17})(?:\.\d{1,12})?$/.test(s)&&Number(s)>0,'Positive decimal required');return Number(s)};
    if(['split','reverse_split'].includes(z.actionType)){let f=dec(z.ratioFrom)/dec(z.ratioTo);check(z.actionType==='split'?f<1:f>1,'Split direction');p*=f;v/=f;theoretical*=f}
    else if(z.actionType==='dividend'){if(x.mode==='split')continue;let cash=dec(z.amount);check(z.currency===rows[0].currency&&cash<theoretical,'Invalid dividend terms');p*=(theoretical-cash)/theoretical;theoretical-=cash}
    else throw Error('Complex action requires a documented ledger transformation; adjusted continuity unsupported: '+z.actionType);
    check(finite(p)&&p>0&&finite(v)&&v>0,'Factor overflow')
   }
   factors.push({date:d,priceFactor:p,volumeFactor:v,actions:economicOrder(events,reviews,o).map(a=>({key:a.key,publication:a.publication}))})
  }
  const adjusted=rows.map(r=>{let p=1,v=1;for(const a of factors)if(r.date<a.date){p*=a.priceFactor;v*=a.volumeFactor}let out={date:r.date,open:r.open*p,high:r.high*p,low:r.low*p,close:r.close*p,volume:r.volume==null?null:r.volume*v};check(Object.values(out).slice(1).every(z=>z==null||finite(z))&&out.close>0,'Adjusted overflow');return out});
  return {raw:rows,adjusted,cal,manifest:{algorithm:'421-session-pit-v1',cutoff:o.cutoff,publication:o.publication,isin:x.isin,seriesKey:x.seriesKey,mode:x.mode,currency:rows[0].currency,market:x.market,board:x.board,zone:x.zone,calendar:[...cal.values()].sort((a,b)=>a.date.localeCompare(b.date)),actions:[...act.values()],orderReviews:reviews.filter(r=>r.publication<=o.publication&&when(r.knownAt)<=cut),factors,trust:x.trust||'user supplied; source and timestamps not authenticated'}}
 }
 function target(v,h){let n=0,d=v.adjusted.at(-1).date;for(let i=0;i<366;i++){d=plusDay(d);const s=v.cal.get(d);if(!s)return null;if(s.status==='trading'&&++n===h)return d}return null}
 async function models(pack,opts={}){
  const h=opts.horizon??1,advanced=opts.advanced===true,registry=opts.registry!==false;check(Number.isInteger(h)&&h>=1&&h<=60&&Array.isArray(pack)&&pack.length>=1&&pack.length<=(advanced?15:100),'Invalid model options');
  let folds=[],prev=-Infinity,marker=-1,identity=null,anchorPrev='';
  for(const {x,o} of pack){let t=when(o.cutoff);check(t>prev&&o.publication>=marker,'Origins not increasing');prev=t;marker=o.publication;
   let v=series(x,o),rows=v.adjusted,anchor=rows.at(-1).date,id=stable([x.isin,x.seriesKey,x.mode,x.market,x.board,x.zone,v.manifest.currency]);check(!identity||identity===id,'Mixed identity');identity=id;check(anchor>=anchorPrev,'Anchor regressed');anchorPrev=anchor;
   for(const f of folds)if(!f.label&&f.targetDate){let a=rows.find(r=>r.date===f.anchor),b=rows.find(r=>r.date===f.targetDate);if(a&&b&&v.cal.get(f.targetDate)?.status==='trading')f.label={actualReturn:b.close/a.close-1,target:f.targetDate,availableAt:o.cutoff,publication:o.publication}}
   const cand=Financial420.candidates(rows,h),winner=Financial420.choose(folds),c=winner?cand.find(q=>q.id===winner.id):null;
   folds.push({anchor,targetDate:target(v,h),provenance:{inputHash:await Financial420.hash({raw:v.raw,adjusted:v.adjusted,manifest:v.manifest}),cutoff:o.cutoff,publication:o.publication,mode:x.mode,isin:x.isin,seriesKey:x.seriesKey,trust:v.manifest.trust,calendarRevisions:v.manifest.calendar.map(s=>({date:s.date,publication:s.publication,evidenceId:s.evidenceId})),factors:v.manifest.factors},models:Financial420.points(rows,h,advanced,registry),risk:Financial420.risk(rows),candidates:cand,optimizer:winner&&finite(c?.return)?{...winner,return:c.return}:null,label:null});
  }
  let metrics={};for(const id of [...new Set([...folds.flatMap(f=>Object.keys(f.models)),'optimizer'])]){let a=folds.flatMap(f=>{let r=id==='optimizer'?f.optimizer?.return:f.models[id]?.return;return f.label&&finite(r)?[Math.abs(r-f.label.actualReturn)]:[]});metrics[id]={n:a.length,mae:a.length?a.reduce((s,v)=>s+v,0)/a.length:null}}
  const result={algorithm:'421-calendar-models-v1',horizon:h,folds,metrics,notes:['Target fixed to session date known at origin; cancelled or missing target remains unscored.','No automatic inference of official calendar or corporate-action completeness.']};return {...result,runHash:await Financial420.hash(result)}
 }
 // Fixed point quantities and monetary values: 8 decimal places, round half-up on multiplication/division; exact quantity conversions.
 const S=100000000n;
 const dec=(x,zero=true)=>{check(typeof x==='string'&&/^(?:0|[1-9]\d{0,17})(?:\.\d{1,8})?$/.test(x),'Decimal string (max 8 places) required');let [a,b='']=x.split('.'),n=BigInt(a)*S+BigInt(b.padEnd(8,'0'));check(zero||n>0n,'Positive decimal required');return n};
 const str=n=>{let sign=n<0n?'-':'';n=n<0n?-n:n;return sign+(n/S).toString()+'.'+(n%S).toString().padStart(8,'0')};
 const round=(n,d)=>{check(d>0n&&n>=0n,'Invalid rounding');return (n+d/2n)/d};
 const mul=(a,b)=>round(a*b,S),exact=(a,b,c)=>{check(c>0n&&a*b%c===0n,'Fractional conversion exceeds precision');return a*b/c};
 async function ledger(x,o){
  check(Array.isArray(x.events)&&x.events.length<=20000&&Array.isArray(x.instruments)&&x.instruments.length<=1000,'Ledger bounds');
  const cut=when(o.cutoff),cal=calendar(x,o),instruments=new Map,accounts=new Map,lots=new Map,pending=new Map,ent=new Map,ids=new Set,actionIds=new Set,journal=[],realized=new Map;
  for(const i of x.instruments){check(Financial419.isin(i.isin)&&currency(i.currency)&&i.market===x.market&&i.board===x.board&&!instruments.has(i.isin),'Instrument identity');instruments.set(i.isin,{...i,lot:dec(i.lotSize,false)})}
  const account=c=>{check(currency(c),'Invalid currency');if(!accounts.has(c))accounts.set(c,{cash:0n,reserved:0n});return accounts.get(c)};
  const move=(c,n)=>{const a=account(c);a.cash+=n;check(a.cash>=a.reserved&&a.reserved>=0n,'Insufficient settled cash '+c)};
  const pos=i=>{check(instruments.has(i),'Unknown instrument');if(!lots.has(i))lots.set(i,[]);return lots.get(i)};
  const qty=i=>pos(i).reduce((s,l)=>s+l.q,0n),basis=i=>pos(i).reduce((s,l)=>s+l.cost,0n);
  const add=(i,q,cost,id)=>{check(q>0n&&cost>=0n,'Invalid lot');pos(i).push({q,cost,id})};
  const consume=(i,q)=>{check(q>0n&&qty(i)>=q,'Insufficient inventory / short unsupported');let cost=0n,a=pos(i);while(q>0n){let l=a[0],n=q<l.q?q:l.q,c=n===l.q?l.cost:round(l.cost*n,l.q);l.q-=n;l.cost-=c;q-=n;cost+=c;if(l.q===0n)a.shift()}return cost};
  const pnl=(c,n)=>realized.set(c,(realized.get(c)||0n)+n);
  let last=-Infinity,seq=-1;
  for(const e of x.events){
   check(e&&code(e.id)&&!ids.has(e.id)&&pub(e.publication),'Duplicate/invalid event');ids.add(e.id);
   const t=when(e.at),known=when(e.knownAt);check(known>=t,'Event knowledge precedes execution');if(e.publication>o.publication||known>cut||t>cut)continue;
   check(Number.isSafeInteger(e.sequence)&&e.sequence>=0&&(t>last||t===last&&e.sequence>seq),'Events must be explicitly ordered');last=t;seq=e.sequence;
   check(sha(e.evidenceId),'Evidence required');const type=e.type,c=e.currency,i=e.isin,inst=instruments.get(i),a=account(c);
   if(['DEPOSIT','WITHDRAW','FEE','TAX'].includes(type)){let n=dec(e.amount,false);move(c,type==='DEPOSIT'?n:-n);if(type==='FEE'||type==='TAX')pnl(c,-n)}
   else if(type==='FX'){check(c!==e.toCurrency,'FX currencies must differ');move(c,-dec(e.amount,false));move(e.toCurrency,dec(e.toAmount,false))}
   else if(type==='BUY'||type==='SELL'){
    check(inst&&inst.currency===c,'Trade instrument/currency mismatch');const s=cal.get(e.sessionDate);check(contains(s,t)&&e.settlementDate===s.settlementDate,'Execution outside open session or settlement mismatch');let q=dec(e.quantity,false),price=dec(e.price,false),fee=dec(e.fee),gross=mul(q,price);check(q%inst.lot===0n&&gross>0n,'Lot-size or gross invalid');
    if(type==='BUY'){let net=gross+fee;check(a.cash-a.reserved>=net,'Insufficient available cash');a.reserved+=net;add(i,q,net,e.id);pending.set(e.id,{currency:c,isin:i,date:s.settlementDate,amount:net,side:'BUY'})}
    else{check(gross>=fee,'Negative sell proceeds');let cost=consume(i,q),net=gross-fee;pnl(c,net-cost);pending.set(e.id,{currency:c,isin:i,date:s.settlementDate,amount:net,side:'SELL'})}
   }else if(type==='SETTLE'){
    let p=pending.get(e.tradeId);check(p&&p.currency===c&&marketDate(t,x.zone)===p.date&&dec(e.amount)===p.amount,'Settlement must match pending execution amount/date');if(p.side==='BUY'){a.reserved-=p.amount;move(c,-p.amount)}else move(c,p.amount);pending.delete(e.tradeId)
   }else if(type==='DIVIDEND_ENTITLEMENT'){
    check(inst&&inst.currency===c&&day(e.paymentDate)&&e.paymentDate>=marketDate(t,x.zone)&&!ent.has(e.id),'Dividend terms invalid');let q=dec(e.entitledQuantity,false),gross=mul(q,dec(e.perShare,false));ent.set(e.id,{currency:c,date:e.paymentDate,gross,isin:i})
   }else if(type==='DIVIDEND_PAY'){
    let p=ent.get(e.entitlementId);check(p&&p.currency===c&&marketDate(t,x.zone)>=p.date,'Dividend payment mismatch');let gross=dec(e.gross),tax=dec(e.tax);check(gross===p.gross&&tax<=gross,'Dividend amount/tax mismatch');move(c,gross-tax);pnl(c,gross-tax);ent.delete(e.entitlementId)
   }else if(['SPLIT','REVERSE_SPLIT','MERGER','SPIN_OFF','RIGHTS_GRANT','RIGHTS_EXERCISE'].includes(type)){
    check(inst&&inst.currency===c&&code(e.actionId),'Reviewed corporate action required');check(![...pending.values()].some(p=>p.isin===i||p.isin===e.successorISIN),'Unsettled trades require explicit corporate-action settlement review');if(type!=='RIGHTS_EXERCISE'){check(!actionIds.has(e.actionId),'Corporate action already applied');actionIds.add(e.actionId)}let n=dec(e.ratioTo,false),d=dec(e.ratioFrom,false);
    if(type==='SPLIT'||type==='REVERSE_SPLIT'){check(type==='SPLIT'?n>d:n<d,'Split direction');for(const l of pos(i))l.q=exact(l.q,n,d)}
    else{
     const j=e.successorISIN,other=instruments.get(j);check(other&&j!==i&&other.currency===c,'Successor identity/currency required');
     if(type==='MERGER'){let q=qty(i);check(q>0n,'No source position');let k=consume(i,q);add(j,exact(q,n,d),k,e.id)}
     else if(type==='RIGHTS_EXERCISE'){let q=dec(e.quantity,false),k=consume(i,q),newq=exact(q,n,d),subscription=mul(newq,dec(e.subscriptionPrice,false));move(c,-subscription);add(j,newq,k+subscription,e.id)}
     else{let fraction=dec(e.basisFraction);check(fraction<=S&&qty(i)>0n,'Basis allocation required');let q=0n,k=0n;for(const l of pos(i)){q+=exact(l.q,n,d);let b=mul(l.cost,fraction);l.cost-=b;k+=b}add(j,q,k,e.id)}
    }
   }else throw Error('Unknown ledger event '+type);
   journal.push({id:e.id,type,at:e.at,currency:c,cash:str(a.cash),reserved:str(a.reserved),position:i&&instruments.has(i)?str(qty(i)):null,evidenceId:e.evidenceId});
  }
  const result={algorithm:'421-fifo-settlement-v1',cutoff:o.cutoff,publication:o.publication,inputHash:await Financial420.hash({events:x.events.filter(e=>e.publication<=o.publication&&when(e.knownAt)<=cut&&when(e.at)<=cut),calendar:[...cal.values()],instruments:x.instruments}),cash:[...accounts].map(([c,a])=>({currency:c,settled:str(a.cash),reserved:str(a.reserved),available:str(a.cash-a.reserved),realized:str(realized.get(c)||0n)})),positions:[...lots].map(([i,a])=>({isin:i,quantity:str(qty(i)),basis:str(basis(i)),lots:a.map(l=>({id:l.id,quantity:str(l.q),basis:str(l.cost)}))})),pending:[...pending].map(([id,p])=>({...p,id,amount:str(p.amount)})),entitlements:[...ent].map(([id,p])=>({...p,id,gross:str(p.gross)})),journal,trust:'local input evidence identifiers only; not broker-authenticated',scope:'long only; trade-date FIFO, explicit settlement and tax; no automated market orders'};
  return {...result,runHash:await Financial420.hash(result)}
 }
 async function simulateOrder(x){
  const {origin,laterOrigin,signal}=x;check(signal&&['BUY','SELL'].includes(signal.side)&&when(laterOrigin.cutoff)>when(origin.cutoff)&&laterOrigin.publication>=origin.publication,'Order scenario requires later origin and side');
  const a=series(x,origin),b=series(x,laterOrigin),cut=when(origin.cutoff),anchor=a.adjusted.at(-1).date;
  // Do not submit into an already-open session or infer a new target after a schedule revision.
  let date=target(a,1);check(date,'Next session not known at signal origin');let planned=a.cal.get(date),actual=b.cal.get(date);
  check(when(planned.intervals[0].open)>cut,'Next session already open');
  if(!actual||actual.status!=='trading'||when(actual.intervals[0].open)!==when(planned.intervals[0].open))return {status:'not-filled',reason:'session cancelled or revised; no silent reschedule',date};
  const r=b.raw.find(q=>q.date===date);if(!r)return {status:'not-filled',reason:'no closed raw quote observed at later origin',date};
  let quantity=dec(signal.quantity,false),lot=dec(signal.lotSize,false),slip=dec(signal.slippage),feeRate=dec(signal.feeRate);check(quantity%lot===0n&&slip<=S/20n&&feeRate<=S/20n,'Lot or rates invalid');
  const px=dec(r.open.toFixed(8),false),price=mul(px,signal.side==='BUY'?S+slip:S-slip),gross=mul(quantity,price),fee=mul(gross,feeRate);
  const result={status:'hypothetical-fill',signalAt:origin.cutoff,scheduledSession:date,executedAt:actual.intervals[0].open,settlementDate:actual.settlementDate,side:signal.side,quantity:str(quantity),price:str(price),gross:str(gross),fee:str(fee),currency:r.currency,provenance:{decisionHash:await Financial420.hash(a.manifest),laterHash:await Financial420.hash({manifest:b.manifest,raw:b.raw}),laterCutoff:laterOrigin.cutoff},scope:'D1 open simulation, no actual order, market depth, partial fills or liquidity guarantee; not automatically posted to ledger'};
  return {...result,runHash:await Financial420.hash(result)}
 }
 return {series,calendar,contains,target,models,ledger,simulateOrder,when,marketDate,validateSession,economicOrder}
})();
/* Explicit page mode: never replace legacy source globally. Input remains session-local. */
const pit421State={enabled:{forecast:false,risk:false,backtest:false},input:'',sub:'forecast'};
function pit421Route(v,token,kind,legacy){
 if(pit421State.enabled[kind])return pit421Page(v,token,kind);
 const r=legacy(v);
 const mount=()=>{if(!pageIsCurrent(v,token,kind)||v.querySelector('#pit421Switch'))return;const bar=document.createElement('div');bar.className='toolbar';const b=document.createElement('button');b.id='pit421Switch';b.type='button';b.textContent='Режим PIT · календарь 040.4.21';b.onclick=()=>{pit421State.enabled[kind]=true;render()};bar.append(b);v.prepend(bar)};
 mount();if(r?.then)return r.then(mount);return r
}
function pit421Page(v,token,kind){
 const title=kind==='forecast'?'Прогнозирование и оптимизация':kind==='risk'?'Анализ рисков':'Backtest и исполнение';
 v.innerHTML=head(title+' · PIT','Отдельный календарный контур. Старый режим не использует этот набор.', '<button id="pit421Legacy" type="button">Обычный режим</button>')+'<div class="card"><div class="toolbar"><label class="field">Операция<select id="pit421Task"></select></label><label class="field">Источник<select id="pit421Source"><option value="local">Локальный JSON</option><option value="sql">PostgreSQL origins</option></select></label><label class="field">Файл JSON<input type="file" id="pit421File" accept=".json,application/json"></label><button id="pit421Run" class="primary" type="button">Рассчитать</button><button id="pit421Export" type="button" disabled>Экспорт</button></div><label class="field">Входной пакет<textarea id="pit421Input" rows="7"></textarea></label><p id="pit421Status" role="status">Импортируйте шаблон из examples421. Официальность локального календаря и меток времени не подтверждается.</p><div id="pit421Summary" class="tablewrap"></div><details><summary>Полный результат и происхождение</summary><pre id="pit421Output" style="white-space:pre-wrap;max-height:34rem;overflow:auto"></pre></details></div>';
 const el=id=>v.querySelector('#'+id),alive=()=>pageIsCurrent(v,token,kind)&&el('pit421Run'),status=s=>{if(alive())el('pit421Status').textContent=s};
 const opts=kind==='forecast'?[['forecast','Прогноз'],['optimizer','Оптимизация']]:kind==='risk'?[['risk','Риск']]:[['validation','PIT проверка прогнозов'],['simulate','Модель исполнения следующей сессии'],['ledger','Журнал сделок и денежных потоков']];
 if(kind!=='risk')opts.push(['calendar','Проверка календаря/ряда'],['register','Регистрация календаря/порядка SQL']);
 for(const [value,label] of opts){const o=document.createElement('option');o.value=value;o.textContent=label;el('pit421Task').append(o)}
 el('pit421Input').value=pit421State.input;el('pit421Input').oninput=()=>{pit421State.input=el('pit421Input').value};
 el('pit421Legacy').onclick=()=>{pit421State.enabled[kind]=false;render()};
 let result=null,busy=false;
 el('pit421File').onchange=async()=>{try{let f=el('pit421File').files[0];if(!f)return;if(f.size>24*1024*1024)throw Error('Файл более 24 МиБ');let s=await f.text();JSON.parse(s);if(alive()){el('pit421Input').value=s;pit421State.input=s}}catch(e){status('Ошибка: '+e.message)}};
 function table(headers,rows){const t=document.createElement('table'),h=document.createElement('thead'),b=document.createElement('tbody');let tr=document.createElement('tr');for(const k of headers){let q=document.createElement('th');q.textContent=k;tr.append(q)}h.append(tr);for(let row of rows){tr=document.createElement('tr');for(let k of row){let q=document.createElement('td');q.textContent=k==null?'—':String(k);tr.append(q)}b.append(tr)}t.append(h,b);return t}
 function show(r,task){if(!alive())return;el('pit421Output').textContent=JSON.stringify(r,null,2);const s=el('pit421Summary');s.replaceChildren();if(r.folds){let f=r.folds.at(-1);if(task==='risk')s.append(table(['Показатель','Значение'],Object.entries(f.risk).map(([k,v])=>[k,typeof v==='object'?JSON.stringify(v):v])));else if(task==='optimizer')s.append(table(['Индикатор','Прогноз доходности','Выбран'],f.candidates.map(q=>[q.id,q.return,q.id===f.optimizer?.id?'Да':''])));else s.append(table(['Модель','Статус','Цена','Доходность','MAE','Оценок'],Object.entries(f.models).map(([id,m])=>[id,m.status,m.price,m.return,r.metrics[id]?.mae,r.metrics[id]?.n])))}else if(r.cash)s.append(table(['Валюта','Урегулированные средства','Резерв','Доступно','Реализовано'],r.cash.map(q=>[q.currency,q.settled,q.reserved,q.available,q.realized])));else if(r.manifest)s.append(table(['Дата','Закрытие','Объём'],r.adjusted.slice(-20).map(q=>[q.date,q.close,q.volume])));el('pit421Export').disabled=false}
 el('pit421Run').onclick=async()=>{if(busy)return;busy=true;result=null;el('pit421Export').disabled=true;el('pit421Output').textContent='';el('pit421Summary').replaceChildren();status('Расчёт…');try{
 const x=JSON.parse(el('pit421Input').value),task=el('pit421Task').value,sql=el('pit421Source').value==='sql';let pack;
 if(task==='register'){if(!sql||!pg417.active())throw Error('Подключите SQL и выберите PostgreSQL');result=await pg417.req('execution/register',x)}
 else if(task==='ledger'||task==='simulate'){if(sql)throw Error('Журнал/сценарий сейчас принимает локальные доказательства, не SQL');result=task==='ledger'?await Financial421.ledger(x,x.origin):await Financial421.simulateOrder(x)}
 else{if(sql){if(!pg417.active())throw Error('Подключите PostgreSQL');pack=(await pg417.req('execution/snapshots',x)).items}else{if(!Array.isArray(x.origins))throw Error('Требуется origins');pack=x.origins.map(o=>({x,o}))}
 if(task==='calendar'){let p=pack.at(-1),r=Financial421.series(p.x,p.o);result={raw:r.raw,adjusted:r.adjusted,manifest:r.manifest}}
 else result=await Financial421.models(pack,x.options||{})}
 show(result,task);status('Готово. '+(sql?'SQL ответ; приёмка отложена, документы не аутентифицированы.':'Локальный пакет; не подтверждение фактических сделок или официального календаря.'));
 }catch(e){status('Ошибка: '+redactSensitiveText(e.message))}finally{busy=false}};
 el('pit421Export').onclick=()=>{if(!result)return;const a=document.createElement('a'),u=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}));a.href=u;a.download='MOEX_040_4_21_PIT.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)};
}
