/* 420: point forecasts per origin; no validation inside one retrospectively adjusted series. */
const Financial420=(()=>{
 const check=(ok,m)=>{if(!ok)throw Error(m)},finite=Number.isFinite;
 const stable=x=>JSON.stringify(x,(_,v)=>{check(typeof v!=='number'||finite(v),'Non-finite model output');return v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v});
 async function hash(x){check(globalThis.crypto?.subtle,'SHA-256 unavailable');return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(stable(x))))).map(b=>b.toString(16).padStart(2,'0')).join('')}
 const ts=t=>{check(typeof t==='string'&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})$/.test(t)&&finite(Date.parse(t)),'Explicit origin timestamp required');return Date.parse(t)};
 function normalize(v){
  check(v?.manifest&&Array.isArray(v.adjusted)&&v.adjusted.length>=5&&v.adjusted.length<=20000,'PIT series: 5–20000 observations');
  let prev='';return v.adjusted.map(q=>{check(typeof q.date==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(q.date)&&finite(Date.parse(q.date))&&new Date(q.date).toISOString().slice(0,10)===q.date&&q.date>prev&&q.date<new Date(ts(v.manifest.cutoff)).toISOString().slice(0,10),'Unordered or future bar');prev=q.date;
  const r={date:q.date,open:Number(q.open),high:Number(q.high),low:Number(q.low),close:Number(q.close),volume:q.volume==null?null:Number(q.volume)};
  check(['open','high','low','close'].every(k=>q[k]!==null&&q[k]!==''&&finite(r[k])&&r[k]>0)&&r.low<=Math.min(r.open,r.close)&&r.high>=Math.max(r.open,r.close)&&(r.volume===null||finite(r.volume)&&r.volume>=0),'Invalid OHLCV');return r})
 }
 const modelIds=['naive','linear','drift','mean-reversion','arima','prophet','gbdt','gru'];
 function points(rows,h,advanced,registry=false){
  const recent=rows.slice(-750),c=recent.map(r=>r.close),vol=recent.map(r=>r.volume),last=c.at(-1),mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
  const tail=c.slice(-61),ret=tail.slice(1).map((p,i)=>Math.log(p/tail[i]));
  const result={};
  const model=(id,fn)=>{try{let p=fn();if(p&&typeof p==='object'){if(p.status!=='estimated') {result[id]={status:p.status||'unavailable'};return}p=p.price}result[id]=finite(p)&&p>0&&finite(p/last-1)?{status:'estimated',price:p,return:p/last-1}:{status:'unavailable'}}catch(e){result[id]={status:'failed',reason:String(e.message).slice(0,120)}}};
  model('naive',()=>last);model('linear',()=>linregForecast(c,h)[0]);model('drift',()=>last*Math.exp(mean(ret)*h));model('mean-reversion',()=>last+(mean(c.slice(-60))-last)*(1-Math.exp(-h/35)));
  if(advanced){model('arima',()=>fitArima110(c.map(Math.log),h));model('prophet',()=>prophetStyleForecast(c,h));model('gbdt',()=>vol.some(v=>v===null)?{status:'missing-volume'}:gradientBoostedForecast(c,vol,h,{seed:42}));model('gru',()=>gruForecast(c,h,{seed:42,epochs:6}))}
  if(registry){for(const m of SF4Evidence.registry)model('evidence:'+m.id,()=>SF4Evidence.predict(m.id,recent,{horizon:h,trainBars:40,step:5,maxOrigins:30}))}
  return result
 }
 function risk(rows){const c=rows.map(r=>r.close),returns=c.slice(1).map((x,i)=>x/c[i]-1),logs=c.slice(1).map((x,i)=>Math.log(x/c[i]));let m=logs.reduce((s,v)=>s+v,0)/logs.length,variance=logs.reduce((s,v)=>s+(v-m)**2,0)/(logs.length-1);
  const r=riskMetrics(returns,95);return {...r,annualizedLogVolatility:Math.sqrt(variance*252),periodsPerYear:252,units:'fraction',garch:standaloneGarch(logs)}
 }
 const specs=[['SMA',10],['SMA',20],['SMA',50],['EMA',10],['EMA',20],['RSI',14],['ROC',12],['ATR',14],['MACD',26,{fast:12,signal:9}]];
 function candidates(rows,h){return specs.map(([name,p,extra])=>{try{let a=optimizerSeries(rows,name,p,extra||{}),y=optimizerFit(a,rows,rows.length-1,h);return {id:name+':'+p,return:finite(y)?y:null}}catch(_){return {id:name+':'+p,return:null}}})}
 function label(fold,rows,h){const i=rows.findIndex(r=>r.date===fold.anchor);if(i<0||i+h>=rows.length)return null;const a=rows[i],b=rows[i+h];return {target:b.date,actualReturn:b.close/a.close-1}}
 function choose(previous,min=3){
  let winners=[];for(const [name,p] of specs){let id=name+':'+p,labels=previous.map(f=>{let q=f.candidates.find(c=>c.id===id);return q&&finite(q.return)&&f.label?Math.abs(q.return-f.label.actualReturn):null}).filter(finite);if(labels.length>=min)winners.push({id,n:labels.length,mae:labels.reduce((s,x)=>s+x,0)/labels.length})}
  return winners.sort((a,b)=>a.mae-b.mae||b.n-a.n||a.id.localeCompare(b.id))[0]||null
 }
 async function run(variants,options={}){
  const h=options.horizon??1,advanced=options.advanced===true,registry=options.registry!==false;
  check(Number.isInteger(h)&&h>=1&&h<=60&&Array.isArray(variants)&&variants.length>=1&&variants.length<=(advanced?15:100),'Horizon 1–60; origins 1–100 (advanced 15)');
  let previous=-Infinity,marker=-1,identity=null,anchorPrev='',folds=[];
  for(const v of variants){
   const p=v.manifest?.publication,t=ts(v.manifest?.cutoff),id=stable([v.manifest?.isin,v.manifest?.seriesKey,v.manifest?.mode]);
   check(Number.isSafeInteger(p)&&p>=marker&&p>=0&&t>previous&&(!identity||id===identity),'Origin order or identity mismatch');identity=id;previous=t;marker=p;
   const rows=normalize(v),anchor=rows.at(-1).date;check(anchor>=anchorPrev,'Regressing anchor date');anchorPrev=anchor;
   // Freeze each matured label at its first observed later origin. No tuning on later labels.
   for(const old of folds)if(!old.label){let q=label(old,rows,h);if(q)old.label={...q,availableAt:v.manifest.cutoff,publication:p}}
   const selected=choose(folds),cand=candidates(rows,h),candidate=selected?cand.find(c=>c.id===selected.id):null;
   const provenance={inputHash:await hash({manifest:v.manifest,raw:v.raw,adjusted:v.adjusted}),serverVariant:v.variant||null,cutoff:v.manifest.cutoff,publication:p,mode:v.manifest.mode,isin:v.manifest.isin,seriesKey:v.manifest.seriesKey,trust:v.manifest.trust||'SQL captured origin (server response)'};
   folds.push({anchor,provenance,models:points(rows,h,advanced,registry),risk:risk(rows),cashFlow:v.cashFlow?{algorithm:v.cashFlow.algorithm,first:v.cashFlow.rows[0],last:v.cashFlow.rows.at(-1),assumptions:v.cashFlow.assumptions,sha256:v.manifest.cashFlowHash}:null,candidates:cand,optimizer:selected&&finite(candidate?.return)?{...selected,return:candidate.return}:null,label:null});
  }
  const metrics={};for(const id of [...new Set([...modelIds,...folds.flatMap(f=>Object.keys(f.models)),'optimizer'])]){const errs=folds.flatMap(f=>{let v=id==='optimizer'?f.optimizer?.return:f.models[id]?.return;return f.label&&finite(v)?[Math.abs(v-f.label.actualReturn)]:[]});metrics[id]={n:errs.length,mae:errs.length?errs.reduce((s,x)=>s+x,0)/errs.length:null}}
  const result={algorithm:'420-origin-models-v1',horizon:h,advanced,registry,folds,metrics,notes:['Returns measured in later origin adjusted units; not a trading ledger or cash-flow backtest.','Optimizer uses only labels observed by each origin; internal diagnostic validation of existing engines is not reported.','Missing sessions / corporate actions can affect labels; completeness is not certified.']};return {...result,runHash:await hash(result)}
 }
 async function local(x){check(Array.isArray(x.origins),'origins required');return run(x.origins.map(o=>Financial419.calculate(x,o)),x.options||{})}
 return {run,local,normalize,points,risk,candidates,choose,label,hash}
})();
function pg420Mount(v){
 const el=id=>v.querySelector('#'+id),status=s=>el('pg420Status').textContent=s,show=x=>el('pg420Output').textContent=JSON.stringify(x,null,2),body=()=>JSON.parse(el('pg420Input').value),req=(p,b)=>{if(!pg417.active())throw Error('Подключите PostgreSQL');return pg417.req('financial/'+p,b)};
 let result=null,busy=false;
 const run=fn=>async()=>{if(busy)return;busy=true;try{status('Выполняется…');await fn()}catch(e){status('Ошибка: '+redactSensitiveText(e.message))}finally{busy=false}};
 el('pg420Local').onclick=run(async()=>{result=await Financial420.local(body());show(result);status('Локальный расчёт; времена предоставлены пользователем и не подтверждены SQL')});
 el('pg420Origins').onclick=run(async()=>{show(await req('origins',body()));status('Сохранённые origins из PostgreSQL')});
 el('pg420Sql').onclick=run(async()=>{let x=body();const variants=await req('snapshots',x);result=await Financial420.run(variants.items,x.options||{});show(result);status('Расчёт по отдельным SQL origins; полнота календаря и действий не подтверждена')});
 el('pg420Reconcile').onclick=run(async()=>{show(await req('reconciliation',body()));status('Ревизии объединены только при идентичной экономике и явной сверке')});
 el('pg420Coverage').onclick=run(async()=>{show(await req('coverage',body()));status('Сохранена декларация полноты оператора, не независимая проверка')});
 el('pg420Export').onclick=run(async()=>{if(!result)throw Error('Нет результата');let a=document.createElement('a'),u=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}));a.href=u;a.download='MOEX_040_4_20_model_run.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);status('Экспорт подготовлен')});
}
