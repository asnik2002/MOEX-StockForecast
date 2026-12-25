/* Freeze a model at the holdout boundary. No selection from holdout labels. */
const Holdout456=(()=>{
 const check=(v,m)=>{if(!v)throw Error(m)};
 async function run(ws,h,trains,start){
   check(Array.isArray(ws)&&ws.length>=6&&Number.isInteger(start)&&start>=3&&start<=ws.length-2,'Holdout requires at least two origins after boundary, 6–24 packets');
   // Calibration receives no packet after the boundary decision.
   const calibration=await PIT455.select(ws.slice(0,start+1),h,trains,start);
   const boundary=calibration.folds[start],chosen=boundary.decision.chosen;
   check(chosen&&boundary.decision.status==='SELECTED','No eligible model at boundary');
   const locked={key:chosen.key,id:chosen.id,trainBars:chosen.trainBars,calibrationMAPE:chosen.mape,boundaryOrigin:boundary.origin,boundaryPacketSha256:boundary.packetSha256,decisionSha256:boundary.decision.sha256,knownLabelIndices:boundary.decision.knownLabelIndices,calibrationSha256:calibration.runSha256};
   // Existing validated folds provide only fixed-variant forecasts and frozen labels.
   // Later adaptive rankings are discarded and never enter the frozen choice.
   const evaluation=await PIT455.select(ws,h,trains,start);
   const rows=evaluation.folds.slice(start).map(f=>({index:f.index,origin:f.origin,packetSha256:f.packetSha256,baseDate:f.baseDate,naive:f.naive,prediction:f.predictions.find(p=>p.key===locked.key),label:f.label}));
   const mature=rows.filter(f=>f.label),ok=mature.filter(f=>f.prediction.status==='PASS');
   const mean=a=>a.length?a.reduce((s,x)=>s+x,0)/a.length:null;
   const metrics={total:rows.length,matured:mature.length,evaluated:ok.length,blocked:mature.length-ok.length,coverage:mature.length?ok.length/mature.length:null,mape:mean(ok.map(f=>Math.abs(f.prediction.price/f.label.close-1)*100)),naiveMAPE:mean(ok.map(f=>Math.abs(f.naive/f.label.close-1)*100))};
   return PIT455.seal({kind:'moex-holdout456',schema:1,locked,rows,metrics,scope:'Fixed model selected at boundary; repeated user experiments are not a statistically untouched independent holdout. No profitability claim.',productionReady:false});
 }
 return Object.freeze({run});
})();
