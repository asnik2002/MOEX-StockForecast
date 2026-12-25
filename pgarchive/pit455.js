/* Prequential model selection on immutable captured-origin packets. */
const PIT455=(()=>{
 const check=(v,m)=>{if(!v)throw Error(m)},stable=GuardedEngine453.stable;
 const sha=async s=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s))),x=>x.toString(16).padStart(2,'0')).join('');
 const seal=async d=>({...d,runSha256:await sha(stable(d))});
 const scope=p=>stable({source:p.source,request:{...p.request,base:{...p.request.base,to:null,originId:null}}});
 const mean=a=>a.length?a.reduce((s,v)=>s+v,0)/a.length:null;
 async function select(ws,h,trains,evaluationStart){
  check(Array.isArray(ws)&&ws.length>=4&&ws.length<=24&&ws.every(w=>w&&typeof w.packetText==='string')&&ws.reduce((s,w)=>s+w.packetText.length,0)<=32*1024*1024,'4–24 пакета, лимит 32 млн символов');
  check(Number.isInteger(h)&&h>=1&&h<=20&&Array.isArray(trains)&&trains.length>=1&&trains.length<=3&&trains.every(n=>Number.isInteger(n)&&n>=40&&n<=250)&&new Set(trains).size===trains.length,'Горизонт 1–20, 1–3 уникальные длины 40–250');
  check(Number.isInteger(evaluationStart)&&evaluationStart>=3&&evaluationStart<ws.length,'Индекс начала OOS: 3..N-1 (с нуля)');
  trains=[...trains].sort((a,b)=>a-b);
  const ds=await Promise.all(ws.map(PIT454.decode)),folds=[],ids=SF4Evidence.registry.map(m=>m.id);
  const configs=trains.map(n=>SF4Evidence.settings({horizon:h,trainBars:n,step:1,maxOrigins:1}));
  const variants=trains.flatMap(n=>ids.map(id=>({id,trainBars:n,key:n+':'+id})));
  check(ids.length===30&&new Set(ids).size===30,'Реестр 30 моделей не прошёл проверку');
  for(let i=0;i<ds.length;i++){
   const d=ds[i],p=d.p,r=d.rows,cut=Date.parse(p.origin.cutoff);
   check(p.request.adjustment==='raw'&&Number.isSafeInteger(p.origin.publication)&&p.origin.publication>=0&&Number.isSafeInteger(p.origin.id)&&p.origin.id>0,'Только raw и проверяемая публикация');
   if(i){const prev=ds[i-1];check(p.origin.id!==prev.p.origin.id&&scope(p)===scope(prev.p)&&cut>Date.parse(prev.p.origin.cutoff)&&p.origin.publication>=prev.p.origin.publication&&r.length>prev.rows.length&&prev.rows.every((v,j)=>v.date===r[j].date),'Несопоставимые origin, источник или календарный префикс')}
   const known=folds.filter(f=>f.label&&f.label.availableIndex<i);
   const scores=variants.map(v=>{const e=known.map(f=>{const q=f.predictions.find(z=>z.key===v.key);return q?.status==='PASS'?Math.abs(q.price/f.label.close-1)*100:null});return {...v,foldCount:e.filter(x=>x!==null).length,mape:e.length>=2&&e.every(x=>x!==null)?mean(e):null}});
   const rank=scores.filter(s=>s.mape!==null).sort((a,b)=>a.mape-b.mape||a.trainBars-b.trainBars||(a.id<b.id?-1:a.id>b.id?1:0));
   const predictions=variants.map(v=>{try{check(r.length>=v.trainBars,'short history');const price=SF4Evidence.predict(v.id,r,configs[trains.indexOf(v.trainBars)]);check(Number.isFinite(price)&&price>0,'invalid price');return {...v,status:'PASS',price}}catch(e){return {...v,status:'BLOCKED',reason:String(e.message).slice(0,120)}}});
   const chosen=rank[0]??null,f={index:i,origin:p.origin,packetSha256:d.packetSha256,baseDate:r.at(-1).date,naive:r.at(-1).close,phase:i>=evaluationStart?'OOS':'WARMUP',decision:{status:chosen?(predictions.find(z=>z.key===chosen.key).status==='PASS'?'SELECTED':'BLOCKED_SELECTED'):'INSUFFICIENT_MATURED',chosen,knownLabelIndices:known.map(x=>x.index),scores},predictions,label:null};
   f.decision.sha256=await sha(stable({...f,label:null}));folds.push(f);
   // Labels captured at this origin are eligible ONLY at a subsequent origin.
   for(const a of folds.slice(0,-1)){if(a.label)continue;const after=r.filter(v=>v.date>a.baseDate);if(after.length<h)continue;
    for(const target of after.slice(0,h)){const c=p.rawReport.calendarProof.find(x=>x.date===target.date);check(c&&c.intervals.length&&c.intervals.every(z=>Number.isFinite(Date.parse(z.open))&&Date.parse(z.open)>Date.parse(a.origin.cutoff)),'Целевая сессия началась до решения либо не подтверждена');}
    const target=after[h-1],v=p.vintages.find(x=>x.date===target.date);check(v&&v.selectedBatchId!=null,'Нет ревизии метки');
    const label={date:target.date,close:target.close,availableIndex:i,availableAt:p.origin.cutoff,publication:p.origin.publication,packetSha256:d.packetSha256,revision:v.selectedBatchId,rowSha256:v.selectedRowSha256??null};
    a.label={...label,sha256:await sha(stable(label))};
   }
  }
  const eligible=folds.filter(f=>f.phase==='OOS'&&f.label&&f.decision.status==='SELECTED'),err=eligible.map(f=>Math.abs(f.predictions.find(x=>x.key===f.decision.chosen.key).price/f.label.close-1)*100);
  return seal({kind:'moex-model-selection455',schema:1,algorithm:'prequential-mape-v1',modelSourceSha256:PIT454ModelSourceSHA,horizon:h,configs,evaluationStart,folds,oos:{evaluated:eligible.length,total:folds.filter(f=>f.phase==='OOS').length,matured:folds.filter(f=>f.phase==='OOS'&&f.label).length,selectedMAPE:mean(err),naiveMAPE:mean(eligible.map(f=>Math.abs(f.naive/f.label.close-1)*100))},scope:'Adaptive prequential OOS, not untouched holdout. Labels frozen at first supplied eligible captured origin; completeness of capture schedule not inferred.',productionReady:false});
 }
 return Object.freeze({select,sha,seal});
})();
