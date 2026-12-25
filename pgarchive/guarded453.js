/* Explicit guarded profile; no legacy global settings mutation, no network fallback. */
const GuardedEngine453=(()=>{
 const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
 const stable=v=>v===null?'null':Array.isArray(v)?'['+v.map(stable).join(',')+']':typeof v==='object'?'{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+stable(v[k])).join(',')+'}':JSON.stringify(v);
 const sha=async s=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s))),x=>x.toString(16).padStart(2,'0')).join('');
 const cfg=Object.freeze({smaFastPeriod:20,smaMediumPeriod:50,emaPeriod:20,rsiPeriod:14,otherIndicatorPeriod:14});
 async function decode(r){
  assert(r&&typeof r.packetText==='string'&&r.packetText.length<=32*1024*1024&&typeof r.packetSha256==='string','Неверный пакет строгого режима');
  assert(await sha(r.packetText)===r.packetSha256,'SHA-256 пакета не совпадает');
  const p=JSON.parse(r.packetText);assert(p.kind==='moex-guarded-input453'&&p.schema===1,'Неизвестный формат пакета');
  return {p,packetSha256:r.packetSha256,packetText:r.packetText};
 }
 function rowsFor(p){
  assert(p.state==='READY_GUARDED'&&Array.isArray(p.rows)&&p.rows.length>=80,'Строгий допуск BLOCKED');
  let prev='';return p.rows.map(r=>{
   assert(typeof r.date==='string'&&r.date>prev&&/^\d{4}-\d{2}-\d{2}$/.test(r.date),'Нарушение последовательности дат');prev=r.date;
   for(const k of ['open','high','low','close','volume'])assert(typeof r[k]==='number'&&Number.isFinite(r[k])&&(k==='volume'?r[k]>=0:r[k]>0),'Недопустимое число, отсутствующие объёмы не подменяются');
   assert(r.high>=Math.max(r.open,r.close)&&r.low<=Math.min(r.open,r.close)&&r.high>=r.low,'Неверный OHLC');
   return {date:r.date,open:r.open,high:r.high,low:r.low,close:r.close,volume:r.volume};
  });
 }
 const clean=x=>JSON.parse(JSON.stringify(x));
 async function run(w,params){
  w=await decode(w);const p=w.p,r=rowsFor(p),kind=p.request.purpose;
  let result,profile,functions;
  if(kind==='forecast'){
   const h=params.horizon;assert(Number.isInteger(h)&&h>=1&&h<=250&&Object.keys(params).length===1,'Горизонт 1–250');
   if(p.request.adjustment==='split'){
    const log=r.slice(1).map((v,i)=>Math.log(v.close/r[i].close)),mu=log.reduce((a,b)=>a+b,0)/log.length;
    assert(Number.isFinite(mu)&&Math.abs(mu*h)<100,'Неприемлемый показатель экспоненты');result={model:'split-log-drift-v1',horizon:h,price:r.at(-1).close*Math.exp(mu*h),asOf:r.at(-1).date,validation:'not-assessed'};profile='split-reference-only';functions=[rowsFor,run];
   }else{
    result=standaloneGenerateForecast(r,p.source.ticker,[h],cfg);profile='existing-forecast-js-reference-v2-fixed-indicators';functions=[standaloneGenerateForecast,makeForecast,indicatorSnapshot,buildAdvancedForecastModels,standaloneGarch,rowsFor];
   }
  }else if(kind==='backtest'){
   assert(p.request.adjustment==='raw','Нельзя исполнять сделки по скорректированным ценам');
   assert(params&&Object.keys(params).sort().join(',')==='capital,fast,feeBps,lotSize,period,slipBps,slow,strategy','Точный набор параметров бэктеста');
   assert(['sma','ema','rsi'].includes(params.strategy),'Неподдерживаемая стратегия');
   assert(['fast','slow','period','capital','feeBps','slipBps','lotSize'].every(k=>typeof params[k]==='number'&&Number.isFinite(params[k])),'Числовые параметры обязательны');
   assert(Number.isInteger(params.fast)&&Number.isInteger(params.slow)&&Number.isInteger(params.period),'Периоды целые');
   const opts={ticker:p.source.ticker,group:p.source.group,strategy:params.strategy,fast:params.fast,slow:params.slow,period:params.period,rsiLow:30,rsiHigh:70,capital:params.capital,commission:params.feeBps/10000,slippage:params.slipBps/10000,lotSize:params.lotSize,positionSizePct:100,exitFractionPct:100};
   assert(Object.values(opts).every(v=>typeof v!=='number'||Number.isFinite(v))&&Number.isInteger(opts.lotSize),'Некорректные параметры');
   const bt=standaloneRunBacktest(r,opts);const {id,generatedAt,...deterministic}=bt;result={...deterministic,signalTiming:'Сигнал по замороженным свечам строго до следующего открытия',lotSizeSource:'explicit-manual'};
   profile='existing-event-js-reference-v1';functions=[standaloneRunBacktest,standaloneStrategySignals,standaloneNormalizeOHLC,rowsFor];
  }else if(kind==='optimizer'){
   const h=params.horizon;assert(Number.isInteger(h)&&h>=1&&h<=20&&Object.keys(params).length===1,'Горизонт оптимизатора 1–20');
   const specs=['SMA','EMA','RSI'].flatMap(name=>[5,10,14,20,30,50].map(p=>({name,p})));
   const d={t:p.source.ticker,rows:r,cut:r.length-1,series:specs.map(s=>optimizerSeries(r,s.name,s.p))};
   const best=optimizerSelect([d],specs,h,1,h);assert(best,'Недостаточно данных для трёх исторических окон');
   const v=best.chosen.map(s=>optimizerFit(d.series[s.index],r,d.cut,h));assert(v.every(Number.isFinite),'Нет корректного прогноза оптимизатора');
   result={best,price:r.at(-1).close*(1+v.reduce((a,b)=>a+b,0)/v.length),asOf:r.at(-1).date,scope:'Внутренняя историческая настройка; независимая точность не измерена'};
   profile='existing-indicator-optimizer-limited-grid-v1';functions=[optimizerSeries,optimizerFit,optimizerSelect,optimizerValidationCuts,rowsFor];
  }else throw Error('Неизвестная модель');
  const doc=clean({kind:'moex-guarded-engine-run453',candidate:'040.4.53',profile,packetSha256:w.packetSha256,origin:p.origin,source:p.source,request:p.request,params,config:cfg,engineSha256:await sha(functions.map(f=>f.toString()).join('\n')),result,readOnly:true,productionReady:false});
  return {...doc,runSha256:await sha(stable(doc))};
 }
 async function walk(windows,h,execute=run){
  assert(Array.isArray(windows)&&windows.length>=2&&windows.length<=8&&Number.isInteger(h)&&h>=1&&h<=20,'Нужны 2–8 снимков и горизонт 1–20');
  assert(windows.every(w=>typeof w.packetText==='string')&&windows.reduce((n,w)=>n+w.packetText.length,0)<=32*1024*1024,'Совокупный размер пакетов Walk-forward превышает 32 МиБ');
  windows=await Promise.all(windows.map(decode));const result=[];const first=windows[0].p;
  for(let i=0;i<windows.length;i++){
   const w=windows[i],p=w.p;rowsFor(p);
   assert(p.request.purpose==='forecast'&&p.request.adjustment==='raw','Walk-forward только raw');
   assert(stable({...p.request,base:{...p.request.base,to:null,originId:null}})===stable({...first.request,base:{...first.request.base,to:null,originId:null}}),'Разный ряд или политика');
   if(i){const prev=windows[i-1].p;assert(Date.parse(p.origin.cutoff)>Date.parse(prev.origin.cutoff)&&p.origin.publication>=prev.origin.publication&&p.rows.at(-1).date>prev.rows.at(-1).date,'Снимки и окна должны строго возрастать')}
   // Compute each forecast independently before looking at the later packet.
   if(i+1<windows.length){
    const forecast=await execute(w,{horizon:h});
    result.push({origin:p.origin,packetSha256:w.packetSha256,runSha256:forecast.runSha256,baseDate:p.rows.at(-1).date,price:forecast.result.forecasts[0].price});
   }
  }
  for(let i=0;i<result.length;i++){
   const f=result[i],next=windows[i+1].p,after=next.rows.filter(r=>r.date>f.baseDate);
   assert(after.length>=h,'Следующий снимок не покрывает полный горизонт');
   // Do not score targets whose session could have started by the forecast cutoff.
   const target=after[h-1],cal=next.rawReport.calendarProof.find(c=>c.date===after[0].date);
   assert(cal&&cal.intervals.every(v=>Date.parse(v.open)>Date.parse(f.origin.cutoff)),'Первый целевой бар уже начался к моменту исходного снимка');
   f.targetDate=target.date;f.actual=target.close;f.actualPacketSha256=windows[i+1].packetSha256;f.absolutePctError=100*Math.abs(f.price-target.close)/target.close;
  }
  const doc={kind:'moex-guarded-walk-forward453',horizon:h,folds:result,mape:result.reduce((a,f)=>a+f.absolutePctError,0)/result.length,inputPackets:windows.map(w=>({packetSha256:w.packetSha256,request:w.p.request,origin:w.p.origin})),scope:'Отдельные сохранённые снимки; не оценка будущей доходности',productionReady:false};
  return {...doc,runSha256:await sha(stable(doc))};
 }
 return {decode,run,walk,rowsFor,stable};
})();
