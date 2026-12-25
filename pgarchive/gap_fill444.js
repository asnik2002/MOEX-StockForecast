/* One confirmed, exact MOEX range, never bulk or provider fallback. */
const ArchiveGapFill444=(()=>{
 const fail=(ok,m)=>{if(!ok)throw Error(m)};
 function direct(plan,w){
  const m=plan.sources[w.side];
  return plan.mode==='manual-review'&&m?.provider==='moex'&&m.group==='shares'&&m.interval==='D1';
 }
 async function fetchRows(target,signal){
  const m=target.meta, from=target.from,to=target.to;
  fail(m.provider==='moex'&&m.group==='shares'&&m.interval==='D1','Неподдерживаемый источник');
  let bars=[],done=false;
  for(let i=0;i<3;i++){
   const q=new URLSearchParams({'iss.meta':'off','iss.only':'history','history.columns':'TRADEDATE,BOARDID,OPEN,HIGH,LOW,CLOSE,VOLUME,VALUE,NUMTRADES',
    from,till:to,start:String(i*100),limit:'100'});
   const path='history/engines/stock/markets/shares/securities/'+encodeURIComponent(m.ticker)+'.json?'+q;
   const blob=await issFetchNetwork(path,signal);
   const page=blockRows(blob,'history',{required:true,requiredColumns:['TRADEDATE','BOARDID','OPEN','HIGH','LOW','CLOSE'],maxRows:100});
   bars.push(...page);if(page.length<100){done=true;break}
  }
  fail(done,'MOEX вернул слишком много строк; сузьте диапазон. Ничего не записано.');
  const seen=new Set(),wanted=new Set(target.dates),pick=r=>{
   const d=r.TRADEDATE;fail(typeof d==='string'&&wanted.has(d)&&r.BOARDID===m.board&&!seen.has(d),'Источник вернул другую дату, дубль или режим; ничего не записано');
   seen.add(d);const open=num(r.OPEN),high=num(r.HIGH),low=num(r.LOW),close=num(r.CLOSE);
   fail(validOHLC(open,high,low,close),'Некорректная свеча; ничего не записано');
   return {date:d,open,high,low,close,volume:num(r.VOLUME),value:num(r.VALUE),trades:num(r.NUMTRADES),board:r.BOARDID};
  };
  return bars.filter(r=>r.BOARDID===m.board).map(pick);
 }
 return {direct,fetchRows};
})();
