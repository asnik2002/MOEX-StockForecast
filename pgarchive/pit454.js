/* Separate captured-origin model profile; no implicit source substitution. */
const PIT454=(()=>{
 const check=(v,m)=>{if(!v)throw Error(m)},stable=GuardedEngine453.stable;
 const sha=async s=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s))),x=>x.toString(16).padStart(2,'0')).join('');
 const seal=async d=>({...d,runSha256:await sha(stable(d))});
 const size=ws=>{check(Array.isArray(ws)&&ws.length&&ws.every(w=>typeof w.packetText==='string')&&ws.reduce((n,w)=>n+w.packetText.length,0)<=32*1024*1024,'Лимит пакетов 32 млн символов')};
 async function decode(w){
  size([w]);check(await sha(w.packetText)===w.packetSha256,'Неверный хеш PIT');const p=JSON.parse(w.packetText);
  check(p.kind==='moex-pit454'&&p.schema===1,'Неизвестный пакет PIT');
  check(p.state==='READY'&&p.request.allowedProviders.includes(p.source.provider),'PIT BLOCKED / источник запрещён');
  const rows=GuardedEngine453.rowsFor({...p,state:'READY_GUARDED'});
  check(rows.length>=p.request.base.policy.minBars&&p.origin.id===p.request.base.originId&&Number.isFinite(Date.parse(p.origin.cutoff)),'Неверный origin или минимум истории');
  return {p,rows,packetSha256:w.packetSha256};
 }
 function params(h,trainBars){check(Number.isInteger(h)&&h>=1&&h<=20&&Number.isInteger(trainBars)&&trainBars>=40&&trainBars<=250,'Горизонт 1–20, обучение 40–250');return SF4Evidence.settings({horizon:h,trainBars,step:1,maxOrigins:1})}
 function models(rows,h,trainBars){
  const cfg=params(h,trainBars);check(rows.length>=trainBars,'Недостаточная история обучения');
  return SF4Evidence.registry.map(m=>{try{const price=SF4Evidence.predict(m.id,rows,cfg);check(Number.isFinite(price)&&price>0,'Неверный прогноз');return {id:m.id,status:'PASS',price}}catch(e){return {id:m.id,status:'BLOCKED',reason:String(e.message).slice(0,120)}}});
 }
 function mc(rows,h,paths,seed){
  check(Number.isInteger(paths)&&paths>=100&&paths<=10000&&Number.isInteger(seed)&&seed>=0&&seed<=4294967295,'Недопустимые Monte Carlo параметры');
  const returns=rows.slice(1).map((r,i)=>r.close/rows[i].close-1);
  return monteCarloBootstrap(returns,paths,h,.05,seed);
 }
 async function run(w,h,trainBars,paths=1000,seed=42){
  const {p,rows,packetSha256}=await decode(w),cfg=params(h,trainBars);
  const forecasts=models(rows,h,trainBars);
  return seal({kind:'moex-pit-models454',packetSha256,origin:p.origin,source:p.source,request:p.request,
   settings:cfg,modelSourceSha256:PIT454ModelSourceSHA,monteCarloSourceSha256:await sha([monteCarloBootstrap,seededRandom].map(f=>f.toString()).join("\n")),forecasts,modelCount:forecasts.length,monteCarlo:{paths,seed,horizon:h,...mc(rows,h,paths,seed)},scope:'As-of point forecast; no internal benchmark on revised past windows',productionReady:false});
 }
 const comparable=(p,q)=>stable({...p.request,base:{...p.request.base,to:null,originId:null}})===stable({...q.request,base:{...q.request.base,to:null,originId:null}});
 async function walk(ws,h,trainBars,paths=1000,seed=42){
  size(ws);check(ws.length>=2&&ws.length<=12,'2–12 сохранённых origin');const decoded=await Promise.all(ws.map(decode));
  const folds=[];
  for(let i=0;i<decoded.length;i++){
   const {p,rows}=decoded[i];check(p.request.adjustment==='raw','Оценка сырого ряда; не смешивать шкалы корректировки');
   if(i){const prev=decoded[i-1];check(comparable(p,prev.p)&&Date.parse(p.origin.cutoff)>Date.parse(prev.p.origin.cutoff)&&p.origin.publication>=prev.p.origin.publication&&rows.at(-1).date>prev.rows.at(-1).date,'Несовместимые либо не возрастающие окна')}
   if(i+1<decoded.length)folds.push({forecast:await run(ws[i],h,trainBars,paths,seed),baseDate:rows.at(-1).date});
  }
  for(let i=0;i<folds.length;i++){
   const f=folds[i],next=decoded[i+1],after=next.rows.filter(r=>r.date>f.baseDate);
   check(after.length>=h,'Следующее окно не покрывает горизонт');
   const cal=next.p.rawReport.calendarProof.find(c=>c.date===after[0].date);
   check(cal&&cal.intervals.length&&cal.intervals.every(v=>Date.parse(v.open)>Date.parse(f.forecast.origin.cutoff)),'Целевой период уже начался');
   const target=after[h-1];f.target={date:target.date,close:target.close,packetSha256:next.packetSha256,revision:next.p.vintages.find(v=>v.date===target.date)?.selectedBatchId??null};
  }
  const metrics=SF4Evidence.registry.map(m=>{let e=[];for(const f of folds){const v=f.forecast.forecasts.find(v=>v.id===m.id);if(v.status==='PASS')e.push(Math.abs(v.price/f.target.close-1)*100)}
   return {id:m.id,folds:e.length,mape:e.length===folds.length?e.reduce((a,b)=>a+b,0)/e.length:null}});
  return seal({kind:'moex-pit-walk454',horizon:h,folds,metrics,scope:'Оценка на явно выбранной поздней ревизии; не исполнение и не доказательство будущей доходности',productionReady:false});
 }
 async function portfolio(ws,weights,h,paths,seed){
  size(ws);check(ws.length>=2&&ws.length<=8&&Array.isArray(weights)&&weights.length===ws.length&&weights.every(w=>Number.isFinite(w)&&w>0)&&Math.abs(weights.reduce((a,b)=>a+b,0)-1)<1e-9,'2–8 инструментов, положительные веса в сумме 1');
  params(h,40);check(Number.isInteger(paths)&&paths>=100&&paths<=10000&&Number.isInteger(seed)&&seed>=0&&seed<=4294967295,'Неверные параметры симуляции');
  const ds=await Promise.all(ws.map(decode)),f=ds[0],orig=f.p.origin,dates=f.rows.map(r=>r.date).join(','),currency=f.p.rawReport.rows[0]?.currency;
  check(typeof currency==='string'&&currency.length===3,'Неизвестная валюта');
  check(ds.every(d=>d.p.request.adjustment==='raw'&&stable(d.p.origin)===stable(orig)&&d.rows.map(r=>r.date).join(',')===dates&&d.p.rawReport.rows.every(r=>r.currency===currency)),'Требуются синхронные raw-ряды одной валюты и origin');
  check(new Set(ds.map(d=>d.p.request.base.isin)).size===ds.length,'Дубликат ISIN');
  // Resample entire daily return vector (preserves cross-sectional dependence).
  const returns=f.rows.slice(1).map((_,i)=>ds.reduce((s,d,j)=>s+weights[j]*(d.rows[i+1].close/d.rows[i].close-1),0));
  const risk=monteCarloBootstrap(returns,paths,h,.05,seed);
  return seal({kind:'moex-pit-portfolio454',origin:orig,currency,inputs:ds.map((d,i)=>({source:d.p.source,isin:d.p.request.base.isin,weight:weights[i],packetSha256:d.packetSha256})),risk,paths,horizon:h,seed,scope:'Модель ежедневной перебалансировки, без комиссий, лотов, исполнения или валютной конвертации',productionReady:false});
 }
 // Long-only, one-session reference simulation. Orders are decided before target open.
 async function strategy(groups,weights,lots,capital,feeBps,trainBars,modelId){
  check(Array.isArray(groups)&&groups.length>=2&&groups.length<=12&&groups.every(g=>Array.isArray(g)&&g.length>=2&&g.length<=8&&g.length===weights.length),'2–12 окон, 2–8 инструментов');size(groups.flat());
  check(weights.every(w=>Number.isFinite(w)&&w>0)&&Math.abs(weights.reduce((a,b)=>a+b,0)-1)<1e-9&&Array.isArray(lots)&&lots.length===weights.length&&lots.every(x=>Number.isInteger(x)&&x>=1&&x<=1000000),'Неверные веса или ручные лоты');
  check(Number.isFinite(capital)&&capital>=1000&&capital<=1e9&&Number.isInteger(feeBps)&&feeBps>=0&&feeBps<=500&&SF4Evidence.registry.some(m=>m.id===modelId),'Неверный капитал, комиссия или модель');
  params(1,trainBars);const ds=[];for(const g of groups)ds.push(await Promise.all(g.map(decode)));
  let cash=Math.floor(capital*100),folds=[],currency=ds[0][0].p.rawReport.rows[0]?.currency;
  check(typeof currency==='string'&&currency.length===3,'Нет валюты');
  for(let i=0;i<ds.length;i++){
   const g=ds[i],first=g[0],dates=first.rows.map(r=>r.date).join(',');
   check(g.every(d=>d.p.request.adjustment==='raw'&&stable(d.p.origin)===stable(first.p.origin)&&d.rows.map(r=>r.date).join(',')===dates&&d.p.rawReport.rows.every(r=>r.currency===currency))&&new Set(g.map(d=>d.p.request.base.isin)).size===g.length,'Смешанные даты, источники, валюты или корпоративные корректировки');
   if(i){
    const prior=ds[i-1];check(g.every((d,j)=>comparable(d.p,prior[j].p)&&Date.parse(d.p.origin.cutoff)>Date.parse(prior[j].p.origin.cutoff)&&d.p.origin.publication>=prior[j].p.origin.publication&&d.rows.length===prior[j].rows.length+1&&d.rows.slice(0,-1).every((r,k)=>r.date===prior[j].rows[k].date)),'Нужна ровно одна новая сессия на неизменном ряду');
   }
  }
  for(let i=0;i+1<ds.length;i++){
   const g=ds[i],next=ds[i+1],start=cash,signals=[];
   // Freeze all decisions independently before reading target quotes.
   for(let j=0;j<g.length;j++){
    const d=g[j],price=SF4Evidence.predict(modelId,d.rows,params(1,trainBars));
    check(Number.isFinite(price)&&price>0,'Модель не дала прогноз');
    signals.push({isin:d.p.request.base.isin,packetSha256:d.packetSha256,price,base:d.rows.at(-1).close,buy:price>d.rows.at(-1).close});
   }
   let trades=[],entryCash=start;
   for(let j=0;j<g.length;j++){
    const d=next[j],r=d.rows.at(-1),prior=g[j],cal=d.p.rawReport.calendarProof.find(c=>c.date===r.date);
    check(cal&&cal.intervals.length&&cal.intervals.every(v=>Date.parse(v.open)>Date.parse(prior.p.origin.cutoff)),'Сессия уже началась к моменту сигнала');
    if(!signals[j].buy)continue;
    const budget=Math.min(entryCash,Math.floor(start*weights[j])),lot=lots[j],oneLot=Math.ceil(r.open*lot*100*(1+feeBps/10000));
    let units=Math.floor(budget/oneLot)*lot;
    check(Number.isSafeInteger(units),'Превышение лотового лимита');
    if(!units)continue;
    let buy=Math.ceil(units*r.open*100),buyFee=Math.ceil(buy*feeBps/10000);
    if(buy+buyFee>budget){units-=lot;if(!units)continue;buy=Math.ceil(units*r.open*100);buyFee=Math.ceil(buy*feeBps/10000)}
    check(buy+buyFee<=budget,'Бюджет превышен');
    const sell=Math.floor(units*r.close*100),sellFee=Math.ceil(sell*feeBps/10000);
    check([buy,buyFee,sell,sellFee].every(Number.isSafeInteger),'Денежная сумма вне точного диапазона');
    entryCash-=buy+buyFee;cash+=sell-sellFee-buy-buyFee;check(Number.isSafeInteger(cash)&&cash>=0,'Недопустимый денежный остаток');
    trades.push({isin:signals[j].isin,date:r.date,quantity:units,lotSize:lot,entryOpen:r.open,exitClose:r.close,buyMinor:buy,sellMinor:sell,feesMinor:buyFee+sellFee,actualPacketSha256:d.packetSha256,revision:d.p.vintages.find(v=>v.date===r.date)?.selectedBatchId??null});
   }
   folds.push({origin:g[0].p.origin,signals,trades,openingCashMinor:start,closingCashMinor:cash});
  }
  return seal({kind:'moex-pit-strategy454',modelId,trainBars,weights,lots,feeBps,currency,initialCapitalMinor:Math.floor(capital*100),finalCashMinor:cash,folds,modelSourceSha256:PIT454ModelSourceSHA,scope:'Симулируемые D1 open/close на выбранной поздней ревизии, ручной лот, 2 знака денежной дроби, без подтверждения фактического исполнения; corporate actions блокируются',productionReady:false});
 }
 // Explicit hypothetical holding (not brokerage ledger): exact split ratios and gross dividend receivables.
 async function holding(w,quantity){
  const {p,rows,packetSha256}=await decode(w);
  check(p.request.adjustment==='total-return'&&p.derived&&Array.isArray(p.actionProof),'Нужен проверенный аналитический ряд split + dividend');
  check(typeof quantity==='string'&&/^[1-9][0-9]{0,11}$/.test(quantity),'Начальное количество целых бумаг (1–12 цифр)');
  const dec=s=>{check(typeof s==='string'&&/^\d{1,18}(?:\.\d{1,12})?$/.test(s),'Неверное точное десятичное число');let [a,b='']=s.split('.');return BigInt(a+b)*10n**BigInt(12-b.length)};
  const decText=n=>{const s=n.toString().padStart(13,'0');return s.slice(0,-12)+'.'+s.slice(-12)};
  const actions=p.actionProof.filter(a=>a.action.status!=='cancelled').sort((a,b)=>a.action.effectiveDate.localeCompare(b.action.effectiveDate)),currency=p.derived.raw[0].currency;
  check(new Set(actions.map(a=>a.action.effectiveDate)).size===actions.length,'Неоднозначные действия');
  let units=BigInt(quantity),receivable=0n,events=[];
  for(const a of actions){
   const x=a.action;check(x.status==='confirmed'&&x.effectiveDate>rows[0].date&&x.effectiveDate<=rows.at(-1).date&&a.publication<=p.origin.publication&&Date.parse(a.knownAt)<=Date.parse(p.origin.cutoff),'Действие вне допуска PIT');
   if(x.actionType==='split'||x.actionType==='reverse_split'){
    const n=units*dec(x.ratioTo),d=dec(x.ratioFrom);check(d>0n&&n>0n&&n%d===0n,'Дробные бумаги требуют подтверждения компенсации');
    const old=units;units=n/d;check(units<=1000000000000000000n,'Количество вне лимита');
    events.push({key:a.key,date:x.effectiveDate,type:x.actionType,before:String(old),after:String(units)});
   }else if(x.actionType==='dividend'){
    check(x.currency===currency,'Валюта дивиденда отличается');const amount=units*dec(x.amount);check(amount>0n,'Дивиденд должен быть положительным');
    receivable+=amount;events.push({key:a.key,date:x.effectiveDate,type:'dividend',quantity:String(units),grossReceivable:decText(amount),declaredPaymentDate:x.paymentDate??null,paid:false});
   }else throw Error('Неподдерживаемое корпоративное действие');
  }
  return seal({kind:'moex-pit-holding454',packetSha256,origin:p.origin,isin:p.request.base.isin,currency,initialQuantity:quantity,finalQuantity:String(units),grossReceivable:decText(receivable),creditedCash:'0.000000000000',events,scope:'Гипотетическое непрерывное владение с начала ряда; право и получение денег требуют сверки с брокером; налог, record-date/settlement и компенсация дробей не моделируются',productionReady:false});
 }
 // Local user policy, explicit save/load, never a global fallback.
 function policy(q){const p=q.base.policy;check(typeof q.base.key==='string'&&q.base.key.length<=512&&typeof q.base.isin==='string'&&/^[A-Z0-9]{12}$/.test(q.base.isin),'Неверный ключ политики');check(['raw','split','total-return'].includes(q.adjustment)&&Array.isArray(q.allowedProviders)&&q.allowedProviders.length&&q.allowedProviders.length<=6&&new Set(q.allowedProviders).size===q.allowedProviders.length&&q.allowedProviders.every(x=>['moex','alor','finam','tbank','custom','file'].includes(x)),'Неверные источники');check(Number.isInteger(p.minBars)&&p.minBars>=80&&p.minBars<=1096&&Number.isFinite(p.maxJumpPct)&&p.maxJumpPct>=1&&p.maxJumpPct<=100,'Неверные критерии');return {schema:1,key:q.base.key,isin:q.base.isin,adjustment:q.adjustment,allowedProviders:[...q.allowedProviders],minBars:p.minBars,maxJumpPct:p.maxJumpPct}}
 return {decode,run,walk,portfolio,strategy,holding,policy};
})();
