/* Offline batch reconciliation; only compares the supplied fields. */
const BrokerBondBatch439=(()=>{
 const obj=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
 const shape=(x,k)=>obj(x)&&Object.keys(x).length===k.length&&k.every(a=>Object.hasOwn(x,a));
 function prepare(x){
  if(!shape(x,['account','expectedHead','items']))throw Error('Неверные поля пакета');
  if(typeof x.account!=='string'||!/^[A-Za-z0-9_.:-]{1,80}$/.test(x.account)||
     !(x.expectedHead===null||typeof x.expectedHead==='string'&&/^[a-f0-9]{64}$/.test(x.expectedHead)))
    throw Error('Неверный счёт или версия журнала');
  if(!Array.isArray(x.items)||!x.items.length||x.items.length>30)throw Error('Пакет должен содержать от 1 до 30 документов');
  const out={kind:'brokerBondBatch439',status:'blocked',binding:'structural-input-only',posted:false,rows:[],batch:null,ledgerPreview:null,batchError:null};
  const ids=new Map(),slots=new Map(),events=[];
  for(const [i,item] of x.items.entries()){
   const row={row:i+1,tradeId:null,currency:null,settlementAmount:null,status:'matched',reason:null};
   out.rows.push(row);
   let one;
   try {
    if(!shape(item,['preview','brokerDocument']))throw Error('invalid row');
    one=BrokerBondDraft438.prepare({...item,account:x.account,expectedHead:x.expectedHead});
   }catch(_){row.status='rejected';row.reason='document-or-preview-mismatch';continue}
   const ev=one.batch.events;Object.assign(row,{tradeId:ev[0].id,currency:one.currency,settlementAmount:one.settlementAmount});
   for(const e of ev){
    for(const [map,key,reason] of [[ids,e.id,'duplicate-event-id'],[slots,JSON.stringify([e.at,e.sequence]),'duplicate-event-order']]){
     const before=map.get(key);
     if(before!==undefined&&before!==row){
      for(const r of [before,row]){if(r.status!=='conflict')r.reason=reason;r.status='conflict'}
     }else map.set(key,row);
    }
   }
   events.push(...ev);
  }
  if(out.rows.some(r=>r.status!=='matched'))return out;
  events.sort((a,b)=>Date.parse(a.at)-Date.parse(b.at)||a.sequence-b.sequence);
  out.status='batch-matches-input';out.batch={account:x.account,expectedHead:x.expectedHead,events};return out;
 }
 return {prepare};
})();
