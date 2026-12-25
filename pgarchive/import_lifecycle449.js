const ArchiveLifecycle449=(()=>{
 const key='moex449Draft';
 async function sha(bytes){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('')}
 function decode(b){return Uint8Array.from(atob(b),x=>x.charCodeAt(0))}
 async function snapshot(queue,raw=false){
  const items=[];for(const q of queue){
   const b=decode(q.item.base64);if(b.length!==q.bytes||b.length<1||b.length>512*1024)throw Error('Размер CSV не совпадает');
   items.push({name:q.name,bytes:b.length,sha256:await sha(b),comparison:q.item.comparison,...(raw?{base64:q.item.base64}:{})})
  }validate({version:1,items});return {version:1,items}
 }
 function validate(d){
  if(!d||d.version!==1||!Array.isArray(d.items)||d.items.length<1||d.items.length>8)throw Error('Некорректный черновик');
  let n=0;for(const x of d.items){if(typeof x.name!=='string'||!Number.isSafeInteger(x.bytes)||x.bytes<1||x.bytes>512*1024||!/^([a-f0-9]{64})$/.test(x.sha256)||!x.comparison||x.comparison.originId!==null)throw Error('Некорректная запись черновика');n+=x.bytes}
  if(n>2*1024*1024)throw Error('Лимит черновика');return d
 }
 async function restore(d,files=null){
  validate(d);if(files&&files.length!==d.items.length)throw Error('Выберите все CSV в исходном порядке');
  const q=[];for(let i=0;i<d.items.length;i++){
   const x=d.items[i],b=files?new Uint8Array(await files[i].arrayBuffer()):typeof x.base64==='string'?decode(x.base64):null;
   if(!b||b.length!==x.bytes||await sha(b)!==x.sha256)throw Error('Исходные CSV не совпадают с черновиком');
   q.push({name:x.name,bytes:x.bytes,item:{comparison:x.comparison,base64:ArchiveCsvGap446.encode(b)}})
  }return q
 }
 function csv(page){
  const cell=v=>'"'+String(v??'').replace(/^[=+\-@\t\r]/,"'$&").replace(/"/g,'""')+'"';
  return '\ufeff'+[['id','status','publication','recordedAt','requestSha256','rows'],...page.jobs.map(j=>[j.id,j.status,j.publication,j.recordedAt,j.requestSha256,j.data?.rows??j.data?.preview?.rows??''])].map(row=>row.map(cell).join(';')).join('\r\n')
 }
 return {key,snapshot,validate,restore,csv};
})();
